"""Night ranges and active inventory. Occupied nights are [check_in, check_out)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone


def as_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def as_dt(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def nights(check_in: date, check_out: date) -> list[date]:
    check_in, check_out = as_date(check_in), as_date(check_out)
    out: list[date] = []
    d = check_in
    while d < check_out:
        out.append(d)
        d += timedelta(days=1)
    return out


def ranges_overlap(a_in, a_out, b_in, b_out) -> bool:
    a_in, a_out, b_in, b_out = as_date(a_in), as_date(a_out), as_date(b_in), as_date(b_out)
    return a_in < b_out and b_in < a_out


def is_active(booking: dict, now: datetime) -> bool:
    status = booking.get("status")
    if status == "CANCELLED":
        return False
    if status == "CONFIRMED":
        return True
    if status == "PENDING":
        exp = as_dt(booking.get("expires_at"))
        return exp is None or exp > now
    return False


def item_blocked(store, item_id: str, check_in, check_out, now: datetime) -> bool:
    for b in store.all("bookings"):
        if b.get("item_id") != item_id:
            continue
        if not is_active(b, now):
            continue
        if ranges_overlap(check_in, check_out, b["check_in"], b["check_out"]):
            return True
    return False
