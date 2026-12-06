"""Read the checked-in public merge records shared by the homepage and RSS."""
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
LONDON = ZoneInfo("Europe/London")


def load_activity():
    items = json.loads((ROOT / "data/studio-activity.json").read_text(encoding="utf-8"))["items"]
    if not items:
        raise ValueError("Studio activity requires at least one public merge record")

    links = set()
    now = datetime.now(timezone.utc)
    for row in items:
        if not row["project"].strip() or not row["title"].strip():
            raise ValueError("Studio activity records require a project and title")
        href = row["href"]
        if not re.fullmatch(r"https://github\.com/koltregaskes/[\w.-]+/pull/[1-9][0-9]*", href) or href in links:
            raise ValueError(f"Invalid or duplicate studio activity source: {href}")
        links.add(href)
        timestamp = row["timestamp"]
        if (not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", timestamp)
                or datetime.fromisoformat(timestamp.replace("Z", "+00:00")) > now):
            raise ValueError(f"Use the actual UTC merge time for {href}")
    return sorted(items, key=lambda row: row["timestamp"], reverse=True)


def render_list(items):
    rows = []
    for row in items:
        stamp = row["timestamp"]
        local = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(LONDON)
        label = f"{local.day} {local:%b %Y}"
        rows.append(
            f'<li><a href="{escape(row["href"])}">'
            f'<span class="ew-activity-project">{escape(row["project"])}</span>'
            f'<span class="ew-activity-title">{escape(row["title"])}</span>'
            f'<time datetime="{stamp}">{label}</time></a></li>'
        )
    return '<ul class="ew-activity-list">\n' + "\n".join(rows) + "\n</ul>"


def render_activity(items):
    lead = render_list(items[:3])
    if len(items) <= 3:
        return lead
    return lead + '\n<details><summary>More studio activity</summary>\n' + render_list(items[3:]) + "\n</details>"


def rss_rows():
    archive = json.loads((ROOT / "data/feed.json").read_text(encoding="utf-8"))["ticker"]
    return [
        {"text": f'{row["project"]} · {row["title"]}', "href": row["href"], "timestamp": row["timestamp"]}
        for row in load_activity()
    ] + archive
