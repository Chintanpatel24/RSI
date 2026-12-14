>[!IMPORTANT]
>This is a hobby project and that's why everything is well documented in my mind but not in the readme.

# RSI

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

## Quick Start with Docker or Podman (Recommended - No Local Setup)

Build the container image once, then run it from any `<folder-name>/` without setting up Python or dependencies again.

1. Go into your folder and clone the repo:

```bash
cd <folder-name>
git clone https://github.com/Chintanpatel24/RSI.git
```

2. Create `RSI/model/` and put your single `.gguf` file inside it:

```bash
mkdir -p RSI/model
cp /path/to/your-model.gguf RSI/model/
```

3. Build the image (one-time):

With Docker:
```bash
docker build -t rsi-harness ./RSI
```

With Podman:
```bash
podman build -t rsi-harness ./RSI
```

4. Run the TUI from `<folder-name>/`:

With Docker:
```bash
docker run -it --rm -v "$PWD:/workspace" rsi-harness
```

With Podman (`--userns=keep-id` keeps your host file ownership, `:Z` handles SELinux labels if enabled):
```bash
podman run -it --rm --userns=keep-id -v "$PWD:/workspace:Z" rsi-harness
```

To run a one-shot task:

```bash
# Docker
docker run -it --rm -v "$PWD:/workspace" rsi-harness --task "Create 4 different C++ class programs as .cpp files in this folder."

# Podman
podman run -it --rm --userns=keep-id -v "$PWD:/workspace:Z" rsi-harness --task "Create 4 different C++ class programs as .cpp files in this folder."
```

---

## Alternative: Local Setup (Linux, without Docker)

1. Go into `RSI/` and install into `.venv`:

```bash
cd <folder-name>/RSI
uv venv
uv pip install -e ".[dev]"
```

If `llama-cpp-python` takes too long to compile from source, install the prebuilt CPU wheel:

```bash
uv pip install "llama-cpp-python>=0.3.0" --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
```

2. Go back to `<folder-name>/` and launch the TUI:

```bash
cd ..
./RSI/.venv/bin/rsi-harness
```

---

## How the TUI Works

- **Left pane**: live file tree of `<folder-name>/` (`Ctrl+R` to refresh, `Ctrl+C` to quit).
- **Right pane**: chat and tool log (`-> tool:` and `<- result:`) with the prompt box at the bottom.

Example prompt to type in the TUI:
```text
Create 4 different C++ class programs as .cpp files in this folder.
```
The model will create the 4 `.cpp` files inside `<folder-name>/` and they will appear in the file tree, without executing them.

### One-Shot CLI Mode (Local)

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
