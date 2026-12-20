"""Operational case-age policy, independent of reconciliation and currency math."""

from datetime import datetime, timedelta, timezone

ACTIVE_STATUSES = ("open", "under_investigation")
SLA_HOURS = {"high": 24, "medium": 72, "low": 168}
DEFAULT_SLA_HOURS = 168
DUE_SOON_HOURS = 24


def as_utc(value: datetime) -> datetime:
    """SQLite's timezone-less stored UTC dates and Postgres timestamps agree."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def deadline(opened_at: datetime, severity: str) -> datetime:
    return as_utc(opened_at) + timedelta(hours=SLA_HOURS.get(severity, DEFAULT_SLA_HOURS))


def sla_details(opened_at: datetime, severity: str, now: datetime) -> dict:
    due_at = deadline(opened_at, severity)
    remaining = (due_at - as_utc(now)).total_seconds()
    status = "breached" if remaining <= 0 else "due_soon" if remaining <= DUE_SOON_HOURS * 3600 else "on_track"
    return {"due_at": due_at, "sla_status": status, "remaining_seconds": int(remaining)}


def may_assign(actor_id: str, current_id: str | None, target_id: str | None, *, manager: bool) -> bool:
    """Managers may reassign; other investigators claim free cases or release their own."""
    return manager or (current_id in (None, actor_id) and target_id in (None, actor_id))
