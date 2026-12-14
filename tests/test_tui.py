import asyncio
from pathlib import Path

from rsi_harness.agent import HarnessAgent
from rsi_harness.model import MockBackend
from rsi_harness.sandbox import SandboxFS
from rsi_harness.tui import RSIHarnessApp


def test_tui_submits_prompt_and_renders_reply(tmp_path: Path) -> None:
    fs = SandboxFS(tmp_path)
    backend = MockBackend(
        responses=[{"role": "assistant", "content": "Hello! How can I help?"}],
        model_name="qwen2.5-coder-0.5b-instruct-q4_0.gguf",
    )
    agent = HarnessAgent(backend, fs)
    app = RSIHarnessApp(agent)

    async def _run() -> None:
        async with app.run_test() as pilot:
            await pilot.press("h", "i", "enter")
            for _ in range(20):
                if not app._busy:
                    break
                await asyncio.sleep(0.05)
            log = app.query_one("#chat-log")
            rendered = "\n".join(line.text for line in log.lines)
            assert "> You: hi" in rendered
            assert "Hello! How can I help?" in rendered

    asyncio.run(_run())
