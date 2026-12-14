# RSI Harness

Self-managed GGUF sandboxed chat and file harness on Linux.

Chat directly with your local `.gguf` model, and use simple slash commands (`/ls`, `/read`, `/write`, `/edit`, `/rm`) to create, read, and edit files strictly inside the folder where you open it.

---

## Folder Layout

Inside your working folder `<folder-name>`, clone `RSI` and create `RSI/model/` with **one** `.gguf` model file inside it:

```text
<folder-name>/
  RSI/
    model/
      your-model.gguf
```

- The harness works inside `<folder-name>/` and cannot see or touch anything outside `<folder-name>/`.
- `RSI/model/` is hidden and protected from all file commands.

---

## Quick Start with Docker or Podman (Recommended)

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

## Using the Harness

- **Normal chat**: Type anything (e.g. `hi`, `which model are you?`, `explain pointers in C++`) to chat directly with the model.
- **File commands**:
  - `/ls [dir]` - list files in the sandbox
  - `/read <file>` - read a file and add its contents to the chat context
  - `/write <file> <prompt>` - ask the model to generate `<file>` and save it
  - `/edit <file> <prompt>` - ask the model to update `<file>` and save it
  - `/rm <file>` - delete a file in the sandbox
  - `/clear` - clear chat history
  - `/help` - show commands
  - `/exit` or `/quit` - exit (`Ctrl+L` clears screen, `Ctrl+C` quits)

Example:
```text
/write car.cpp create a Car class in C++
/read car.cpp
/edit car.cpp add a brake() method
```

### One-Shot CLI Mode

```bash
./RSI/.venv/bin/rsi-harness --task "/write hello.cpp create a Hello class in C++"
```

### CLI Options

| Flag | Default | Description |
| --- | --- | --- |
| `--sandbox DIR` | `.` (current folder) | Folder where the sandbox is jailed. |
| `--model PATH` | `RSI/model/*.gguf` | Explicit `.gguf` file path (optional). |
| `--task "..."` | `None` | Run one prompt or `/command` without launching the TUI. |
| `--ctx N` | `4096` | Context window size for `llama.cpp`. |
| `--threads N` | `None` | CPU thread count for `llama.cpp`. |

---

## Running Tests

From inside `RSI/`:

```bash
.venv/bin/pytest -v
```
