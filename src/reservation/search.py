"""Search rooms and flights. Public signatures follow docs/INTERFACE.md."""
from __future__ import annotations

from datetime import date, datetime

from reservation.availability import as_date, item_blocked


def search_rooms(store, location, check_in, check_out, guests, now: datetime) -> list[dict]:
    check_in, check_out = as_date(check_in), as_date(check_out)
    if check_in >= check_out:
        raise ValueError("check_in must be before check_out")
    found: list[dict] = []
    for room in store.all("rooms"):
        if room.get("location") != location:
            continue
        if room.get("max_occupancy", 0) < guests:
            continue
        if item_blocked(store, room["room_id"], check_in, check_out, now):
            continue
        found.append(room)
    return found


def search_flights(store, origin, destination, on: date, seats, now: datetime) -> list[dict]:
    on = as_date(on)
    found: list[dict] = []
    for flight in store.all("flights"):
        if flight.get("origin") != origin or flight.get("destination") != destination:
            continue
        if as_date(flight.get("depart_at")) != on:
            continue
        if flight.get("seats_available", 0) < seats:
            continue
        found.append(flight)
    return found
