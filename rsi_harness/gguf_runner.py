"""Local GGUF runner for mini_coding_agent (no Ollama daemon required)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import mini_coding_agent as mca

REPO_ROOT = Path(__file__).resolve().parents[1]


def discover_gguf_model(workspace: Path, explicit_model: Path | None = None) -> Path:
    """Locate the single .gguf model from --model, <cwd>/model/, <cwd>/RSI/model/, or <RSI>/model/."""
    if explicit_model is not None:
        model_path = explicit_model.expanduser().resolve()
        if not model_path.is_file():
            raise FileNotFoundError(f"Model file not found: {model_path}")
        if model_path.suffix.lower() != ".gguf":
            raise ValueError(f"Expected a .gguf file, got: {model_path.name}")
        return model_path

    search_dirs: list[Path] = [
        workspace.resolve() / "model",
        workspace.resolve() / "RSI" / "model",
    ]
    fallback_repo = REPO_ROOT.resolve() / "model"
    if fallback_repo not in search_dirs:
        search_dirs.append(fallback_repo)

    model_dir = next((d for d in search_dirs if d.is_dir()), None)
    if model_dir is None:
        raise FileNotFoundError(
            "No model/ directory found. Create RSI/model/ with one .gguf file inside, or pass --model."
        )

    candidates = sorted(p for p in model_dir.iterdir() if p.is_file() and p.suffix.lower() == ".gguf")
    if not candidates:
        raise FileNotFoundError(f"No .gguf file found inside {model_dir}.")
    if len(candidates) > 1:
        names = ", ".join(p.name for p in candidates)
        raise ValueError(
            f"Expected exactly 1 .gguf file in {model_dir}, found {len(candidates)}: {names}"
        )
    return candidates[0]


class LlamaCppClient:
    """Adapter exposing mini_coding_agent's complete(prompt, max_new_tokens) over llama-cpp-python."""

    def __init__(
        self,
        model_path: Path,
        *,
        n_ctx: int = 4096,
        n_threads: int | None = None,
        temperature: float = 0.2,
        top_p: float = 0.9,
    ) -> None:
        try:
            from llama_cpp import Llama
        except ImportError as exc:
            raise RuntimeError(
                "llama-cpp-python is not installed. Run: uv pip install -e ."
            ) from exc

        self.model_path = model_path
        self.temperature = temperature
        self.top_p = top_p
        kwargs: dict[str, object] = {
            "model_path": str(model_path),
            "n_ctx": n_ctx,
            "verbose": False,
        }
        if n_threads is not None:
            kwargs["n_threads"] = n_threads
        self._llm = Llama(**kwargs)

    def complete(self, prompt: str, max_new_tokens: int) -> str:
        response = self._llm.create_chat_completion(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_new_tokens,
            temperature=self.temperature,
            top_p=self.top_p,
        )
        return response["choices"][0]["message"].get("content") or ""


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rsi-harness",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        description="Minimal coding agent (mini-coding-agent) backed by a local .gguf model.",
    )
    parser.add_argument("prompt", nargs="*", help="Optional one-shot prompt.")
    parser.add_argument("--cwd", default=".", help="Workspace directory.")
    parser.add_argument("--model", type=Path, default=None, help="Path to a .gguf model file.")
    parser.add_argument("--ctx", type=int, default=4096, help="GGUF context window size.")
    parser.add_argument("--threads", type=int, default=None, help="CPU thread count for llama.cpp.")
    parser.add_argument(
        "--approval",
        choices=("ask", "auto", "never"),
        default="ask",
        help="Approval policy for file writes and commands.",
    )
    parser.add_argument("--max-steps", type=int, default=6, help="Max tool/model steps per request.")
    parser.add_argument("--max-new-tokens", type=int, default=512, help="Max tokens per step.")
    parser.add_argument("--temperature", type=float, default=0.2, help="Sampling temperature.")
    parser.add_argument("--top-p", type=float, default=0.9, help="Top-p sampling.")
    parser.add_argument("--resume", default=None, help="Session id to resume or 'latest'.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    workspace_path = Path(args.cwd).resolve()

    try:
        model_path = discover_gguf_model(workspace_path, args.model)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    mca.IGNORED_PATH_NAMES.add("model")

    workspace = mca.WorkspaceContext.build(str(workspace_path))
    store = mca.SessionStore(Path(workspace.repo_root) / ".mini-coding-agent" / "sessions")
    client = LlamaCppClient(
        model_path,
        n_ctx=args.ctx,
        n_threads=args.threads,
        temperature=args.temperature,
        top_p=args.top_p,
    )

    session_id = args.resume
    if session_id == "latest":
        session_id = store.latest()
    if session_id:
        agent = mca.MiniAgent.from_session(
            model_client=client,
            workspace=workspace,
            session_store=store,
            session_id=session_id,
            approval_policy=args.approval,
            max_steps=args.max_steps,
            max_new_tokens=args.max_new_tokens,
        )
    else:
        agent = mca.MiniAgent(
            model_client=client,
            workspace=workspace,
            session_store=store,
            approval_policy=args.approval,
            max_steps=args.max_steps,
            max_new_tokens=args.max_new_tokens,
        )

    print(mca.build_welcome(agent, model=model_path.name, host="local-gguf"))

    if args.prompt:
        prompt = " ".join(args.prompt).strip()
        if prompt:
            print()
            try:
                print(agent.ask(prompt))
            except RuntimeError as exc:
                print(str(exc), file=sys.stderr)
                return 1
        return 0

    return mca.repl(agent)


if __name__ == "__main__":
    raise SystemExit(main())
