"""Collect debate events into a session payload for saving to the API."""

from typing import Any, Callable


def make_collector(next_cb: Callable[[dict], None] | None):
    """Return (event_cb, get_payload). get_payload() returns dict for POST /api/sessions."""
    problem = ""
    aspects: list[str] = []
    points: dict[int, dict[str, Any]] = {}
    plan = ""
    remarks = ""

    def on_event(event: dict[str, Any]) -> None:
        nonlocal problem, aspects, plan, remarks
        if next_cb:
            next_cb(event)
        t = event.get("type")
        if t == "start":
            problem = event.get("problem") or ""
            aspects = list(event.get("aspects") or [])
        elif t == "turn":
            pid = event.get("point_id")
            if pid is None:
                return
            pt = points.setdefault(pid, {"pointId": pid, "aspect": event.get("aspect"), "turns": [], "agreed": None, "forced": False})
            pt["aspect"] = pt["aspect"] or event.get("aspect")
            pt["turns"].append({
                "agent": event.get("agent"),
                "content": event.get("content") or "",
                "industryPractice": event.get("industry_practice") or "",
                "stance": event.get("stance") or "",
                "role": event.get("role") or "respond",
            })
        elif t == "agreement":
            pid = event.get("point_id")
            if pid is not None:
                pt = points.setdefault(pid, {"pointId": pid, "aspect": event.get("aspect"), "turns": [], "agreed": None, "forced": False})
                pt["aspect"] = pt["aspect"] or event.get("aspect")
                pt["agreed"] = event.get("text")
                pt["forced"] = event.get("forced") or False
        elif t == "final_plan":
            plan = event.get("plan") or ""
            remarks = event.get("remarks") or ""

    def get_payload() -> dict[str, Any]:
        points_list = [points[k] for k in sorted(points.keys())]
        return {"problem": problem, "aspects": aspects, "plan": plan, "remarks": remarks, "points": points_list}

    return on_event, get_payload
