# RSI Harness

Self-managed GGUF sandboxed agent harness for Recursive Self-Improvement (RSI) on Linux.

Phase 1 gives a local `.gguf` model an isolated file sandbox and a Terminal User Interface (TUI) so it can read, create, edit, and delete files strictly inside the folder where you open it, without running code or seeing anything outside that folder.

See [rsi.md](rsi.md) for the full design spec and Phase 2 roadmap (weight editing and evaluation loops).

---

## Folder Layout

You have one folder `<folder-name>` where you want to work. Inside `<folder-name>`, clone `RSI`, and manually create `RSI/model/` with **one** `.gguf` model file inside it:

```text
<folder-name>/
  RSI/
    model/
      your-model.gguf
```

- The AI works inside `<folder-name>/` and cannot see or touch anything outside `<folder-name>/`.
- `RSI/model/` is hidden and protected from all AI file tools so the model cannot delete or corrupt its own `.gguf` file.

---

## Setup (Linux)

1. Go into your folder and clone the repo:

```bash
cd <folder-name>
git clone https://github.com/Chintanpatel24/RSI.git
```

2. Create the `model/` folder inside `RSI/` and put your single `.gguf` file in it:

```bash
mkdir -p RSI/model
cp /path/to/your-model.gguf RSI/model/
```

3. Install dependencies inside `RSI/`:

```bash
cd RSI
uv venv
uv pip install -e ".[dev]"
```

If `llama-cpp-python` takes too long to compile from source, install the prebuilt CPU wheel:

```bash
uv pip install "llama-cpp-python>=0.3.0" --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
```

4. Go back to `<folder-name>` (where you want the AI to work):

```bash
cd ..
```

---

## How to Run

From inside `<folder-name>/`, launch the TUI:

```bash
./RSI/.venv/bin/rsi-harness
```

What happens:
1. It automatically finds the `.gguf` file inside `RSI/model/` and loads it.
2. It jails the AI strictly to `<folder-name>/`.
3. It opens the TUI:
   - **Left pane**: live file tree of `<folder-name>/` (`Ctrl+R` to refresh, `Ctrl+C` to quit).
   - **Right pane**: chat and tool log (`-> tool:` and `<- result:`) with the prompt box at the bottom.

Example prompt to type in the TUI:
```text
Create 4 different C++ class programs as .cpp files in this folder.
```
The model will create the 4 `.cpp` files inside `<folder-name>/` and they will appear in the file tree, without executing them.

### One-Shot CLI Mode

To run a single prompt without the TUI:

```bash
./RSI/.venv/bin/rsi-harness --task "Create hello.cpp with a Hello class, then read it back."
```

### CLI Options

| Flag | Default | Description |
| --- | --- | --- |
| `--sandbox DIR` | `.` (current folder) | Folder where the AI is jailed. |
| `--model PATH` | `RSI/model/*.gguf` | Explicit `.gguf` file path (optional). |
| `--task "..."` | `None` | Run one prompt in the terminal instead of the TUI. |
| `--max-turns N` | `15` | Max tool-call steps per prompt. |
| `--ctx N` | `4096` | Context window size for `llama.cpp`. |
| `--threads N` | `None` | CPU thread count for `llama.cpp`. |

---

## Available Sandbox Tools (Phase 1)

- `list_dir(path=".")`
- `read_file(path, start_line=None, end_line=None)`
- `write_file(path, content)`
- `edit_file(path, old_text, new_text)`
- `delete_file(path)`

Shell and code execution are disabled in Phase 1.

---

## Running Tests

From inside `RSI/`:

```bash
.venv/bin/pytest -v
```
