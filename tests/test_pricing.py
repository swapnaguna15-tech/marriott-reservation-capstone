"""AC-2: dynamic stay pricing. Identifiers only (room_id, guest_id)."""
from datetime import date, timedelta

import pytest

D = date


def test_ac2_pricing_order_and_total(store, clock):
    from reservation.pricing import price_stay

    q = price_stay(
        store, "R-MIA-104", D(2026, 12, 21), D(2026, 12, 24), "Platinum", clock.now()
    )
    assert [s.step for s in q.breakdown] == [
        "season",
        "occupancy_surge",
        "los_discount",
        "tier_discount",
    ]
    # 209 × 1.30 × 3 × 0.95 × 0.92; seed B-0001 on R-MIA-101, Miami 6 rooms → no surge
    assert q.total == pytest.approx(712.40, abs=0.005)


def test_ac2_occupancy_surge_applies(store, clock):
    from reservation.pricing import price_stay

    expires_at = clock.now() + timedelta(minutes=15)
    for room_id in ("R-MIA-102", "R-MIA-103"):
        store.insert(
            "bookings",
            {
                "booking_id": store.next_id("bookings", "B-"),
                "item_type": "room",
                "item_id": room_id,
                "guest_id": "G-001",
                "check_in": "2026-12-21",
                "check_out": "2026-12-24",
                "status": "PENDING",
                "expires_at": expires_at,
            },
        )
    q = price_stay(
        store, "R-MIA-104", D(2026, 12, 21), D(2026, 12, 24), "Platinum", clock.now()
    )
    # nights 21 and 22 at 3/6 occupancy → ×1.10
    assert q.total == pytest.approx(759.89, abs=0.005)


def test_ac2_off_season_member_no_discounts(store, clock):
    from reservation.pricing import price_stay

    q = price_stay(
        store, "R-NYC-101", D(2027, 2, 10), D(2027, 2, 12), "Member", clock.now()
    )
    # 2 nights × 279, no season/surge/LOS/tier
    assert q.total == pytest.approx(558.00, abs=0.005)


def test_unknown_tier_treated_as_zero_discount(store, clock):
    from reservation.pricing import price_stay

    unknown = price_stay(
        store, "R-NYC-101", D(2027, 2, 10), D(2027, 2, 12), "Unknown", clock.now()
    )
    member = price_stay(
        store, "R-NYC-101", D(2027, 2, 10), D(2027, 2, 12), "Member", clock.now()
    )
    assert unknown.total == pytest.approx(member.total, abs=0.005)


def test_seven_night_los_discount(store, clock):
    from reservation.pricing import price_stay

    q = price_stay(
        store, "R-NYC-101", D(2027, 2, 10), D(2027, 2, 17), "Member", clock.now()
    )
    # 279 × 7 × 0.88 (7-night band), off-season, no surge
    assert q.total == pytest.approx(1718.64, abs=0.005)


def test_holiday_peak_wraps_year_end(store, clock):
    from reservation.pricing import price_stay

    q = price_stay(
        store, "R-NYC-101", D(2027, 1, 2), D(2027, 1, 3), "Platinum", clock.now()
    )
    # 1 night in holiday_peak: 279 × 1.30 × 0.92
    assert q.total == pytest.approx(333.68, abs=0.005)
