# RSI Harness

Self-managed GGUF sandboxed agent harness for Recursive Self-Improvement (RSI).

Phase 1 provides an isolated filesystem sandbox and a Terminal User Interface (TUI) where a local `.gguf` model can inspect, create, edit, and delete files strictly inside the folder where the harness is opened, without code execution or access outside the sandbox.

See [rsi.md](rsi.md) for the full design specification and Phase 2 roadmap (weight editing and evaluation loops).

---

## Key Features (Phase 1)

- **Self-Managed GGUF Runtime**: Automatically discovers and loads the single `.gguf` model inside `<workspace>/model/` using `llama-cpp-python` (no external model server required).
- **Strict Sandbox Jail**: All file operations are jailed to the workspace folder where `rsi-harness` is opened (or `--sandbox <dir>`). Absolute paths, `../` traversals, and symlinks pointing outside the sandbox are blocked.
- **Model Protection**: The `model/` directory is hidden from directory listings and blocked from all AI file tools (`list_dir`, `read_file`, `write_file`, `edit_file`, `delete_file`) so the model cannot overwrite or corrupt its own `.gguf` file.
- **File-Only Toolset**: The AI can read, write, edit, list, and delete files, but cannot execute shell commands or compiled/interpreted code.
- **Small-Model Friendly Tool Parsing**: Supports both native OpenAI-style `tool_calls` and fallback `<tool_call>{...}</tool_call>` / fenced JSON blocks for small `.gguf` models.
- **Interactive TUI + One-Shot CLI**: Defaults to a `textual` TUI with a live file tree and chat/tool log, or runs headless via `--task "..."`.

---

## Requirements

- Linux / macOS (tested on Linux)
- Python 3.11+
- `uv` (recommended) or `pip`
- A local `.gguf` model file (for example, a small Qwen or Llama GGUF quantized model)

---

## Installation

1. Clone the repository and create a virtual environment:

```bash
git clone https://github.com/Chintanpatel24/RSI.git
cd RSI
uv venv
uv pip install -e ".[dev]"
```

2. If `llama-cpp-python` takes too long to compile from source, install the prebuilt CPU wheel:

```bash
uv pip install "llama-cpp-python>=0.3.0" --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
```

3. Verify the installation:

```bash
.venv/bin/rsi-harness --help
```

---

## Workspace Setup

Create any workspace folder (for example `rsi/`), create a `model/` subfolder inside it, and place **exactly one** `.gguf` file inside `model/`:

```text
rsi/
  model/
    your-small-model.gguf
```

Notes:
- If `model/` is missing, empty, or contains more than one `.gguf` file, `rsi-harness` exits with a clear error (unless you pass `--model /path/to/file.gguf` explicitly).
- Everything else inside `rsi/` is visible and editable by the AI. Nothing outside `rsi/` can be seen or modified.

---

## Usage

### 1. Interactive TUI (Default)

Move into your workspace folder (`rsi/`) and start the harness:

```bash
cd /path/to/rsi
/path/to/RSI/.venv/bin/rsi-harness
```

Or pass `--sandbox` from anywhere:

```bash
/path/to/RSI/.venv/bin/rsi-harness --sandbox /path/to/rsi
```

Inside the TUI:
- **Left Pane**: Live sandbox file tree (`model/`, `.git/`, `.venv/`, and `__pycache__/` are hidden). Refreshes automatically whenever the AI writes, edits, or deletes a file.
- **Right Pane**: Chat and tool execution log (`-> tool:` and `<- result:`) plus the prompt input bar at the bottom.
- **Keybindings**:
  - `Ctrl+R`: Manually refresh the file tree.
  - `Ctrl+C`: Quit the TUI.

Example prompt to test in the TUI:
```text
Create 4 different C++ class programs as .cpp files in this folder.
```
The model will create the 4 `.cpp` files inside `rsi/`, and they will appear immediately in the left file tree without being executed.

### 2. One-Shot CLI Mode

Run a single instruction without opening the TUI using `--task`:

```bash
/path/to/RSI/.venv/bin/rsi-harness --sandbox ./rsi --task "Create hello.cpp with a Hello class, then read it back."
```

### 3. CLI Options Reference

| Flag | Default | Description |
| --- | --- | --- |
| `--sandbox DIR` | `.` (current directory) | Root directory for the sandbox jail. |
| `--model PATH` | `<sandbox>/model/*.gguf` | Explicit path to a `.gguf` file (overrides `model/` auto-discovery). |
| `--task "..."` | `None` | Run a single prompt in CLI mode instead of launching the TUI. |
| `--max-turns N` | `15` | Maximum tool-call iterations allowed per user prompt. |
| `--ctx N` | `4096` | Context window size (`n_ctx`) passed to `llama.cpp`. |
| `--threads N` | `None` (`llama.cpp` default) | Number of CPU threads to use for inference. |

---

## Available Sandbox Tools (Phase 1)

The agent has access to five filesystem tools, all constrained to `--sandbox`:

- `list_dir(path=".")`: List files and subdirectories (excludes `model/`).
- `read_file(path, start_line=None, end_line=None)`: Read UTF-8 text files, optionally by 1-based line range.
- `write_file(path, content)`: Create or overwrite a file (creates parent directories inside the sandbox).
- `edit_file(path, old_text, new_text)`: Replace a unique exact substring in an existing file.
- `delete_file(path)`: Delete a file inside the sandbox.

---

## Project Structure

```text
RSI/
  pyproject.toml            # Package metadata, dependencies, and rsi-harness entrypoint
  rsi.md                    # Design spec and Phase 2 roadmap
  README.md                 # Documentation and usage guide
  src/rsi_harness/
    sandbox.py              # Path-jailed SandboxFS and model/ protection
    tools.py                # Tool schemas, structured/fallback parsing, and execution
    model.py                # .gguf discovery, LlamaCppGGUFBackend, and MockBackend
    agent.py                # Multi-turn HarnessAgent loop and event emitter
    tui.py                  # Textual TUI app (file tree + chat/tool log)
    cli.py                  # argparse CLI entrypoint (rsi-harness)
  tests/
    test_sandbox.py         # Sandbox jail, symlink escape, and model/ protection tests
    test_tools.py           # Structured and fallback tool-call parsing tests
    test_agent.py           # Model discovery and multi-turn agent tests
```

---

## Running Tests

```bash
.venv/bin/pytest -v
```

---

## Troubleshooting

- **`No model/ directory found` or `No .gguf file found`**: Make sure you are running `rsi-harness` inside a folder that has a `model/` subdirectory with one `.gguf` file, or pass `--sandbox /path/to/rsi` or `--model /path/to/file.gguf`.
- **`llama-cpp-python is not installed`**: Install `llama-cpp-python` inside `.venv` (see Installation).
- **Model outputs plain text instead of editing files**: Very small `.gguf` models occasionally ignore tool schemas. The harness already includes a `<tool_call>` JSON fallback parser in the system prompt, and increasing `--ctx` (e.g. `--ctx 8192`) or using an instruct-tuned `.gguf` model improves tool-call reliability.
