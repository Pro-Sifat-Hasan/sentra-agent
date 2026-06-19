from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import List, Optional


@dataclass
class SocialEvent:
    ts: datetime
    source: str


class SocialUsageTracker:
    def __init__(
        self,
        window_minutes: int,
        nudge_threshold: int,
        cooldown_minutes: int,
        reels_keywords: List[str],
    ) -> None:
        self.window = timedelta(minutes=window_minutes)
        self.nudge_threshold = nudge_threshold
        self.cooldown = timedelta(minutes=cooldown_minutes)
        self.reels_keywords = [k.lower() for k in reels_keywords]
        self.events: List[SocialEvent] = []
        self.last_nudge: Optional[datetime] = None

    def record(self, source: str) -> None:
        now = datetime.now(timezone.utc)
        self.events.append(SocialEvent(ts=now, source=source))
        self._prune(now)

    def _prune(self, now: datetime) -> None:
        cutoff = now - self.window
        self.events = [e for e in self.events if e.ts >= cutoff]

    def should_nudge(self) -> bool:
        now = datetime.now(timezone.utc)
        self._prune(now)
        if self.last_nudge and now - self.last_nudge < self.cooldown:
            return False
        return len(self.events) >= self.nudge_threshold

    def mark_nudged(self) -> None:
        self.last_nudge = datetime.now(timezone.utc)

    def match_reels(self, text: str) -> Optional[str]:
        text = text.lower()
        for keyword in self.reels_keywords:
            if keyword in text:
                return keyword
        return None
