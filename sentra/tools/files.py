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
    
    lines = text.splitlines()
    total_lines = len(lines)

    start_line = args.get("start_line", 1)
    end_line = args.get("end_line")

    if not isinstance(start_line, int) or start_line < 1:
        start_line = 1

    if end_line is None or not isinstance(end_line, int) or end_line <= 0 or end_line > total_lines:
        end_line = total_lines

    if start_line > end_line:
        start_line, end_line = end_line, start_line

    selected_lines = lines[start_line - 1:end_line]
    text = "\n".join(selected_lines)

    max_chars = args.get("max_chars", _MAX_READ_CHARS)
    if not isinstance(max_chars, int) or max_chars <= 0:
        max_chars = _MAX_READ_CHARS

    truncated = len(text) > max_chars
    if truncated:
        text = text[:max_chars]

    return ToolResult(
            True,
            f"Read lines {start_line}-{end_line} (Total file lines: {total_lines}) from {path.name}.",
            data={
                "path": str(path), 
                "content": text, 
                "truncated": truncated,
                "lines_read": f"{start_line}-{end_line}"
            },
    )

# =====================================================================
# FUNCTION 1: Strictly for creating BRAND NEW files safely
# =====================================================================
def write_file(args: Dict[str, Any]) -> ToolResult:
    """Write text to a file *only* if it does not already exist."""
    raw = (args.get("path") or "").strip()
    if not raw:
        return ToolResult(False, "No path provided.")
        
    content = args.get("content")
    if content is None:
        return ToolResult(False, "No content provided.")

    path = Path(os.path.expandvars(os.path.expanduser(raw)))

    # --- SENIOR SAFE GUARD: Prevent overwriting ---
    if path.exists():
        return ToolResult(
            False, 
            f"Safety Conflict: File already exists at '{path}'. Use 'edit_file' instead."
        )

    try:
        # Create parent folders if they don't exist
        path.parent.mkdir(parents=True, exist_ok=True)
        
        # Write the fresh file
        path.write_text(str(content), encoding="utf-8")
    except Exception as exc:
        return ToolResult(False, f"Failed to create new file: {exc}")

    return ToolResult(
        True,
        f"Successfully created and wrote new file: {path.name}.",
        data={"path": str(path), "bytes": len(str(content))},
    )


# =====================================================================
# FUNCTION 2: Strictly for modifying EXACT lines in EXISTING files
# =====================================================================
def edit_file(args: Dict[str, Any]) -> ToolResult:
    """Modify a specific line number inside an existing file securely."""
    raw = (args.get("path") or "").strip()
    if not raw:
        return ToolResult(False, "No path provided.")

    path = Path(os.path.expandvars(os.path.expanduser(raw)))

    # --- SENIOR SAFE GUARD: Ensure file exists ---
    if not path.exists():
        return ToolResult(False, f"Target file does not exist: '{path}'. Use 'write_new_file' first.")
    if path.is_dir():
        return ToolResult(False, f"Target path is a directory, cannot edit text: '{path}'")

    # Extract target line number and new content
    line_number = args.get("line_number")
    new_content = args.get("content")

    if line_number is None or not isinstance(line_number, int) or line_number < 1:
        return ToolResult(False, "A valid positive integer 'line_number' is required.")
    if new_content is None:
        return ToolResult(False, "No replacement 'content' provided.")

    try:
        # 1. Read existing file cleanly
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        total_lines = len(lines)

        # 2. Defensive check: If line number is completely out of range
        if line_number > total_lines:
            return ToolResult(
                False, 
                f"Line number {line_number} is out of bounds. File only has {total_lines} lines."
            )

        # 3. Edit the line safely (Adjusting human 1-index to computer 0-index)
        lines[line_number - 1] = str(new_content)

        # 4. Save safely back to disk
        path.write_text("\n".join(lines), encoding="utf-8")

    except Exception as exc:
        return ToolResult(False, f"Failed during file edit transaction: {exc}")

    return ToolResult(
        True,
        f"Successfully modified line {line_number} in {path.name}.",
        data={"path": str(path), "total_lines": len(lines)},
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
