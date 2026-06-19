from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, Optional
from uuid import uuid4


@dataclass
class PendingAction:
    action_id: str
    tool_name: str
    args: Dict[str, object]
    created_at: datetime


class PermissionManager:
    def __init__(self, confirm_tools: list[str]) -> None:
        self.confirm_tools = set(confirm_tools)
        self.pending: Dict[str, PendingAction] = {}

    def requires_confirmation(self, tool_name: str) -> bool:
        return tool_name in self.confirm_tools

    def create_pending(self, tool_name: str, args: Dict[str, object]) -> PendingAction:
        action_id = str(uuid4())
        pending = PendingAction(
            action_id=action_id,
            tool_name=tool_name,
            args=args,
            created_at=datetime.now(timezone.utc),
        )
        self.pending[action_id] = pending
        return pending

    def consume(self, action_id: str) -> Optional[PendingAction]:
        return self.pending.pop(action_id, None)
