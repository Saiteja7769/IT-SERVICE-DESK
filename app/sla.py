"""SLA policy engine aligned with ITIL / KPMG IT Service Management standards."""
from datetime import datetime, timedelta, timezone

# SLA resolution targets in hours by priority
SLA_TARGET_HOURS = {
    "P1 - Critical": 4,
    "P2 - High": 8,
    "P3 - Medium": 24,
    "P4 - Low": 72,
}

# SLA response targets in minutes by priority
SLA_RESPONSE_MINUTES = {
    "P1 - Critical": 15,
    "P2 - High": 30,
    "P3 - Medium": 120,
    "P4 - Low": 480,
}


def parse_iso(dt_str: str | None) -> datetime | None:
    if not dt_str or not isinstance(dt_str, str):
        return None
    dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def compute_sla_due_at(created_at_iso: str, priority: str) -> str:
    created_dt = parse_iso(created_at_iso) or datetime.now(timezone.utc)
    hours = SLA_TARGET_HOURS.get(priority, 24)
    return (created_dt + timedelta(hours=hours)).isoformat()


def evaluate_sla(
    created_at_iso: str,
    sla_due_at_iso: str,
    status: str,
    resolved_at_iso: str | None = None,
    now: datetime | None = None,
) -> dict:
    now = now or datetime.now(timezone.utc)
    created_dt = parse_iso(created_at_iso) or now
    due_dt = parse_iso(sla_due_at_iso) or now
    resolved_dt = parse_iso(resolved_at_iso)

    is_closed = status in ("Resolved", "Closed")
    reference_dt = resolved_dt if (is_closed and resolved_dt) else now

    total_window = max((due_dt - created_dt).total_seconds(), 1.0)
    elapsed = (reference_dt - created_dt).total_seconds()
    remaining_hours = round((due_dt - reference_dt).total_seconds() / 3600.0, 2)
    resolution_hours = (
        round((resolved_dt - created_dt).total_seconds() / 3600.0, 2)
        if resolved_dt
        else None
    )

    is_breached = reference_dt > due_dt
    if is_closed:
        sla_status = "Breached" if is_breached else "Met"
    else:
        if is_breached:
            sla_status = "Breached"
        elif elapsed / total_window >= 0.75:
            sla_status = "At Risk"
        else:
            sla_status = "On Track"

    return {
        "sla_status": sla_status,
        "is_sla_breached": is_breached,
        "remaining_hours": remaining_hours,
        "resolution_hours": resolution_hours,
    }
