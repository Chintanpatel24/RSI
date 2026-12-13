"""Agent loop connecting a ModelBackend to SandboxFS file tools."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable

from .model import ModelBackend
from .sandbox import SandboxFS
from .tools import TOOLS_SCHEMA, ToolCall, execute_tool, parse_tool_calls

SYSTEM_PROMPT = """You are a sandboxed coding assistant running inside a local workspace folder.
You can ONLY inspect and modify files inside this sandbox using your file tools:
- list_dir(path=".")
- read_file(path, start_line=None, end_line=None)
- write_file(path, content)
- edit_file(path, old_text, new_text)
- delete_file(path)

Rules:
1. You cannot execute code or shell commands, and you cannot access anything outside the sandbox.
2. Always use relative paths (e.g. "hello.cpp", "src/main.cpp").
3. If your model format does not emit native tool calls, output one or more tool calls as:
<tool_call>{"name": "write_file", "arguments": {"path": "example.txt", "content": "..."}}</tool_call>
4. After completing the requested file changes, briefly summarize what you created or edited.
"""


@dataclass(frozen=True)
class AgentEvent:
    kind: str  # "tool_call" | "tool_result" | "assistant" | "max_turns"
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
            assistant_msg = self.backend.chat(self.messages, TOOLS_SCHEMA)
            self.messages.append(assistant_msg)

            calls: list[ToolCall] = parse_tool_calls(assistant_msg)
            if not calls:
                text = (assistant_msg.get("content") or "").strip()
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
