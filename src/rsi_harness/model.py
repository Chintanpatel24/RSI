"""GGUF model discovery and inference backends."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Protocol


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
        on_token: Callable[[str], None] | None = None,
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
        temperature: float = 0.2,
        max_tokens: int = 1024,
        native_tools: bool = False,
    ) -> None:
        try:
            from llama_cpp import Llama
        except ImportError as exc:
            raise RuntimeError(
                "llama-cpp-python is not installed. Run: uv pip install -e ."
            ) from exc

        self.model_path = model_path
        self.model_name = model_path.name
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.native_tools = native_tools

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
        on_token: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        if self.native_tools:
            try:
                response = self._llm.create_chat_completion(
                    messages=messages,
                    tools=tools,
                    tool_choice="auto",
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                )
                return response["choices"][0]["message"]
            except Exception:
                pass

        if on_token is not None:
            parts: list[str] = []
            stream = self._llm.create_chat_completion(
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                stream=True,
            )
            for chunk in stream:
                delta = chunk["choices"][0].get("delta") or {}
                text = delta.get("content")
                if text:
                    parts.append(text)
                    on_token(text)
            return {"role": "assistant", "content": "".join(parts)}

        response = self._llm.create_chat_completion(
            messages=messages,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )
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
        on_token: Callable[[str], None] | None = None,
    ) -> dict[str, Any]:
        self.calls.append(list(messages))
        if not self._responses:
            msg = {"role": "assistant", "content": "Done."}
        else:
            msg = self._responses.pop(0)
        if on_token is not None and msg.get("content"):
            on_token(str(msg["content"]))
        return msg
