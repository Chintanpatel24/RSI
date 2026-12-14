# RSI

>[!IMPORTANT]
>- This is a hobby project and that's why everything is well documented in my mind but not yet in the README.
>- wanna know a very beginning step - looks this pdf [RSI beginning steps](RSI-beginning.pdf)


## Folder Layout

Inside your working folder `<folder-name>`, put two folders:
1. `RSI/` (this repo)
2. `alpaca/` containing the `alpaca` Linux binary and **one** `.gguf` model file:

```text
<folder-name>/
  RSI/
  alpaca/
    alpaca
    your-model.gguf
```


## Quick Start (Linux, No Compilation Needed)

1. Go into your folder and clone `RSI`:

```bash
cd <folder-name>
git clone https://github.com/Chintanpatel24/RSI.git
```

2. Create `alpaca/` and place the `alpaca` Linux binary and your `.gguf` model inside it:

```bash
mkdir -p alpaca
cp /path/to/alpaca alpaca/alpaca
chmod +x alpaca/alpaca
cp /path/to/your-model.gguf alpaca/
```

3. Run directly with Python (no `pip install` or `uv` required):

```bash
PYTHONPATH=./RSI python3 -m rsi_harness.alpaca_runner
```

Or install the `rsi-harness` command once into a venv:

```bash
cd RSI && python3 -m venv .venv && .venv/bin/pip install --no-build-isolation -e .
cd ..
./RSI/.venv/bin/rsi-harness
```


## Docker or Podman (Optional)

1. Build the lightweight image (takes a few seconds, no C++ compiler needed):

```bash
docker build -t rsi-harness ./RSI
# or with Podman:
podman build -t rsi-harness ./RSI
```

2. Run from `<folder-name>/`:

```bash
# Docker
docker run -it --rm -v "$PWD:/workspace" rsi-harness

# Podman
podman run -it --rm --userns=keep-id -v "$PWD:/workspace:Z" rsi-harness
```


## CLI Options

| Flag | Default | Description |
| --- | --- | --- |
| `--cwd DIR` | `.` (current folder) | Workspace directory. |
| `--alpaca PATH` | `alpaca/alpaca` | Explicit path to the `alpaca` binary. |
| `--model PATH` | `alpaca/*.gguf` | Explicit `.gguf` file path (optional). |
| `--approval` | `ask` | Tool approval policy (`ask`, `auto`, `never`). |
| `--max-steps N` | `6` | Max tool/model steps per request. |
| `--max-new-tokens N` | `512` | Max output tokens per step. |
| `--ctx N` | `4096` | Context window size passed to `alpaca`. |
| `--threads N` | `0` (auto) | CPU thread count passed to `alpaca`. |
| `--resume ID` | `None` | Resume a saved session ID or `latest`. |

One-shot prompt example:
```bash
PYTHONPATH=./RSI python3 -m rsi_harness.alpaca_runner "Create 4 different C++ class programs as .cpp files."
```

## RSI is based on many parts.

- [Alpaca](https://github.com/Chintanpatel24/Alpaca) - The most portable software to run an AI model without any software setup.
- [gantry](https://github.com/Chintanpatel24/gantry) - Will make open source soon (type of harness)
- [transducer](https://github.com/Chintanpatel24/transducer) - Will make open source soon (kind of Transformer)
- [broom](https://github.com/Chintanpatel24/broom) - Will make open source soon (a base system for this all)
- and soo on....
  
## Multi-License

- Repository wrapper, `rsi_harness/alpaca_runner.py`, `Dockerfile`, and configuration: **BSD 3-Clause License** ([LICENSE](LICENSE)).
- `rsi_harness/mini_coding_agent.py`: **Apache License 2.0** from [rasbt/mini-coding-agent](https://github.com/rasbt/mini-coding-agent) ([rsi_harness/LICENSE](rsi_harness/LICENSE)).
