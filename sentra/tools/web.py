from __future__ import annotations

import os
import webbrowser
from typing import Any, Dict
from urllib.parse import quote_plus

from sentra.tools.base import ToolResult


def open_url(args: Dict[str, Any]) -> ToolResult:
    url = (args.get("url") or "").strip()
    if not url:
        return ToolResult(False, "No URL provided.")
    webbrowser.open(url)
    return ToolResult(True, "Opened URL.")


def open_path(args: Dict[str, Any]) -> ToolResult:
    path = (args.get("path") or "").strip()
    if not path:
        return ToolResult(False, "No path provided.")
    try:
        os.startfile(path)
        return ToolResult(True, "Opened path.", data={"path": path})
    except Exception as exc:
        return ToolResult(False, f"Failed to open path: {exc}")


def search_web(args: Dict[str, Any]) -> ToolResult:
    query = (args.get("query") or "").strip()
    if not query:
        return ToolResult(False, "No search query provided.")
    url = f"https://www.google.com/search?q={quote_plus(query)}"
    webbrowser.open(url)
    return ToolResult(True, "Opened web search.", data={"url": url})
