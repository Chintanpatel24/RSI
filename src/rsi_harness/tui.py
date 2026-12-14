"""Textual TUI for the RSI sandboxed harness (single-pane coding-agent layout)."""

from __future__ import annotations

import time

from textual import work
from textual.app import App, ComposeResult
from textual.containers import Horizontal
from textual.widgets import Footer, Header, Input, LoadingIndicator, RichLog, Static

from .agent import AgentEvent, HarnessAgent


class RSIHarnessApp(App[None]):
    """Interactive coding-agent TUI with live loading state and tool log."""

    CSS = """
    Screen {
        layout: vertical;
    }
    #chat-log {
        height: 1fr;
        border: solid $panel;
        padding: 0 1;
    }
    #status-bar {
        height: 1;
        padding: 0 1;
        display: none;
        background: $boost;
    }
    #status-bar.visible {
        display: block;
        layout: horizontal;
    }
    #status-spinner {
        width: 4;
        height: 1;
        color: $accent;
    }
    #status-text {
        width: 1fr;
        height: 1;
        color: $text-muted;
    }
    #prompt-input {
        dock: bottom;
        margin-top: 1;
    }
    """

    BINDINGS = [
        ("ctrl+c", "quit", "Quit"),
        ("ctrl+l", "clear_log", "Clear"),
    ]

    def __init__(self, agent: HarnessAgent) -> None:
        super().__init__()
        self.agent = agent
        self.title = f"RSI Harness - {agent.backend.model_name}"
        self.sub_title = f"Sandbox: {agent.sandbox.root}"
        self._busy = False
        self._turn_started = 0.0
        self._status_label = "Thinking..."
        self._gen_chars = 0

    def compose(self) -> ComposeResult:
        yield Header()
        yield RichLog(id="chat-log", wrap=True, markup=True)
        with Horizontal(id="status-bar"):
            yield LoadingIndicator(id="status-spinner")
            yield Static("", id="status-text")
        yield Input(placeholder="Ask anything or give a file task...", id="prompt-input")
        yield Footer()

    def on_mount(self) -> None:
        log = self.query_one("#chat-log", RichLog)
        log.write(f"[bold green]Model:[/bold green] {self.agent.backend.model_name}")
        log.write(f"[bold cyan]Sandbox:[/bold cyan] {self.agent.sandbox.root}")
        log.write("[dim]Type a message or file task below and press Enter.[/dim]")
        self.set_interval(0.2, self._tick_status)
        self.query_one("#prompt-input", Input).focus()

    def action_clear_log(self) -> None:
        self.query_one("#chat-log", RichLog).clear()

    def _tick_status(self) -> None:
        if not self._busy:
            return
        elapsed = time.monotonic() - self._turn_started
        extra = f" ({self._gen_chars} chars, {elapsed:.1f}s)" if self._gen_chars > 0 else f" ({elapsed:.1f}s)"
        self.query_one("#status-text", Static).update(f"{self._status_label}{extra}")

    def _set_busy(self, busy: bool, label: str = "Thinking...") -> None:
        self._busy = busy
        self._status_label = label
        status_bar = self.query_one("#status-bar", Horizontal)
        inp = self.query_one("#prompt-input", Input)
        if busy:
            self._turn_started = time.monotonic()
            self._gen_chars = 0
            status_bar.add_class("visible")
            self._tick_status()
            inp.disabled = True
        else:
            status_bar.remove_class("visible")
            inp.disabled = False
            inp.focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        prompt = event.value.strip()
        if not prompt or self._busy:
            return
        self.query_one("#prompt-input", Input).value = ""
        log = self.query_one("#chat-log", RichLog)
        log.write(f"\n[bold yellow]> You:[/bold yellow] {prompt}")
        self._set_busy(True, "Thinking...")
        self._run_agent_turn(prompt)

    def _handle_agent_event(self, event: AgentEvent) -> None:
        log = self.query_one("#chat-log", RichLog)
        if event.kind == "thinking":
            self._status_label = "Thinking..."
            self._gen_chars = 0
        elif event.kind == "token":
            self._status_label = "Generating"
            self._gen_chars += len(event.text)
        elif event.kind == "tool_call":
            self._status_label = f"Running {event.text.split('(')[0]}..."
            log.write(f"  [dim][tool][/dim] [cyan]{event.text}[/cyan]")
        elif event.kind == "tool_result":
            preview = event.text if len(event.text) <= 300 else event.text[:297] + "..."
            tag = "[green][ok][/green]" if not preview.startswith("Error:") else "[red][err][/red]"
            log.write(f"  {tag} {preview}")
        elif event.kind == "assistant":
            log.write(f"[bold magenta]Model:[/bold magenta] {event.text}")
        elif event.kind == "max_turns":
            log.write(f"[bold red]{event.text}[/bold red]")

    @work(thread=True)
    def _run_agent_turn(self, prompt: str) -> None:
        self.agent.on_event = lambda ev: self.call_from_thread(self._handle_agent_event, ev)
        try:
            self.agent.run_turn(prompt)
        except Exception as exc:
            self.call_from_thread(
                self.query_one("#chat-log", RichLog).write,
                f"[bold red]Error:[/bold red] {exc}",
            )
        finally:
            self.call_from_thread(self._set_busy, False)
