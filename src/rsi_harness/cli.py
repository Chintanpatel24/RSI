"""CLI entry point for the RSI sandboxed harness."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .agent import AgentEvent, HarnessAgent
from .model import LlamaCppGGUFBackend, ModelDiscoveryError, discover_gguf_model
from .sandbox import SandboxFS
from .tui import RSIHarnessApp


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rsi-harness",
        description="Self-managed GGUF sandboxed file-editing harness.",
    )
    parser.add_argument(
        "--sandbox",
        type=Path,
        default=Path("."),
        help="Sandbox root folder (defaults to current working directory).",
    )
    parser.add_argument(
        "--model",
        type=Path,
        default=None,
        help="Optional path to a .gguf model (defaults to the single .gguf in <sandbox>/model/).",
    )
    parser.add_argument(
        "--task",
        type=str,
        default=None,
        help="Run a single task in CLI mode instead of launching the TUI.",
    )
    parser.add_argument(
        "--max-turns",
        type=int,
        default=15,
        help="Maximum tool-call iterations per prompt (default: 15).",
    )
    parser.add_argument(
        "--ctx",
        type=int,
        default=4096,
        help="GGUF context window size (default: 4096).",
    )
    parser.add_argument(
        "--threads",
        type=int,
        default=None,
        help="Number of CPU threads for llama.cpp.",
    )
    parser.add_argument(
        "--native-tools",
        action="store_true",
        help="Use OpenAI-style tool_calls schema (off by default for small 0.5B GGUF models).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    sandbox_root = args.sandbox.resolve()

    try:
        sandbox = SandboxFS(sandbox_root)
        model_path = discover_gguf_model(sandbox_root, args.model)
    except (ValueError, ModelDiscoveryError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    backend = LlamaCppGGUFBackend(
        model_path,
        n_ctx=args.ctx,
        n_threads=args.threads,
        native_tools=args.native_tools,
    )

    if args.task:
        def _cli_event(ev: AgentEvent) -> None:
            if ev.kind == "tool_call":
                print(f"[tool] {ev.text}")
            elif ev.kind == "tool_result":
                print(f"[result] {ev.text}")
            elif ev.kind == "assistant":
                print(f"\n{ev.text}")
            elif ev.kind == "max_turns":
                print(f"\n[warning] {ev.text}")

        agent = HarnessAgent(backend, sandbox, max_turns=args.max_turns, on_event=_cli_event)
        agent.run_turn(args.task)
        return 0

    agent = HarnessAgent(backend, sandbox, max_turns=args.max_turns)
    app = RSIHarnessApp(agent)
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
