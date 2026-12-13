# RSI Harness

Self-managed GGUF sandboxed agent harness for Recursive Self-Improvement (RSI).

Phase 1 provides an isolated filesystem sandbox and a Terminal User Interface (TUI) where a local `.gguf` model can inspect, create, edit, and delete files strictly inside the folder where the harness is opened, without code execution or access outside the sandbox.

See [rsi.md](rsi.md) for the full design specification and Phase 2 roadmap.

## Requirements

- Python 3.11+
- `uv` (or `pip`)
- One `.gguf` model file

## Installation

```bash
git clone https://github.com/Chintanpatel24/RSI.git
cd RSI
uv venv
uv pip install -e ".[dev]"
```

If `llama-cpp-python` needs a prebuilt CPU wheel on your machine:

```bash
uv pip install "llama-cpp-python>=0.3.0" --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
```

## Setup

Create a `model/` folder inside the workspace directory where you want to run the harness, and place **one** `.gguf` file inside it:

```text
exam/
  model/
    your-small-model.gguf
```

The `model/` directory is automatically hidden and protected from the AI's file tools in Phase 1.

## Usage

### Interactive TUI (Default)

Open a terminal inside your workspace folder (for example `exam/`) and run:

```bash
/path/to/RSI/.venv/bin/rsi-harness
```

- Left pane: live sandbox file tree (`Ctrl+R` to refresh, `Ctrl+C` to quit).
- Right pane: chat and tool execution log.
- Example prompt: `Create 4 different C++ class programs as .cpp files in this folder.`

### One-Shot CLI Mode

```bash
/path/to/RSI/.venv/bin/rsi-harness --sandbox ./exam --task "Create hello.cpp with a Hello class."
```

### Options

- `--sandbox DIR`: Sandbox root folder (defaults to current working directory `.`).
- `--model PATH`: Explicit path to a `.gguf` file (defaults to the single `.gguf` in `<sandbox>/model/`).
- `--task "..."`: Run a single task in CLI mode instead of launching the TUI.
- `--max-turns N`: Maximum tool-call iterations per prompt (default: `15`).
- `--ctx N`: GGUF context window size (default: `4096`).
- `--threads N`: Number of CPU threads for `llama.cpp`.

## Available Sandbox Tools (Phase 1)

- `list_dir(path=".")`
- `read_file(path, start_line=None, end_line=None)`
- `write_file(path, content)`
- `edit_file(path, old_text, new_text)`
- `delete_file(path)`

Shell and code execution are disabled in Phase 1.

## Running Tests

```bash
.venv/bin/pytest -v
```
