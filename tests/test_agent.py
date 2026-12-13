from pathlib import Path

import pytest

from rsi_harness.agent import HarnessAgent
from rsi_harness.model import MockBackend, ModelDiscoveryError, discover_gguf_model
from rsi_harness.sandbox import SandboxFS


def test_discover_gguf_model(tmp_path: Path) -> None:
    empty_repo = tmp_path / "empty_repo"
    empty_repo.mkdir()
    with pytest.raises(ModelDiscoveryError):
        discover_gguf_model(tmp_path, repo_root=empty_repo)

    model_dir = tmp_path / "model"
    model_dir.mkdir()
    with pytest.raises(ModelDiscoveryError):
        discover_gguf_model(tmp_path, repo_root=empty_repo)

    gguf = model_dir / "tiny.gguf"
    gguf.write_bytes(b"GGUF")
    assert discover_gguf_model(tmp_path, repo_root=empty_repo) == gguf.resolve()

    second = model_dir / "other.gguf"
    second.write_bytes(b"GGUF")
    with pytest.raises(ModelDiscoveryError):
        discover_gguf_model(tmp_path, repo_root=empty_repo)


def test_discover_gguf_model_falls_back_to_rsi_repo_model(tmp_path: Path) -> None:
    workspace = tmp_path / "work"
    workspace.mkdir()
    repo_model_dir = workspace / "RSI" / "model"
    repo_model_dir.mkdir(parents=True)
    gguf = repo_model_dir / "small.gguf"
    gguf.write_bytes(b"GGUF")

    assert discover_gguf_model(workspace, repo_root=workspace / "RSI") == gguf.resolve()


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
