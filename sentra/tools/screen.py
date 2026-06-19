from __future__ import annotations

from typing import Any, Dict, List

from sentra.tools.base import ToolResult


def list_monitors(_: Dict[str, Any]) -> ToolResult:
    try:
        import mss

        monitors: List[Dict[str, Any]] = []
        sct: Any = mss.mss()
        for idx, mon in enumerate(sct.monitors):
            monitors.append({
                "id": idx,
                "left": mon.get("left"),
                "top": mon.get("top"),
                "width": mon.get("width"),
                "height": mon.get("height"),
                "is_virtual": idx == 0,
                "is_primary": idx == 1,
            })
        return ToolResult(True, "Monitors listed.", data={"monitors": monitors})
    except Exception as exc:
        return ToolResult(False, f"Failed to list monitors: {exc}")


def capture_screen(args: Dict[str, Any]) -> ToolResult:
    try:
        import mss
        from PIL import Image

        monitor_id = int(args.get("monitor", 1))
        region = args.get("region")
        max_width = args.get("max_width")
        max_height = args.get("max_height")

        sct: Any = mss.mss()
        if region:
            target: Any = {
                "left": int(region.get("left", 0)),
                "top": int(region.get("top", 0)),
                "width": int(region.get("width", 0)),
                "height": int(region.get("height", 0)),
            }
        else:
            target = sct.monitors[monitor_id]

        shot: Any = sct.grab(target)
        image = Image.frombytes("RGB", shot.size, shot.rgb)

        width, height = image.size
        if max_width or max_height:
            target_w = int(max_width or width)
            target_h = int(max_height or height)
            scale = min(target_w / width, target_h / height, 1.0)
            if scale < 1.0:
                new_size = (max(1, int(width * scale)), max(1, int(height * scale)))
                image = image.resize(new_size)
                width, height = image.size

        return ToolResult(
            True,
            "Captured screen.",
            data={"format": "RGB", "size": (width, height), "monitor": monitor_id, "image": image.tobytes()},
        )
    except Exception as exc:
        return ToolResult(False, f"Failed to capture screen: {exc}")


def detect_screen_category(_: Dict[str, Any]) -> ToolResult:
    return ToolResult(False, "Screen classifier not enabled.", data={"category": "unknown"})
