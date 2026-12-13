"""Path-jailed filesystem sandbox that hides and protects the model/ directory."""

from __future__ import annotations

from pathlib import Path


class SandboxError(Exception):
    """Base error for sandbox violations."""


class SandboxEscapeError(SandboxError):
    """Raised when a path attempts to escape the sandbox root."""


class SandboxProtectedError(SandboxError):
    """Raised when accessing a protected path such as model/."""


class SandboxFS:
    """Strict path-jailed filesystem rooted at a workspace directory."""

    PROTECTED_DIRS = frozenset({"model"})

    def __init__(self, root: Path | str) -> None:
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise ValueError(f"Sandbox root does not exist or is not a directory: {self.root}")

    def _resolve_safe(self, rel_path: str, *, allow_root: bool = False) -> Path:
        raw = Path(rel_path)
        if raw.is_absolute():
            raise SandboxEscapeError(f"Absolute paths are not allowed: {rel_path}")

        candidate = (self.root / raw).resolve()
        try:
            relative = candidate.relative_to(self.root)
        except ValueError as exc:
            raise SandboxEscapeError(f"Path escapes sandbox root: {rel_path}") from exc

        if not allow_root and relative == Path("."):
            raise SandboxError("Operation requires a file or subdirectory path, not '.'")

        if relative.parts and (
            relative.parts[0] in self.PROTECTED_DIRS
            or (len(relative.parts) >= 2 and relative.parts[0] == "RSI" and relative.parts[1] in self.PROTECTED_DIRS)
        ):
            raise SandboxProtectedError(
                "Access to protected directory 'model/' is not allowed"
            )

        return candidate

    def list_dir(self, path: str = ".") -> list[str]:
        """List files and subdirectories inside the sandbox (excluding model/)."""
        target = self._resolve_safe(path, allow_root=True)
        if not target.is_dir():
            raise SandboxError(f"Not a directory: {path}")

        entries: list[str] = []
        hide_model = target == self.root or target == (self.root / "RSI")
        for item in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            if hide_model and item.name in self.PROTECTED_DIRS:
                continue
            # Also skip symlinks that point outside the sandbox
            try:
                item.resolve().relative_to(self.root)
            except ValueError:
                continue
            suffix = "/" if item.is_dir() else ""
            entries.append(f"{item.name}{suffix}")
        return entries

    def read_file(
        self,
        path: str,
        start_line: int | None = None,
        end_line: int | None = None,
    ) -> str:
        """Read a UTF-8 text file inside the sandbox, optionally slicing by 1-based lines."""
        target = self._resolve_safe(path)
        if not target.is_file():
            raise SandboxError(f"File not found: {path}")

        text = target.read_text(encoding="utf-8", errors="replace")
        if start_line is None and end_line is None:
            return text

        lines = text.splitlines(keepends=True)
        start_idx = max(0, (start_line or 1) - 1)
        end_idx = len(lines) if end_line is None else max(start_idx, end_line)
        return "".join(lines[start_idx:end_idx])

    def write_file(self, path: str, content: str) -> str:
        """Create or overwrite a file inside the sandbox."""
        target = self._resolve_safe(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        # Re-verify parent wasn't a symlink outside root
        target.parent.resolve().relative_to(self.root)
        target.write_text(content, encoding="utf-8")
        return f"Wrote {len(content)} chars to {path}"

    def edit_file(self, path: str, old_text: str, new_text: str) -> str:
        """Replace exact occurrences of old_text with new_text in a sandbox file."""
        target = self._resolve_safe(path)
        if not target.is_file():
            raise SandboxError(f"File not found: {path}")

        content = target.read_text(encoding="utf-8")
        count = content.count(old_text)
        if count == 0:
            raise SandboxError(f"Target text not found in {path}")
        if count > 1:
            raise SandboxError(
                f"Target text matched {count} times in {path}; provide more surrounding context"
            )

        updated = content.replace(old_text, new_text, 1)
        target.write_text(updated, encoding="utf-8")
        return f"Edited {path}"

    def delete_file(self, path: str) -> str:
        """Delete a file inside the sandbox."""
        target = self._resolve_safe(path)
        if not target.is_file():
            raise SandboxError(f"File not found: {path}")
        target.unlink()
        return f"Deleted {path}"
