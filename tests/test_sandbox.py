from pathlib import Path

import pytest

from rsi_harness.sandbox import SandboxError, SandboxEscapeError, SandboxFS, SandboxProtectedError


def test_basic_file_operations(tmp_path: Path) -> None:
    fs = SandboxFS(tmp_path)
    assert fs.list_dir(".") == []

    fs.write_file("src/main.cpp", "int main() {\n  return 0;\n}\n")
    assert fs.list_dir(".") == ["src/"]
    assert fs.list_dir("src") == ["main.cpp"]
    assert "return 0;" in fs.read_file("src/main.cpp")
    assert fs.read_file("src/main.cpp", start_line=2, end_line=2) == "  return 0;\n"

    fs.edit_file("src/main.cpp", "return 0;", "return 42;")
    assert "return 42;" in fs.read_file("src/main.cpp")

    fs.delete_file("src/main.cpp")
    assert fs.list_dir("src") == []


def test_blocks_path_traversal_and_absolute_paths(tmp_path: Path) -> None:
    fs = SandboxFS(tmp_path)
    with pytest.raises(SandboxEscapeError):
        fs.read_file("../etc/passwd")
    with pytest.raises(SandboxEscapeError):
        fs.write_file("/tmp/outside.txt", "nope")


def test_blocks_symlink_escape(tmp_path: Path) -> None:
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    box = tmp_path / "box"
    box.mkdir()
    (box / "leak.txt").symlink_to(outside)

    fs = SandboxFS(box)
    assert fs.list_dir(".") == []
    with pytest.raises(SandboxEscapeError):
        fs.read_file("leak.txt")


def test_hides_and_protects_model_directory(tmp_path: Path) -> None:
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    (model_dir / "qwen.gguf").write_bytes(b"GGUF")
    (tmp_path / "notes.txt").write_text("ok", encoding="utf-8")

    fs = SandboxFS(tmp_path)
    assert fs.list_dir(".") == ["notes.txt"]

    with pytest.raises(SandboxProtectedError):
        fs.list_dir("model")
    with pytest.raises(SandboxProtectedError):
        fs.read_file("model/qwen.gguf")
    with pytest.raises(SandboxProtectedError):
        fs.write_file("model/evil.txt", "x")
    with pytest.raises(SandboxProtectedError):
        fs.delete_file("model/qwen.gguf")


def test_hides_and_protects_rsi_model_directory(tmp_path: Path) -> None:
    rsi_model = tmp_path / "RSI" / "model"
    rsi_model.mkdir(parents=True)
    (rsi_model / "qwen.gguf").write_bytes(b"GGUF")
    (tmp_path / "RSI" / "README.md").write_text("hi", encoding="utf-8")

    fs = SandboxFS(tmp_path)
    assert fs.list_dir("RSI") == ["README.md"]
    with pytest.raises(SandboxProtectedError):
        fs.read_file("RSI/model/qwen.gguf")
    with pytest.raises(SandboxProtectedError):
        fs.write_file("RSI/model/hack.txt", "x")


def test_edit_file_errors(tmp_path: Path) -> None:
    fs = SandboxFS(tmp_path)
    fs.write_file("a.txt", "dup\ndup\n")
    with pytest.raises(SandboxError):
        fs.edit_file("a.txt", "missing", "x")
    with pytest.raises(SandboxError):
        fs.edit_file("a.txt", "dup", "x")
