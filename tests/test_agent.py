from pathlib import Path

import pytest

from rsi_harness.agent import HarnessAgent
from rsi_harness.model import MockBackend, ModelDiscoveryError, discover_gguf_model
from rsi_harness.sandbox import SandboxFS


def test_discover_gguf_model(tmp_path: Path) -> None:
    with pytest.raises(ModelDiscoveryError):
        discover_gguf_model(tmp_path)

    model_dir = tmp_path / "model"
    model_dir.mkdir()
    with pytest.raises(ModelDiscoveryError):
        discover_gguf_model(tmp_path)

    gguf = model_dir / "tiny.gguf"
    gguf.write_bytes(b"GGUF")
    assert discover_gguf_model(tmp_path) == gguf.resolve()

    second = model_dir / "other.gguf"
    second.write_bytes(b"GGUF")
    with pytest.raises(ModelDiscoveryError):
        discover_gguf_model(tmp_path)


def test_agent_creates_multiple_cpp_files(tmp_path: Path) -> None:
    fs = SandboxFS(tmp_path)
    backend = MockBackend(
        responses=[
            {
                "role": "assistant",
                "content": (
                    '<tool_call>{"name": "write_file", "arguments": {"path": "class1.cpp", "content": "class A {};"}}</tool_call>\n'
                    '<tool_call>{"name": "write_file", "arguments": {"path": "class2.cpp", "content": "class B {};"}}</tool_call>'
                ),
            },
            {
                "role": "assistant",
                "content": "Created class1.cpp and class2.cpp.",
            },
        ]
    )
    agent = HarnessAgent(backend, fs)
    reply = agent.run_turn("Create 2 cpp class files.")
    assert "class1.cpp" in reply
    assert fs.read_file("class1.cpp") == "class A {};"
    assert fs.read_file("class2.cpp") == "class B {};"
