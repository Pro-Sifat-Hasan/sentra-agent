"""File-system tools — read, write, and list local files and folders."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List

from sentra.tools.base import ToolResult

# Cap how much text we ever hand back to the LLM so a huge file can't blow the
# context window or stall the pipeline.
_MAX_READ_CHARS = 20_000


def read_file(args: Dict[str, Any]) -> ToolResult:
    """Read a UTF-8 text file and return its (truncated) contents."""
    raw = (args.get("path") or "").strip()
    if not raw:
        return ToolResult(False, "No path provided.")

    path = Path(os.path.expandvars(os.path.expanduser(raw)))
    if not path.exists():
        return ToolResult(False, f"Path does not exist: {path}")
    if path.is_dir():
        return ToolResult(False, f"Path is a directory, not a file: {path}")

    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        return ToolResult(False, f"Failed to read file: {exc}")

    truncated = len(text) > _MAX_READ_CHARS
    if truncated:
        text = text[:_MAX_READ_CHARS]

    return ToolResult(
        True,
        f"Read {path.name}.",
        data={"path": str(path), "content": text, "truncated": truncated},
    )


def write_file(args: Dict[str, Any]) -> ToolResult:
    """Write text to a file, creating parent folders. Optionally append."""
    raw = (args.get("path") or "").strip()
    if not raw:
        return ToolResult(False, "No path provided.")
    content = args.get("content")
    if content is None:
        return ToolResult(False, "No content provided.")

    path = Path(os.path.expandvars(os.path.expanduser(raw)))
    append = bool(args.get("append", False))
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        mode = "a" if append else "w"
        with path.open(mode, encoding="utf-8") as f:
            f.write(str(content))
    except Exception as exc:
        return ToolResult(False, f"Failed to write file: {exc}")

    return ToolResult(
        True,
        f"{'Appended to' if append else 'Wrote'} {path.name}.",
        data={"path": str(path), "bytes": len(str(content))},
    )


def list_directory(args: Dict[str, Any]) -> ToolResult:
    """List the entries in a folder (defaults to the user's home directory)."""
    raw = (args.get("path") or "~").strip()
    path = Path(os.path.expandvars(os.path.expanduser(raw)))
    if not path.exists():
        return ToolResult(False, f"Path does not exist: {path}")
    if not path.is_dir():
        return ToolResult(False, f"Path is not a directory: {path}")

    try:
        entries: List[Dict[str, Any]] = []
        for entry in sorted(path.iterdir(), key=lambda p: (p.is_file(), p.name.lower())):
            try:
                size = entry.stat().st_size if entry.is_file() else None
            except Exception:
                size = None
            entries.append({"name": entry.name, "is_dir": entry.is_dir(), "size": size})
    except Exception as exc:
        return ToolResult(False, f"Failed to list directory: {exc}")

    return ToolResult(
        True,
        f"Listed {len(entries)} entries in {path}.",
        data={"path": str(path), "entries": entries},
    )
