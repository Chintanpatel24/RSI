"""Bare-minimum chat + explicit slash-command harness inside SandboxFS."""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass
from typing import Any, Callable

from .model import ModelBackend
from .sandbox import SandboxError, SandboxFS

SYSTEM_PROMPT = "You are a helpful coding assistant."

_FENCE_RE = re.compile(r"^```[^\n]*\n(.*?)\n```\s*$", re.DOTALL)

HELP_TEXT = """Commands:
  /ls [dir]                  List files in sandbox
  /read <file>               Read a file and add it to chat context
  /write <file> <prompt>     Ask the model to generate <file> and save it
  /edit <file> <prompt>      Ask the model to update <file> and save it
  /rm <file>                 Delete a file in sandbox
  /clear                     Clear chat history
  /help                      Show this help

Anything else is sent directly to the model as normal chat."""


def _strip_code_fences(text: str) -> str:
    stripped = text.strip()
    match = _FENCE_RE.match(stripped)
    if match:
        return match.group(1) + "\n"
    return stripped + "\n" if stripped else ""


@dataclass(frozen=True)
class AgentEvent:
    kind: str  # "thinking" | "token" | "info" | "assistant" | "error"
    text: str


class HarnessAgent:
    """Direct chat with the model plus deterministic /read, /write, /edit commands."""

    def __init__(
        self,
        backend: ModelBackend,
        sandbox: SandboxFS,
        *,
        on_event: Callable[[AgentEvent], None] | None = None,
    ) -> None:
        self.backend = backend
        self.sandbox = sandbox
        self.on_event = on_event
        self.messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]

    def _emit(self, event: AgentEvent) -> None:
        if self.on_event is not None:
            self.on_event(event)

    def _ask_model(self, prompt: str, *, save_to_history: bool = True) -> str:
        self._emit(AgentEvent(kind="thinking", text="Thinking..."))
        if save_to_history:
            self.messages.append({"role": "user", "content": prompt})
            msgs = self.messages
        else:
            msgs = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]

        reply = self.backend.chat(
            msgs,
            on_token=lambda tok: self._emit(AgentEvent(kind="token", text=tok)),
        )
        if not reply:
            reply = "(no response from model)"
        if save_to_history:
            self.messages.append({"role": "assistant", "content": reply})
        return reply

    def _handle_command(self, line: str) -> str:
        try:
            parts = shlex.split(line)
        except ValueError as exc:
            msg = f"Invalid command syntax: {exc}"
            self._emit(AgentEvent(kind="error", text=msg))
            return msg

        cmd = parts[0].lower()
        args = parts[1:]

        try:
            if cmd in {"/help", "/?"}:
                self._emit(AgentEvent(kind="info", text=HELP_TEXT))
                return HELP_TEXT

            if cmd == "/clear":
                self.messages = [{"role": "system", "content": SYSTEM_PROMPT}]
                msg = "Chat history cleared."
                self._emit(AgentEvent(kind="info", text=msg))
                return msg

            if cmd in {"/ls", "/list"}:
                target = args[0] if args else "."
                entries = self.sandbox.list_dir(target)
                out = "\n".join(entries) if entries else "(empty directory)"
                self._emit(AgentEvent(kind="info", text=out))
                return out

            if cmd == "/read":
                if not args:
                    raise SandboxError("Usage: /read <file>")
                path = args[0]
                content = self.sandbox.read_file(path)
                self.messages.append(
                    {"role": "user", "content": f"File {path}:\n```\n{content}\n```"}
                )
                self.messages.append({"role": "assistant", "content": f"Read {path}."})
                self._emit(AgentEvent(kind="info", text=content if content else "(empty file)"))
                return content

            if cmd in {"/write", "/create"}:
                if len(args) < 2:
                    raise SandboxError("Usage: /write <file> <instruction>")
                path = args[0]
                instruction = " ".join(args[1:])
                prompt = (
                    f"Write the complete contents for the file '{path}'. "
                    f"Task: {instruction}\n"
                    "Output ONLY the file contents, with no explanation."
                )
                generated = self._ask_model(prompt, save_to_history=False)
                code = _strip_code_fences(generated)
                res = self.sandbox.write_file(path, code)
                self._emit(AgentEvent(kind="info", text=res))
                return res

            if cmd == "/edit":
                if len(args) < 2:
                    raise SandboxError("Usage: /edit <file> <instruction>")
                path = args[0]
                instruction = " ".join(args[1:])
                existing = self.sandbox.read_file(path)
                prompt = (
                    f"Edit the file '{path}' according to this instruction: {instruction}\n\n"
                    f"Current contents of '{path}':\n```\n{existing}\n```\n\n"
                    "Output ONLY the complete updated file contents, with no explanation."
                )
                generated = self._ask_model(prompt, save_to_history=False)
                code = _strip_code_fences(generated)
                self.sandbox.write_file(path, code)
                msg = f"Updated {path} ({len(code)} chars)"
                self._emit(AgentEvent(kind="info", text=msg))
                return msg

            if cmd in {"/rm", "/delete"}:
                if not args:
                    raise SandboxError("Usage: /rm <file>")
                res = self.sandbox.delete_file(args[0])
                self._emit(AgentEvent(kind="info", text=res))
                return res

            msg = f"Unknown command '{cmd}'. Type /help for commands."
            self._emit(AgentEvent(kind="error", text=msg))
            return msg
        except SandboxError as exc:
            msg = f"Error: {exc}"
            self._emit(AgentEvent(kind="error", text=msg))
            return msg

    def run_turn(self, user_prompt: str) -> str:
        """Handle a slash command or send normal text directly to the model."""
        text = user_prompt.strip()
        if text.startswith("/"):
            return self._handle_command(text)

        reply = self._ask_model(text, save_to_history=True)
        self._emit(AgentEvent(kind="assistant", text=reply))
        return reply
