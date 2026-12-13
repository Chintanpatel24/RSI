# RSI Harness Specification (`rsi.md`)

> Living design & architecture specification for the Recursive Self-Improvement (RSI) sandboxed harness.

## 1. Vision
Build a custom harness where an AI model (a small local downloaded model, or a stronger/frontier model targeting a small model like Qwen) can operate inside an isolated sandbox, inspect and modify files, and eventually modify/tune its own weights and evaluate improvements (e.g., math benchmarks).

## 2. Phased Roadmap

### Phase 1: Sandboxed File & Tool Harness (Current Scope)
- **Goal**: Give the AI a safe, deterministic sandbox where it can run in an agent loop and perform basic file operations (`read_file`, `write_file`, `edit_file`, `list_dir`, etc.) within the sandbox root.
- **Non-Goals for Phase 1**:
  - Weight-editing, LoRA/fine-tuning, or gradient updates (deferred to Phase 2).
  - Truth/verification/benchmark scoring loop (deferred to Phase 2).

### Phase 2: Self-Modification & Evaluation (Future Scope)
- Connect weight/checkpoint inspection and modification tools (e.g., PyTorch / HF / LoRA / activation or weight patching).
- Add evaluation harness (e.g., math score tracking) and rollback/checkpointing on regression.

## 3. Phase 1 Design Decisions (Locked)
1. **Model Connection**: Self-managed `.gguf` loading via `llama-cpp-python` (auto-discovers the single `.gguf` inside `<sandbox>/model/`, or accepts `--model`).
2. **Sandbox Boundary**: Path-jailed `SandboxFS` rooted at the folder where `rsi-harness` is opened (`.` by default, or `--sandbox <dir>`). Resolves symlinks and blocks `../` or symlink escapes.
3. **Model Folder Protection**: `<sandbox>/model/` is hidden and protected from all AI file tools in Phase 1 so the model cannot corrupt or delete its own `.gguf` weights.
4. **Allowed Tools in Phase 1**: File tools only — `list_dir`, `read_file`, `write_file`, `edit_file`, `delete_file` (no shell or code execution).
5. **Control Mode**: Interactive TUI (`textual`) by default when running `rsi-harness`, plus `--task "..."` for one-shot CLI runs and `--max-turns` guard.
