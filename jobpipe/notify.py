"""macOS notifications: a morning summary and a reminder before each interview.

Copyright (c) 2026 Kerk Gerald Quinamot. MIT License.
"""
import subprocess
from datetime import datetime, timedelta

from .store import connect, get_meta, list_apps, set_meta

NOT_FOLLOWUP = {"offer", "rejected", "dismissed", "lead", "skipped"}
CLOSED = {"rejected", "noreply", "dismissed", "skipped"}


def _iv_time(a):
    try:
        return datetime.strptime(a.get("interview") or "", "%Y-%m-%dT%H:%M")
    except ValueError:
        return None


def plan_notifications(apps: list, now: datetime, sent: set) -> list:
    out = []
    today = now.date().isoformat()
    tomorrow = (now.date() + timedelta(days=1)).isoformat()
    key = f"summary-{today}"
    if now.hour >= 7 and key not in sent:
        leads = sum(1 for a in apps if a.get("status") == "lead" and a.get("found") == today)
        due = sum(1 for a in apps if a.get("next") and a["next"] < today and a.get("status") not in NOT_FOLLOWUP | CLOSED)
        ivs = [a for a in apps if a.get("status") not in CLOSED and _iv_time(a)
               and _iv_time(a).date().isoformat() in (today, tomorrow)]
        parts = [f"{leads} new lead{'s' if leads != 1 else ''}",
                 f"{due} follow-up{'s' if due != 1 else ''} due"]
        for a in ivs:
            t = _iv_time(a)
            day = "today" if t.date().isoformat() == today else "tomorrow"
            parts.append(f"interview {day} {t:%H:%M}: {a.get('company', '')}")
        out.append((key, "Job search: good morning", " · ".join(parts)))
    for a in apps:
        t = _iv_time(a)
        if not t or a.get("status") in CLOSED:
            continue
        k = f"iv-{a['id']}-{a['interview']}"
        if timedelta(0) < t - now <= timedelta(minutes=75) and k not in sent:
            out.append((k, f"Interview at {t:%H:%M}", f"{a.get('company', '')} · {a.get('role', '')}"))
    return out


def send(title: str, body: str, run=subprocess.run) -> None:
    run(["osascript", "-e", "on run argv", "-e",
         "display notification (item 2 of argv) with title (item 1 of argv)",
         "-e", "end run", title, body], check=False)


def notify_main(settings: dict, now=None, send_fn=send) -> int:
    now = now or datetime.now()
    conn = connect(settings["db_path"])
    try:
        apps = list_apps(conn)
        keys = {f"summary-{now.date().isoformat()}"} | {f"iv-{a['id']}-{a.get('interview')}" for a in apps}
        sent = {k for k in keys if get_meta(conn, "sent:" + k)}
        for key, title, body in plan_notifications(apps, now, sent):
            send_fn(title, body)
            set_meta(conn, "sent:" + key, now.isoformat(timespec="seconds"))
    finally:
        conn.close()
    return 0

