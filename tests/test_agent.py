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


def test_direct_chat_and_slash_commands(tmp_path: Path) -> None:
    fs = SandboxFS(tmp_path)
    backend = MockBackend(
        responses=[
            "I am Qwen, how can I help?",
            "```cpp\nclass Car {};\n```",
            "```cpp\nclass Car { public: int speed; };\n```",
        ]
    )
    agent = HarnessAgent(backend, fs)

    # Normal chat goes straight to model
    reply = agent.run_turn("which model are you?")
    assert "Qwen" in reply

    # /write generates and saves file (stripping markdown fences)
    res = agent.run_turn("/write car.cpp create a Car class")
    assert "Wrote" in res
    assert fs.read_file("car.cpp") == "class Car {};\n"

    # /ls lists files
    assert agent.run_turn("/ls") == "car.cpp"

    # /edit updates file
    res = agent.run_turn("/edit car.cpp add int speed")
    assert "Updated car.cpp" in res
    assert "int speed;" in fs.read_file("car.cpp")

    # /read reads file and adds it to chat context
    assert "int speed;" in agent.run_turn("/read car.cpp")

    # /rm deletes file
    assert "Deleted car.cpp" in agent.run_turn("/rm car.cpp")
    assert agent.run_turn("/ls") == "(empty directory)"
