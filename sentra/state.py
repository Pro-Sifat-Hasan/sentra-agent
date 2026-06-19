from __future__ import annotations

from dataclasses import dataclass

from sentra.social import SocialUsageTracker


@dataclass
class RuntimeState:
    mode: str
    strict_focus_enabled: bool
    social_tracker: SocialUsageTracker
