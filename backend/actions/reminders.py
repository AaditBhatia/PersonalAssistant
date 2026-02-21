"""
Reminders — store and query scheduled WhatsApp self-messages.
Stored as JSON at ~/VoiceAssistantNotes/reminders.json
"""

import json
import uuid
from datetime import datetime
from pathlib import Path

REMINDERS_FILE = Path.home() / "VoiceAssistantNotes" / "reminders.json"


def _load() -> list[dict]:
    if not REMINDERS_FILE.exists():
        return []
    try:
        return json.loads(REMINDERS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save(reminders: list[dict]):
    REMINDERS_FILE.parent.mkdir(parents=True, exist_ok=True)
    REMINDERS_FILE.write_text(json.dumps(reminders, indent=2), encoding="utf-8")


def add_reminder(message: str, scheduled_at: str) -> dict:
    """
    Create a new reminder.
    scheduled_at must be an ISO 8601 datetime string.
    """
    reminders = _load()
    r = {
        "id": str(uuid.uuid4()),
        "message": message,
        "scheduled_at": scheduled_at,
        "created_at": datetime.now().isoformat(),
        "sent": False,
        "sent_at": None,
    }
    reminders.append(r)
    _save(reminders)
    return r


def get_reminders() -> list[dict]:
    """Return all reminders sorted by scheduled time."""
    return sorted(_load(), key=lambda r: r["scheduled_at"])


def update_reminder_time(reminder_id: str, scheduled_at: str) -> dict | None:
    """Reschedule a reminder. Clears sent state so it fires again."""
    reminders = _load()
    for r in reminders:
        if r["id"] == reminder_id:
            r["scheduled_at"] = scheduled_at
            r["sent"] = False
            r["sent_at"] = None
            _save(reminders)
            return r
    return None


def delete_reminder(reminder_id: str) -> bool:
    reminders = _load()
    new = [r for r in reminders if r["id"] != reminder_id]
    if len(new) == len(reminders):
        return False
    _save(new)
    return True


def mark_sent(reminder_id: str):
    reminders = _load()
    for r in reminders:
        if r["id"] == reminder_id:
            r["sent"] = True
            r["sent_at"] = datetime.now().isoformat()
    _save(reminders)


def get_due_reminders() -> list[dict]:
    """Return pending reminders whose scheduled_at is now or in the past."""
    now = datetime.now().isoformat()
    return [r for r in _load() if not r["sent"] and r["scheduled_at"] <= now]
