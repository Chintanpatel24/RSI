"""Alpaca binary runner for mini_coding_agent (zero Python dependencies)."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import mini_coding_agent as mca

REPO_ROOT = Path(__file__).resolve().parents[1]


def discover_alpaca_binary(workspace: Path, explicit_bin: Path | None = None) -> Path:
    """Locate the Linux alpaca binary in --alpaca, <cwd>/alpaca/alpaca, or PATH."""
    if explicit_bin is not None:
        p = explicit_bin.expanduser().resolve()
        if not p.is_file():
            raise FileNotFoundError(f"Alpaca binary not found: {p}")
        return p

    candidates = [
        workspace.resolve() / "alpaca" / "alpaca",
        workspace.resolve().parent / "alpaca" / "alpaca",
        REPO_ROOT.resolve().parent / "alpaca" / "alpaca",
    ]
    for cand in candidates:
        if cand.is_file():
            return cand

    which_bin = shutil.which("alpaca")
    if which_bin:
        return Path(which_bin).resolve()

    raise FileNotFoundError(
        "Could not find 'alpaca' binary. Place it in <folder-name>/alpaca/alpaca or pass --alpaca."
    )


def discover_gguf_model(workspace: Path, alpaca_dir: Path, explicit_model: Path | None = None) -> Path:
    """Locate the single .gguf model in --model, <alpaca_dir>/, <cwd>/model/, or <RSI>/model/."""
    if explicit_model is not None:
        model_path = explicit_model.expanduser().resolve()
        if not model_path.is_file():
            raise FileNotFoundError(f"Model file not found: {model_path}")
        if model_path.suffix.lower() != ".gguf":
            raise ValueError(f"Expected a .gguf file, got: {model_path.name}")
        return model_path

    search_dirs = [
        alpaca_dir.resolve(),
        alpaca_dir.resolve() / "model",
        workspace.resolve() / "alpaca",
        workspace.resolve() / "model",
        workspace.resolve() / "RSI" / "model",
        REPO_ROOT.resolve() / "model",
    ]
    seen: set[Path] = set()
    for d in search_dirs:
        if d in seen or not d.is_dir():
            continue
        seen.add(d)
        ggufs = sorted(p for p in d.iterdir() if p.is_file() and p.suffix.lower() == ".gguf")
        if len(ggufs) == 1:
            return ggufs[0]
        if len(ggufs) > 1:
            names = ", ".join(p.name for p in ggufs)
            raise ValueError(f"Expected 1 .gguf file in {d}, found {len(ggufs)}: {names}")

    raise FileNotFoundError(
        "No .gguf model found. Put one .gguf file inside <folder-name>/alpaca/ or pass --model."
    )


class AlpacaModelClient:
    """Drives the standalone Linux `alpaca` binary over stdin/stdout."""

    def __init__(
        self,
        alpaca_bin: Path,
        model_path: Path,
        *,
        ctx: int = 4096,
        threads: int = 0,
        temperature: float = 0.2,
        timeout: int = 300,
    ) -> None:
        self.alpaca_bin = alpaca_bin
        self.model_path = model_path
        self.timeout = timeout

        if not os.access(alpaca_bin, os.X_OK):
            os.chmod(alpaca_bin, os.stat(alpaca_bin).st_mode | 0o111)

        cmd = [
            str(alpaca_bin),
            "--model",
            str(model_path),
            "--ctx",
            str(ctx),
            "--temp",
            str(temperature),
        ]
        if threads > 0:
            cmd.extend(["--threads", str(threads)])

        self._proc = subprocess.Popen(
            cmd,
            cwd=str(alpaca_bin.parent),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        self._lock = threading.Lock()
        self._wait_until_prompt()

    def _read_until_prompt(self) -> str:
        assert self._proc.stdout is not None
        buf: list[str] = []
        deadline = time.monotonic() + self.timeout
        marker = "You > "
        while time.monotonic() < deadline:
            ch = self._proc.stdout.read(1)
            if ch == "":
                if self._proc.poll() is not None:
                    raise RuntimeError(
                        f"alpaca exited unexpectedly (code {self._proc.returncode}): {''.join(buf)}"
                    )
                time.sleep(0.01)
                continue
            buf.append(ch)
            if len(buf) >= len(marker) and "".join(buf[-len(marker):]) == marker:
                return "".join(buf[:-len(marker)])
        raise TimeoutError("Timed out waiting for alpaca response.")

    def _wait_until_prompt(self) -> None:
        self._read_until_prompt()

    def complete(self, prompt: str, max_new_tokens: int) -> str:
        del max_new_tokens  # Managed by alpaca's ctx/server settings
        with self._lock:
            assert self._proc.stdin is not None
            # Clear prior alpaca chat history so mini_coding_agent manages context cleanly
            self._proc.stdin.write("/clear\n")
            self._proc.stdin.flush()
            self._read_until_prompt()

            # Send full prompt as a single burst (alpaca coalesces lines within 20ms)
            self._proc.stdin.write(prompt.rstrip("\n") + "\n")
            self._proc.stdin.flush()
            raw = self._read_until_prompt()

        marker = "Alpaca > "
        idx = raw.find(marker)
        if idx != -1:
            return raw[idx + len(marker):].strip()
        return raw.strip()

    def close(self) -> None:
        if self._proc.poll() is None:
            try:
                if self._proc.stdin:
                    self._proc.stdin.write("/exit\n")
                    self._proc.stdin.flush()
                self._proc.wait(timeout=3)
            except Exception:
                self._proc.kill()


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rsi-harness",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
        description="Minimal coding agent (mini-coding-agent) powered by the Alpaca Linux binary.",
    )
    parser.add_argument("prompt", nargs="*", help="Optional one-shot prompt.")
    parser.add_argument("--cwd", default=".", help="Workspace directory.")
    parser.add_argument("--alpaca", type=Path, default=None, help="Path to the alpaca Linux binary.")
    parser.add_argument("--model", type=Path, default=None, help="Path to a .gguf model file.")
    parser.add_argument("--ctx", type=int, default=4096, help="Context window size.")
    parser.add_argument("--threads", type=int, default=0, help="CPU threads (0 = auto).")
    parser.add_argument(
        "--approval",
        choices=("ask", "auto", "never"),
        default="ask",
        help="Approval policy for file writes and commands.",
    )
    parser.add_argument("--max-steps", type=int, default=6, help="Max tool/model steps per request.")
    parser.add_argument("--max-new-tokens", type=int, default=512, help="Max tokens per step.")
    parser.add_argument("--temperature", type=float, default=0.2, help="Sampling temperature.")
    parser.add_argument("--resume", default=None, help="Session id to resume or 'latest'.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    workspace_path = Path(args.cwd).resolve()

    try:
        alpaca_bin = discover_alpaca_binary(workspace_path, args.alpaca)
        model_path = discover_gguf_model(workspace_path, alpaca_bin.parent, args.model)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    mca.IGNORED_PATH_NAMES.update({"model", "alpaca"})

    workspace = mca.WorkspaceContext.build(str(workspace_path))
    store = mca.SessionStore(Path(workspace.repo_root) / ".mini-coding-agent" / "sessions")

    print(f"Starting alpaca ({alpaca_bin.name}) with {model_path.name}...")
    client = AlpacaModelClient(
        alpaca_bin,
        model_path,
        ctx=args.ctx,
        threads=args.threads,
        temperature=args.temperature,
    )

    try:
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

        print(
            f"Ready (model: {model_path.name}, workspace: {workspace.cwd}, approval: {agent.approval_policy}). "
            "Type /help or /exit."
        )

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

        while True:
            try:
                user_input = input("\nrsi-harness> ").strip()
            except (EOFError, KeyboardInterrupt):
                print("")
                return 0

            if not user_input:
                continue
            if user_input in {"/exit", "/quit"}:
                return 0
            if user_input == "/help":
                print(mca.HELP_DETAILS)
                continue
            if user_input == "/memory":
                print(agent.memory_text())
                continue
            if user_input == "/session":
                print(agent.session_path)
                continue
            if user_input == "/reset":
                agent.reset()
                print("session reset")
                continue

            print()
            try:
                print(agent.ask(user_input))
            except RuntimeError as exc:
                print(str(exc), file=sys.stderr)
    finally:
        client.close()


if __name__ == "__main__":
    raise SystemExit(main())
