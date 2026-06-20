"""Shared CLI widgets — arrow-key menus and prompts with one consistent style.

Thin wrappers over questionary so every screen looks the same and Ctrl+C is
handled gracefully (the prompts return ``None`` instead of raising).
"""
from __future__ import annotations

from typing import List, Optional, Sequence, Tuple

import questionary
from questionary import Choice, Style

# A calm, single-accent theme (cyan) — no loud colours, no clutter.
_STYLE = Style(
    [
        ("qmark", "fg:#4ea1ff bold"),
        ("question", "bold"),
        ("pointer", "fg:#4ea1ff bold"),
        ("highlighted", "fg:#4ea1ff bold"),
        ("selected", "fg:#4ea1ff"),
        ("answer", "fg:#4ea1ff bold"),
        ("instruction", "fg:#6c6c6c"),
        ("disabled", "fg:#6c6c6c italic"),
    ]
)

_POINTER = "›"


def select(
    message: str,
    choices: Sequence[Tuple[str, str]],
    default: Optional[str] = None,
) -> Optional[str]:
    """Arrow-key single-select. *choices* are (label, value); returns the value."""
    items: List[Choice] = [Choice(title=label, value=value) for label, value in choices]
    default_choice = next((c for c in items if c.value == default), None)
    return questionary.select(
        message,
        choices=items,
        default=default_choice,
        style=_STYLE,
        qmark=_POINTER,
        pointer=_POINTER,
        instruction="(↑/↓ then Enter)",
        use_shortcuts=False,
        use_indicator=False,
    ).ask()


def text(message: str, default: str = "") -> Optional[str]:
    return questionary.text(message, default=default, style=_STYLE, qmark=_POINTER).ask()


def password(message: str) -> Optional[str]:
    return questionary.password(message, style=_STYLE, qmark=_POINTER).ask()


def confirm(message: str, default: bool = False) -> bool:
    answer = questionary.confirm(message, default=default, style=_STYLE, qmark=_POINTER).ask()
    return bool(answer)


def pause() -> None:
    """Wait for a keypress so the user can read output before the screen redraws."""
    try:
        questionary.press_any_key_to_continue("  Press any key to return to the menu…", style=_STYLE).ask()
    except Exception:
        pass
