"""Tool schemas, structured + fallback tool-call parsing, and sandbox execution."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from .sandbox import SandboxError, SandboxFS

TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "list_dir",
            "description": "List files and directories inside the sandbox.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative directory path inside sandbox (default '.').",
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read a text file inside the sandbox.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative file path."},
                    "start_line": {"type": "integer", "description": "Optional 1-based start line."},
                    "end_line": {"type": "integer", "description": "Optional 1-based end line."},
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Create or overwrite a file inside the sandbox.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative file path."},
                    "content": {"type": "string", "description": "Full file contents."},
                },
                "required": ["path", "content"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": "Replace an exact unique substring in an existing sandbox file.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative file path."},
                    "old_text": {"type": "string", "description": "Exact text to replace."},
                    "new_text": {"type": "string", "description": "Replacement text."},
                },
                "required": ["path", "old_text", "new_text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_file",
            "description": "Delete a file inside the sandbox.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative file path."},
                },
                "required": ["path"],
            },
        },
    },
]

_TOOL_CALL_TAG_RE = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.DOTALL)
_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)
_BARE_OBJ_RE = re.compile(r"(\{.*\})", re.DOTALL)
_KNOWN_TOOLS = frozenset({"list_dir", "read_file", "write_file", "edit_file", "delete_file"})
_UNQUOTED_KEY_RE = re.compile(r'([{,]\s*)([A-Za-z_][A-Za-z0-9_]*)\s*:')


def _parse_json_lenient(raw: str) -> dict[str, Any] | None:
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        fixed = _UNQUOTED_KEY_RE.sub(r'\1"\2":', raw)
        try:
            parsed = json.loads(fixed)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


def _coerce_tool_call(raw_obj: dict[str, Any], index: int) -> ToolCall | None:
    name = raw_obj.get("name")
    if not isinstance(name, str) or not name:
        return None
    args = raw_obj.get("arguments", {})
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except json.JSONDecodeError:
            return None
    if not isinstance(args, dict):
        return None
    call_id = str(raw_obj.get("id") or f"call_{index}")
    return ToolCall(id=call_id, name=name, arguments=args)


def parse_tool_calls(message: dict[str, Any]) -> list[ToolCall]:
    """Extract tool calls from OpenAI-style tool_calls or fallback text blocks."""
    structured = message.get("tool_calls") or []
    calls: list[ToolCall] = []
    for idx, item in enumerate(structured):
        fn = item.get("function") or {}
        coerced = _coerce_tool_call(
            {
                "id": item.get("id", f"call_{idx}"),
                "name": fn.get("name"),
                "arguments": fn.get("arguments", {}),
            },
            idx,
        )
        if coerced is not None:
            calls.append(coerced)
    if calls:
        return calls

    content = message.get("content") or ""
    if not isinstance(content, str) or not content.strip():
        return []

    for pattern in (_TOOL_CALL_TAG_RE, _JSON_FENCE_RE):
        for idx, match in enumerate(pattern.finditer(content)):
            parsed = _parse_json_lenient(match.group(1))
            if parsed is not None:
                coerced = _coerce_tool_call(parsed, idx)
                if coerced is not None and coerced.name in _KNOWN_TOOLS:
                    calls.append(coerced)
        if calls:
            return calls

    bare_match = _BARE_OBJ_RE.search(content.strip())
    if bare_match:
        parsed = _parse_json_lenient(bare_match.group(1))
        if parsed is not None:
            coerced = _coerce_tool_call(parsed, 0)
            if coerced is not None and coerced.name in _KNOWN_TOOLS:
                return [coerced]

    return []


def execute_tool(sandbox: SandboxFS, call: ToolCall) -> str:
    """Execute a parsed ToolCall against SandboxFS and return a string result."""
    try:
        if call.name == "list_dir":
            entries = sandbox.list_dir(str(call.arguments.get("path", ".")))
            return "\n".join(entries) if entries else "(empty directory)"
        if call.name == "read_file":
            return sandbox.read_file(
                path=str(call.arguments["path"]),
                start_line=call.arguments.get("start_line"),
                end_line=call.arguments.get("end_line"),
            )
        if call.name == "write_file":
            return sandbox.write_file(
                path=str(call.arguments["path"]),
                content=str(call.arguments["content"]),
            )
        if call.name == "edit_file":
            return sandbox.edit_file(
                path=str(call.arguments["path"]),
                old_text=str(call.arguments["old_text"]),
                new_text=str(call.arguments["new_text"]),
            )
        if call.name == "delete_file":
            return sandbox.delete_file(path=str(call.arguments["path"]))
        return f"Error: unknown tool '{call.name}'"
    except (SandboxError, KeyError, TypeError, ValueError) as exc:
        return f"Error: {exc}"
