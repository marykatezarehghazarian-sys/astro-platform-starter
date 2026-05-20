"""
Manages the content calendar — tracks what's been scheduled, published,
and what needs to be produced next.
"""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import VIDEOS_PER_WEEK, UPLOAD_SCHEDULE, DATA_DIR
import database as db

CALENDAR_FILE = DATA_DIR / "content_calendar.json"


def _next_slot(from_dt: datetime | None = None) -> datetime:
    """Find the next available upload slot based on schedule."""
    now = from_dt or datetime.utcnow()
    slots_per_day = len(UPLOAD_SCHEDULE)
    days_checked = 0

    while days_checked < 30:
        day = now.date() + timedelta(days=days_checked)
        for time_str in sorted(UPLOAD_SCHEDULE):
            hour, minute = map(int, time_str.split(":"))
            candidate = datetime(day.year, day.month, day.day, hour, minute)
            if candidate > now:
                return candidate
        days_checked += 1

    return now + timedelta(days=1)


def build_weekly_schedule(topics: list[dict], start_from: datetime | None = None) -> list[dict]:
    """Assign posting times to a list of topics."""
    dt = start_from or datetime.utcnow()
    schedule = []
    for topic in topics[:VIDEOS_PER_WEEK]:
        slot = _next_slot(dt)
        schedule.append({**topic, "scheduled_at": slot.isoformat() + "Z"})
        dt = slot + timedelta(minutes=1)  # advance past this slot
    return schedule


def load_calendar() -> dict:
    if CALENDAR_FILE.exists():
        return json.loads(CALENDAR_FILE.read_text())
    return {"weeks": []}


def save_calendar(cal: dict):
    CALENDAR_FILE.parent.mkdir(parents=True, exist_ok=True)
    CALENDAR_FILE.write_text(json.dumps(cal, indent=2))


def add_week(topics: list[dict]) -> list[dict]:
    cal = load_calendar()
    scheduled = build_weekly_schedule(topics)
    cal["weeks"].append({
        "created_at": datetime.utcnow().isoformat() + "Z",
        "videos": scheduled,
    })
    save_calendar(cal)
    return scheduled


def get_upcoming(days: int = 7) -> list[dict]:
    """Return videos scheduled in the next N days from the DB."""
    cutoff = (datetime.utcnow() + timedelta(days=days)).isoformat()
    videos = db.list_videos(status="scheduled", limit=100)
    return [v for v in videos if v.get("scheduled_at", "") <= cutoff]


def get_queue_depth() -> dict:
    """How many videos are in each pipeline stage."""
    statuses = ["pending", "scripted", "produced", "scheduled", "published", "failed"]
    return {s: len(db.list_videos(status=s, limit=1000)) for s in statuses}


def print_calendar():
    from rich.table import Table
    from rich.console import Console

    console = Console()
    table = Table(title="Content Calendar", show_lines=True)
    table.add_column("ID", style="dim")
    table.add_column("Title", style="cyan")
    table.add_column("Status", style="green")
    table.add_column("Scheduled", style="yellow")
    table.add_column("YouTube", style="blue")

    videos = db.list_videos(limit=20)
    for v in videos:
        table.add_row(
            str(v["id"]),
            (v.get("title") or v.get("topic", ""))[:55],
            v.get("status", ""),
            (v.get("scheduled_at") or "")[:16],
            v.get("youtube_id") or "—",
        )
    console.print(table)


if __name__ == "__main__":
    queue = get_queue_depth()
    print("Pipeline queue:", json.dumps(queue, indent=2))
    upcoming = get_upcoming(7)
    print(f"Upcoming in next 7 days: {len(upcoming)} videos")
