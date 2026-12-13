"""Textual TUI for the RSI sandboxed harness."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from textual import work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import DirectoryTree, Footer, Header, Input, RichLog

from .agent import AgentEvent, HarnessAgent


class SandboxDirectoryTree(DirectoryTree):
    """DirectoryTree that hides the protected model/ folder and .git/."""

    HIDDEN_NAMES = frozenset({"model", ".git", "__pycache__", ".venv"})

    def filter_paths(self, paths: Iterable[Path]) -> Iterable[Path]:
        return [p for p in paths if p.name not in self.HIDDEN_NAMES]


class RSIHarnessApp(App[None]):
    """Interactive TUI with a live sandbox file tree and chat/tool log."""

    CSS = """
    Screen {
        layout: vertical;
    }
    #workspace {
        height: 1fr;
    }
    #tree-pane {
        width: 32;
        border: solid $accent;
    }
    #chat-pane {
        width: 1fr;
        layout: vertical;
    }
    #chat-log {
        height: 1fr;
        border: solid $panel;
        padding: 0 1;
    }
    #prompt-input {
        dock: bottom;
        margin-top: 1;
    }
    """

    BINDINGS = [
        ("ctrl+c", "quit", "Quit"),
        ("ctrl+r", "refresh_tree", "Refresh Files"),
    ]

    def __init__(self, agent: HarnessAgent) -> None:
        super().__init__()
        self.agent = agent
        self.title = f"RSI Harness - {agent.backend.model_name}"
        self.sub_title = f"Sandbox: {agent.sandbox.root}"

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="workspace"):
            yield SandboxDirectoryTree(str(self.agent.sandbox.root), id="tree-pane")
            with Vertical(id="chat-pane"):
                yield RichLog(id="chat-log", wrap=True, markup=True)
                yield Input(placeholder="Ask the model to create, read, or edit files...", id="prompt-input")
        yield Footer()

    def on_mount(self) -> None:
        log = self.query_one("#chat-log", RichLog)
        log.write(f"[bold green]Loaded model:[/bold green] {self.agent.backend.model_name}")
        log.write(f"[bold cyan]Sandbox root:[/bold cyan] {self.agent.sandbox.root} (model/ hidden)")
        self.query_one("#prompt-input", Input).focus()

    def action_refresh_tree(self) -> None:
        self.query_one("#tree-pane", SandboxDirectoryTree).reload()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        prompt = event.value.strip()
        if not prompt:
            return
        input_widget = self.query_one("#prompt-input", Input)
        input_widget.value = ""
        input_widget.disabled = True

        log = self.query_one("#chat-log", RichLog)
        log.write(f"\n[bold yellow]You:[/bold yellow] {prompt}")
        self._run_agent_turn(prompt)

    def _handle_agent_event(self, event: AgentEvent) -> None:
        log = self.query_one("#chat-log", RichLog)
        if event.kind == "tool_call":
            log.write(f"[dim]-> tool:[/dim] [cyan]{event.text}[/cyan]")
        elif event.kind == "tool_result":
            preview = event.text if len(event.text) <= 300 else event.text[:297] + "..."
            log.write(f"[dim]<- result:[/dim] {preview}")
            if event.mutated_files:
                self.query_one("#tree-pane", SandboxDirectoryTree).reload()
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
            def _re_enable() -> None:
                inp = self.query_one("#prompt-input", Input)
                inp.disabled = False
                inp.focus()

            self.call_from_thread(_re_enable)
