"""Orchestrated book_stay. Identifiers only (booking_id, guest_id, room_id)."""
from datetime import date

from reservation.models import StayRequest
from reservation.orchestrator import Orchestrator
from reservation.payment import MockPaymentGateway

D = date


def _svc(store, clock):
    from reservation.booking import BookingService

    return BookingService(store, clock, MockPaymentGateway())


def test_book_stay_awaiting_approval_authorizes_only(store, clock):
    svc = _svc(store, clock)
    req = StayRequest(
        location="London, UK",
        check_in=D(2027, 1, 10),
        check_out=D(2027, 1, 13),
        guests=2,
        guest_id="G-005",
    )
    r = Orchestrator(store, clock, svc).book_stay(req)
    assert r["status"] == "awaiting_approval"
    assert r["booking_id"]
    assert r["quote"]["total"] > 0
    ops = [op for op, bid in svc.payment.calls if bid == r["booking_id"]]
    assert ops == ["authorize"]


def test_book_stay_confirmed_when_approved(store, clock):
    svc = _svc(store, clock)
    req = StayRequest(
        location="London, UK",
        check_in=D(2027, 1, 10),
        check_out=D(2027, 1, 13),
        guests=2,
        guest_id="G-005",
    )
    r = Orchestrator(store, clock, svc).book_stay(req, approved_by="duty.manager")
    assert r["status"] == "confirmed"
    rec = store.get("bookings", r["booking_id"])
    assert rec["status"] == "CONFIRMED"
    ops = [op for op, bid in svc.payment.calls if bid == r["booking_id"]]
    assert "authorize" in ops and "capture" in ops


def test_book_stay_no_availability(store, clock):
    svc = _svc(store, clock)
    req = StayRequest(
        location="London, UK",
        check_in=D(2027, 1, 10),
        check_out=D(2027, 1, 13),
        guests=99,
        guest_id="G-005",
    )
    r = Orchestrator(store, clock, svc).book_stay(req)
    assert r["status"] == "no_availability"
    assert "booking_id" not in r


def test_book_stay_second_request_holds_another_room(store, clock):
    svc = _svc(store, clock)
    req = StayRequest(
        location="London, UK",
        check_in=D(2027, 1, 10),
        check_out=D(2027, 1, 13),
        guests=2,
        guest_id="G-005",
    )
    r1 = Orchestrator(store, clock, svc).book_stay(req)
    r2 = Orchestrator(store, clock, svc).book_stay(req, approved_by="duty.manager")
    assert r1["status"] == "awaiting_approval"
    assert r2["status"] == "confirmed"
    assert r1["booking_id"] != r2["booking_id"]
