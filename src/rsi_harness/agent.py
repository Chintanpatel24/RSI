"""Agent loop connecting a ModelBackend to SandboxFS file tools."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable

from .model import ModelBackend
from .sandbox import SandboxFS
from .tools import TOOLS_SCHEMA, ToolCall, execute_tool, parse_tool_calls

SYSTEM_PROMPT = """You are a helpful coding assistant inside a sandboxed folder.
For normal questions or greetings (like "hi"), reply directly in plain text.

When the user asks to inspect, create, edit, or delete files, use these tools by outputting one <tool_call> tag per action:
- list_dir: {"name": "list_dir", "arguments": {"path": "."}}
- read_file: {"name": "read_file", "arguments": {"path": "file.txt"}}
- write_file: {"name": "write_file", "arguments": {"path": "hello.cpp", "content": "class Hello {};"}}
- edit_file: {"name": "edit_file", "arguments": {"path": "hello.cpp", "old_text": "old", "new_text": "new"}}
- delete_file: {"name": "delete_file", "arguments": {"path": "old.txt"}}

Example:
<tool_call>{"name": "write_file", "arguments": {"path": "a.cpp", "content": "class A {};"}}</tool_call>

Rules:
1. Only use relative paths inside the current folder.
2. You cannot run code or shell commands.
3. After tool results come back, summarize briefly in plain text.
"""


@dataclass(frozen=True)
class AgentEvent:
    kind: str  # "thinking" | "token" | "tool_call" | "tool_result" | "assistant" | "max_turns"
    text: str
    mutated_files: bool = False


class HarnessAgent:
    """Multi-turn tool-using agent operating inside SandboxFS."""

    def __init__(
        self,
        backend: ModelBackend,
        sandbox: SandboxFS,
        *,
        max_turns: int = 15,
        on_event: Callable[[AgentEvent], None] | None = None,
    ) -> None:
        self.backend = backend
        self.sandbox = sandbox
        self.max_turns = max_turns
        self.on_event = on_event
        self.messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]

    def _emit(self, event: AgentEvent) -> None:
        if self.on_event is not None:
            self.on_event(event)

    def run_turn(self, user_prompt: str) -> str:
        """Send a user prompt and run tool calls until the model finishes or hits max_turns."""
        self.messages.append({"role": "user", "content": user_prompt})

        for _ in range(self.max_turns):
            self._emit(AgentEvent(kind="thinking", text="Thinking..."))
            assistant_msg = self.backend.chat(
                self.messages,
                TOOLS_SCHEMA,
                on_token=lambda tok: self._emit(AgentEvent(kind="token", text=tok)),
            )
            self.messages.append(assistant_msg)

            calls: list[ToolCall] = parse_tool_calls(assistant_msg)
            if not calls:
                text = (assistant_msg.get("content") or "").strip()
                if not text:
                    text = "(no response from model)"
                self._emit(AgentEvent(kind="assistant", text=text))
                return text

            for call in calls:
                args_preview = json.dumps(call.arguments, ensure_ascii=False)
                if len(args_preview) > 160:
                    args_preview = args_preview[:157] + "..."
                self._emit(AgentEvent(kind="tool_call", text=f"{call.name}({args_preview})"))

                result = execute_tool(self.sandbox, call)
                mutated = call.name in {"write_file", "edit_file", "delete_file"} and not result.startswith(
                    "Error:"
                )
                self._emit(AgentEvent(kind="tool_result", text=result, mutated_files=mutated))

                self.messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.id,
                        "name": call.name,
                        "content": result,
                    }
                )

        msg = f"Stopped after reaching max_turns={self.max_turns}."
        self._emit(AgentEvent(kind="max_turns", text=msg))
        return msg
