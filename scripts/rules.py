"""Business rules shared by the sample-data generator, the KPI report and the tests.

These functions mirror the logic in the Power Automate flow and the Canvas app,
so the rules can be checked automatically outside Microsoft 365.
"""
from __future__ import annotations

from datetime import date, timedelta

CLOSED_STATUSES = ("Resolved", "Rejected", "Cancelled")
OPEN_STATUSES = ("Submitted", "Pending Approval", "Assigned", "In Progress")


def next_business_day(day: date) -> date:
    """Move a Saturday or Sunday forward to Monday. Weekdays are unchanged."""
    if day.weekday() == 5:
        return day + timedelta(days=2)
    if day.weekday() == 6:
        return day + timedelta(days=1)
    return day


def due_date(submitted: date, target_days: int) -> date:
    """Add business days (Monday to Friday) using the same closed-form formula as the flow.

    Flow expression (dayOfWeek returns 0 for Sunday, so Monday..Friday are 1..5):
        addDays(Start, add(Target, mul(2, div(add(sub(WD, 1), Target), 5))))
    """
    if target_days < 0:
        raise ValueError("target_days must be zero or more")
    start = next_business_day(submitted)
    wd = start.weekday() + 1  # Monday = 1 ... Friday = 5
    return start + timedelta(days=target_days + 2 * ((wd - 1 + target_days) // 5))


def business_days_between(start: date, end: date) -> int:
    """Count weekdays after start up to and including end (0 when end <= start)."""
    if end <= start:
        return 0
    days = 0
    current = start
    while current < end:
        current += timedelta(days=1)
        if current.weekday() < 5:
            days += 1
    return days


def needs_approval(requires_approval: bool, estimated_cost: float, threshold: float) -> bool:
    """A request needs approval if its category always does, or its cost reaches the threshold."""
    return bool(requires_approval) or float(estimated_cost or 0) >= float(threshold)


def request_id(item_id: int) -> str:
    """Reference number written back by the flow, e.g. SR-00042."""
    return f"SR-{item_id:05d}"


def is_overdue(status: str, due: date, as_of: date) -> bool:
    return status in OPEN_STATUSES and due < as_of
