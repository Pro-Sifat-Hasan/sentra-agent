from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional


@dataclass
class ToolResult:
    ok: bool
    message: str
    data: Optional[Dict[str, Any]] = None
    requires_confirmation: bool = False


ToolFn = Callable[[Dict[str, Any]], ToolResult]


class ToolRegistry:
    """Registry Pattern — maps tool names to callables at runtime.

    Supports both explicit registration and decorator-style registration::

        registry = ToolRegistry()

        @registry.tool("my_tool")
        def my_tool(args: Dict[str, Any]) -> ToolResult:
            ...
    """

    def __init__(self) -> None:
        self._tools: Dict[str, ToolFn] = {}

    def register(self, name: str, fn: ToolFn) -> None:
        self._tools[name] = fn

    def tool(self, name: str) -> Callable[[ToolFn], ToolFn]:
        """Decorator that registers a function under *name*."""
        def decorator(fn: ToolFn) -> ToolFn:
            self.register(name, fn)
            return fn
        return decorator

    def get(self, name: str) -> ToolFn:
        if name not in self._tools:
            raise KeyError(f"Tool not found: {name!r}. Available: {self.list()}")
        return self._tools[name]

    def list(self) -> List[str]:
        return sorted(self._tools.keys())

    def __contains__(self, name: str) -> bool:
        return name in self._tools
