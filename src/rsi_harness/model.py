"""GGUF model discovery and inference backends."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol


class ModelDiscoveryError(Exception):
    """Raised when a .gguf model cannot be uniquely discovered."""


REPO_ROOT = Path(__file__).resolve().parents[2]


def discover_gguf_model(
    sandbox_root: Path,
    explicit_model: Path | None = None,
    *,
    repo_root: Path | None = None,
) -> Path:
    """Locate the single .gguf model from --model, <sandbox>/model/, or <RSI>/model/."""
    if explicit_model is not None:
        model_path = explicit_model.expanduser().resolve()
        if not model_path.is_file():
            raise ModelDiscoveryError(f"Model file not found: {model_path}")
        if model_path.suffix.lower() != ".gguf":
            raise ModelDiscoveryError(f"Expected a .gguf file, got: {model_path.name}")
        return model_path

    search_dirs: list[Path] = [
        sandbox_root.resolve() / "model",
        sandbox_root.resolve() / "RSI" / "model",
    ]
    fallback_repo = (repo_root or REPO_ROOT).resolve() / "model"
    if fallback_repo not in search_dirs:
        search_dirs.append(fallback_repo)

    model_dir = next((d for d in search_dirs if d.is_dir()), None)
    if model_dir is None:
        raise ModelDiscoveryError(
            "No model/ directory found. Create RSI/model/ with one .gguf file inside, or pass --model."
        )

    candidates = sorted(p for p in model_dir.iterdir() if p.is_file() and p.suffix.lower() == ".gguf")
    if not candidates:
        raise ModelDiscoveryError(f"No .gguf file found inside {model_dir}.")
    if len(candidates) > 1:
        names = ", ".join(p.name for p in candidates)
        raise ModelDiscoveryError(
            f"Expected exactly 1 .gguf file in {model_dir}, found {len(candidates)}: {names}"
        )
    return candidates[0]


class ModelBackend(Protocol):
    """Minimal chat completion interface for the harness agent."""

    model_name: str

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Return an assistant message dict with 'content' and optional 'tool_calls'."""


class LlamaCppGGUFBackend:
    """Self-managed in-process GGUF backend powered by llama-cpp-python."""

    def __init__(
        self,
        model_path: Path,
        *,
        n_ctx: int = 4096,
        n_threads: int | None = None,
    ) -> None:
        try:
            from llama_cpp import Llama
        except ImportError as exc:
            raise RuntimeError(
                "llama-cpp-python is not installed. Run: uv pip install -e ."
            ) from exc

        self.model_path = model_path
        self.model_name = model_path.name
        kwargs: dict[str, Any] = {
            "model_path": str(model_path),
            "n_ctx": n_ctx,
            "verbose": False,
        }
        if n_threads is not None:
            kwargs["n_threads"] = n_threads
        self._llm = Llama(**kwargs)

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> dict[str, Any]:
        try:
            response = self._llm.create_chat_completion(
                messages=messages,
                tools=tools,
                tool_choice="auto",
            )
        except Exception:
            # Fallback for GGUF chat templates that do not support structured tools=
            response = self._llm.create_chat_completion(messages=messages)
        return response["choices"][0]["message"]


class MockBackend:
    """Deterministic scripted backend for automated tests."""

    def __init__(self, responses: list[dict[str, Any]], model_name: str = "mock.gguf") -> None:
        self._responses = list(responses)
        self.model_name = model_name
        self.calls: list[list[dict[str, Any]]] = []

    def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> dict[str, Any]:
        self.calls.append(list(messages))
        if not self._responses:
            return {"role": "assistant", "content": "Done."}
        return self._responses.pop(0)
