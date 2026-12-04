"""AC-3..AC-6: hold, double-booking, expiry, confirm, cancel, refund, audit.

Identifiers only (booking_id, guest_id, room_id). No guest PII.
"""
from datetime import date, timedelta

import pytest
from reservation.payment import MockPaymentGateway

D = date


@pytest.fixture
def svc(store, clock):
    from reservation.booking import BookingService

    return BookingService(store, clock, MockPaymentGateway())


# AC-3 ---------------------------------------------------------------------------
def test_ac3_hold_is_pending_for_15_minutes(svc, clock):
    b = svc.hold("room", "R-LON-101", "G-003", D(2026, 12, 21), D(2026, 12, 23))
    assert b.status == "PENDING"
    assert b.expires_at == clock.now() + timedelta(minutes=15)


# AC-4 ---------------------------------------------------------------------------
def test_ac4_no_double_booking(svc):
    from reservation.errors import NotAvailable

    svc.hold("room", "R-LON-102", "G-003", D(2026, 12, 21), D(2026, 12, 24))
    with pytest.raises(NotAvailable):
        svc.hold("room", "R-LON-102", "G-005", D(2026, 12, 23), D(2026, 12, 26))
    assert svc.hold("room", "R-LON-102", "G-005", D(2026, 12, 24), D(2026, 12, 26)).status == "PENDING"


def test_ac4_confirmed_booking_blocks(svc):
    from reservation.errors import NotAvailable

    with pytest.raises(NotAvailable):
        svc.hold("room", "R-MIA-101", "G-001", D(2026, 12, 22), D(2026, 12, 23))


# AC-5 ---------------------------------------------------------------------------
def test_ac5_expiry_at_14_59_15_00_and_15_01(store, svc, clock):
    from reservation.search import search_rooms

    b = svc.hold("room", "R-NYC-103", "G-002", D(2027, 1, 5), D(2027, 1, 7))

    clock.advance(minutes=14, seconds=59)
    assert b.booking_id not in svc.expire_holds()
    assert store.get("bookings", b.booking_id)["status"] == "PENDING"
    nyc_1459 = {
        r["room_id"]
        for r in search_rooms(store, "New York, NY", D(2027, 1, 5), D(2027, 1, 7), 1, clock.now())
    }
    assert "R-NYC-103" not in nyc_1459

    clock.advance(seconds=1)
    expired = svc.expire_holds()
    assert b.booking_id in expired
    assert store.get("bookings", b.booking_id)["status"] == "CANCELLED"
    nyc_1500 = {
        r["room_id"]
        for r in search_rooms(store, "New York, NY", D(2027, 1, 5), D(2027, 1, 7), 1, clock.now())
    }
    assert "R-NYC-103" in nyc_1500

    clock.advance(seconds=1)
    assert b.booking_id not in svc.expire_holds()
    nyc_1501 = {
        r["room_id"]
        for r in search_rooms(store, "New York, NY", D(2027, 1, 5), D(2027, 1, 7), 1, clock.now())
    }
    assert "R-NYC-103" in nyc_1501
    assert svc.hold("room", "R-NYC-103", "G-001", D(2027, 1, 5), D(2027, 1, 7)).status == "PENDING"


def test_ac5_cannot_confirm_expired_hold(svc, clock):
    from reservation.errors import InvalidTransition

    b = svc.hold("room", "R-NYC-104", "G-002", D(2027, 1, 5), D(2027, 1, 7))
    clock.advance(minutes=16)
    with pytest.raises(InvalidTransition):
        svc.confirm(b.booking_id, approved_by="duty.manager")


# AC-6 ---------------------------------------------------------------------------
def test_ac6_cancel_confirmed_refunds_once(store, svc):
    b = svc.hold("room", "R-LON-105", "G-006", D(2026, 12, 21), D(2026, 12, 24))
    svc.confirm(b.booking_id, approved_by="duty.manager")
    c1 = svc.cancel(b.booking_id, approved_by="duty.manager")
    c2 = svc.cancel(b.booking_id, approved_by="duty.manager")
    assert c1.status == c2.status == "CANCELLED"
    assert c1.refund_id and c1.refund_id == c2.refund_id
    assert [op for op, bid in svc.payment.calls if bid == b.booking_id].count("refund") == 1
    assert svc.hold("room", "R-LON-105", "G-001", D(2026, 12, 21), D(2026, 12, 24)).status == "PENDING"


# Governance ---------------------------------------------------------------------
def test_gov_human_approval_required(svc):
    from reservation.errors import ApprovalRequired

    b = svc.hold("room", "R-LON-106", "G-004", D(2026, 12, 21), D(2026, 12, 22))
    with pytest.raises(ApprovalRequired):
        svc.confirm(b.booking_id, approved_by=None)
    svc.confirm(b.booking_id, approved_by="duty.manager")
    with pytest.raises(ApprovalRequired):
        svc.cancel(b.booking_id, approved_by="")


def test_gov_every_transition_audited(svc):
    b = svc.hold("room", "R-LON-103", "G-004", D(2026, 12, 21), D(2026, 12, 22))
    svc.confirm(b.booking_id, approved_by="duty.manager")
    svc.cancel(b.booking_id, approved_by="duty.manager")
    trail = [(e["from"], e["to"]) for e in svc.audit.entries if e["booking_id"] == b.booking_id]
    assert trail == [(None, "PENDING"), ("PENDING", "CONFIRMED"), ("CONFIRMED", "CANCELLED")]
    assert all(e["actor"] for e in svc.audit.entries)


def test_hold_rejects_invalid_range(svc):
    with pytest.raises(ValueError):
        svc.hold("room", "R-LON-101", "G-003", D(2026, 12, 24), D(2026, 12, 24))


def test_cancel_pending_does_not_refund(svc):
    b = svc.hold("room", "R-LON-101", "G-003", D(2026, 12, 21), D(2026, 12, 22))
    c = svc.cancel(b.booking_id, approved_by=None)
    assert c.status == "CANCELLED"
    assert c.refund_id is None
    assert [op for op, bid in svc.payment.calls if bid == b.booking_id].count("refund") == 0


def test_confirm_unknown_booking_not_found(svc):
    from reservation.errors import NotFound

    with pytest.raises(NotFound):
        svc.confirm("B-9999", approved_by="duty.manager")


def test_expire_holds_cancels_seed_expired_pending(store, svc):
    cancelled = svc.expire_holds()
    assert "B-0002" in cancelled
    assert store.get("bookings", "B-0002")["status"] == "CANCELLED"
    assert "B-0002" not in svc.expire_holds()


def test_confirm_twice_is_invalid_transition(svc):
    from reservation.errors import InvalidTransition

    b = svc.hold("room", "R-LON-104", "G-004", D(2026, 12, 21), D(2026, 12, 22))
    svc.confirm(b.booking_id, approved_by="duty.manager")
    with pytest.raises(InvalidTransition):
        svc.confirm(b.booking_id, approved_by="duty.manager")


def test_expire_holds_audit_actor_is_system(svc, clock):
    b = svc.hold("room", "R-NYC-105", "G-002", D(2027, 1, 5), D(2027, 1, 7))
    clock.advance(minutes=15, seconds=1)
    assert b.booking_id in svc.expire_holds()
    entry = [e for e in svc.audit.entries if e["booking_id"] == b.booking_id][-1]
    assert entry["from"] == "PENDING" and entry["to"] == "CANCELLED"
    assert entry["actor"] == "system"
