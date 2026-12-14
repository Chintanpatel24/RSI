# RSI Harness

Local GGUF coding agent harness powered by [rasbt/mini-coding-agent](https://github.com/rasbt/mini-coding-agent) and `llama-cpp-python` on Linux.

---

## Folder Layout

Inside your working folder `<folder-name>`, clone `RSI` and create `RSI/model/` with **one** `.gguf` model file inside it:

```text
<folder-name>/
  RSI/
    model/
      your-model.gguf
```

---

## Quick Start with Docker or Podman (Recommended)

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

4. Run from `<folder-name>/`:

With Docker:
```bash
docker run -it --rm -v "$PWD:/workspace" rsi-harness
```

With Podman (`--userns=keep-id` keeps host file ownership, `:Z` handles SELinux labels if enabled):
```bash
podman run -it --rm --userns=keep-id -v "$PWD:/workspace:Z" rsi-harness
```

---

## Alternative: Local Setup (Linux, without Docker)

1. Go into `RSI/` and install into `.venv`:

```bash
cd <folder-name>/RSI
uv venv
uv pip install -e .
```

If `llama-cpp-python` takes too long to compile from source, install the prebuilt CPU wheel:

```bash
uv pip install "llama-cpp-python>=0.3.0" --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
```

2. Go back to `<folder-name>/` and launch:

```bash
cd ..
./RSI/.venv/bin/rsi-harness
```

---

## CLI Options

| Flag | Default | Description |
| --- | --- | --- |
| `--cwd DIR` | `.` (current folder) | Workspace directory. |
| `--model PATH` | `RSI/model/*.gguf` | Explicit `.gguf` file path (optional). |
| `--approval` | `ask` | Tool approval policy (`ask`, `auto`, `never`). |
| `--max-steps N` | `6` | Max tool/model steps per request. |
| `--max-new-tokens N` | `512` | Max output tokens per step. |
| `--ctx N` | `4096` | Context window size for `llama.cpp`. |
| `--threads N` | `None` | CPU thread count for `llama.cpp`. |
| `--resume ID` | `None` | Resume a saved session ID or `latest`. |

One-shot prompt example:
```bash
./RSI/.venv/bin/rsi-harness "Create 4 different C++ class programs as .cpp files."
```

---

## Multi-License

- Repository wrapper, `rsi_harness/gguf_runner.py`, `Dockerfile`, and configuration: **BSD 3-Clause License** ([LICENSE](LICENSE)).
- `rsi_harness/mini_coding_agent.py`: **Apache License 2.0** from [rasbt/mini-coding-agent](https://github.com/rasbt/mini-coding-agent) ([rsi_harness/LICENSE](rsi_harness/LICENSE)).
