"""Shared CLI widgets — arrow-key menus and prompts with one consistent style.

Thin wrappers over questionary so every screen looks the same and Ctrl+C is
handled gracefully (the prompts return ``None`` instead of raising).

Choices are ``(value, label)`` or ``(value, label, description)`` tuples: the
``value`` is returned, the ``label`` is shown, and the optional ``description``
is printed dimmed on the right.
"""
from __future__ import annotations

from typing import List, Optional, Sequence, Tuple

import questionary
from questionary import Choice, Style

# A colourful single-accent theme: cyan question, a filled pointer, and a bold
# blue bar across the highlighted row so the current choice reads like a button.
_STYLE = Style(
    [
        ("qmark", "fg:#4ea1ff bold"),
        ("question", "fg:#4ea1ff bold"),
        ("pointer", "fg:#4ea1ff bold"),
        ("highlighted", "fg:#ffffff bg:#2563eb bold"),
        ("selected", "fg:#4ea1ff bold"),
        ("answer", "fg:#4ea1ff bold"),
        ("description", "fg:#8a8a8a"),
        ("instruction", "fg:#6c6c6c"),
        ("disabled", "fg:#6c6c6c italic"),
    ]
)

_POINTER = "●"

Item = Tuple[str, ...]  # (value, label) or (value, label, description)


def _build_choices(choices: Sequence[Item]) -> List[Choice]:
    """Turn (value, label, description?) tuples into aligned, coloured choices."""
    labels = [c[1] for c in choices]
    width = (max((len(label) for label in labels), default=0)) + 4
    items: List[Choice] = []
    for entry in choices:
        value, label = entry[0], entry[1]
        description = entry[2] if len(entry) > 2 else ""
        if description:
            title = [("", f"{label:<{width}}"), ("class:description", description)]
        else:
            title = label  # type: ignore[assignment]
        items.append(Choice(title=title, value=value))
    return items


def select(
    message: str,
    choices: Sequence[Item],
    default: Optional[str] = None,
) -> Optional[str]:
    """Arrow-key single-select; returns the chosen value (or None if cancelled)."""
    items = _build_choices(choices)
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
