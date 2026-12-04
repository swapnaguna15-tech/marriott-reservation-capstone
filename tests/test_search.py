"""AC-1: search_rooms and search_flights. Identifiers only (room_id, flight_id, guest_id)."""
from datetime import date

import pytest

D = date


def test_ac1_only_rooms_free_for_full_range(store, clock):
    from reservation.search import search_rooms

    ids = {
        r["room_id"]
        for r in search_rooms(store, "Miami, FL", D(2026, 12, 21), D(2026, 12, 24), 2, clock.now())
    }
    assert "R-MIA-101" not in ids  # CONFIRMED B-0001 overlaps the 21st and 22nd
    assert "R-MIA-102" in ids  # B-0002 hold already expired
    assert "R-MIA-103" in ids  # B-0004 cancelled
    assert ids == {"R-MIA-102", "R-MIA-103", "R-MIA-104", "R-MIA-105", "R-MIA-106"}


def test_ac1_checkout_day_is_free_and_occupancy_respected(store, clock):
    from reservation.search import search_rooms

    ids = {
        r["room_id"]
        for r in search_rooms(store, "Miami, FL", D(2026, 12, 23), D(2026, 12, 25), 4, clock.now())
    }
    assert "R-MIA-101" not in ids  # max_occupancy 2 < 4 guests
    assert {"R-MIA-103", "R-MIA-104"} <= ids  # Queen Queen fits 4


def test_ac1_invalid_range_rejected(store, clock):
    from reservation.search import search_rooms

    with pytest.raises(ValueError):
        search_rooms(store, "Miami, FL", D(2026, 12, 24), D(2026, 12, 24), 1, clock.now())


def test_ac1_flights_respect_seats(store, clock):
    from reservation.search import search_flights

    assert [
        f["flight_id"]
        for f in search_flights(store, "MIA", "JFK", D(2026, 12, 20), 1, clock.now())
    ] == ["FL-1001"]
    assert search_flights(store, "LHR", "MIA", D(2026, 12, 27), 1, clock.now()) == []


def test_search_rooms_rejects_inverted_range(store, clock):
    from reservation.search import search_rooms

    with pytest.raises(ValueError):
        search_rooms(store, "Miami, FL", D(2026, 12, 25), D(2026, 12, 21), 1, clock.now())


def test_search_rooms_unknown_location_empty(store, clock):
    from reservation.search import search_rooms

    assert search_rooms(store, "Nowhere, XX", D(2026, 12, 21), D(2026, 12, 24), 1, clock.now()) == []


def test_search_flights_insufficient_seats(store, clock):
    from reservation.search import search_flights

    assert search_flights(store, "MIA", "JFK", D(2026, 12, 20), 100, clock.now()) == []
