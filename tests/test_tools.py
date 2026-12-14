from pathlib import Path

from rsi_harness.sandbox import SandboxFS
from rsi_harness.tools import ToolCall, execute_tool, parse_tool_calls


def test_parse_structured_tool_calls() -> None:
    msg = {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "call_1",
                "type": "function",
                "function": {
                    "name": "write_file",
                    "arguments": '{"path": "a.cpp", "content": "// cpp"}',
                },
            }
        ],
    }
    calls = parse_tool_calls(msg)
    assert calls == [ToolCall(id="call_1", name="write_file", arguments={"path": "a.cpp", "content": "// cpp"})]


def test_parse_fallback_xml_tool_call() -> None:
    msg = {
        "role": "assistant",
        "content": (
            "I will create the file now.\n"
            '<tool_call>{"name": "write_file", "arguments": {"path": "b.cpp", "content": "int main(){}"}}</tool_call>'
        ),
    }
    calls = parse_tool_calls(msg)
    assert len(calls) == 1
    assert calls[0].name == "write_file"
    assert calls[0].arguments["path"] == "b.cpp"


def test_parse_bare_unquoted_key_tool_call() -> None:
    msg = {
        "role": "assistant",
        "content": '{name: "list_dir","arguments":{"path":"."}}',
    }
    calls = parse_tool_calls(msg)
    assert len(calls) == 1
    assert calls[0].name == "list_dir"
    assert calls[0].arguments == {"path": "."}


def test_execute_tool_returns_friendly_error_on_unknown(tmp_path: Path) -> None:
    fs = SandboxFS(tmp_path)
    res = execute_tool(fs, ToolCall(id="1", name="run_shell", arguments={"cmd": "ls"}))
    assert res.startswith("Error: unknown tool")
