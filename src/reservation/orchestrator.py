"""Stay booking journey: search → quote → hold → authorize → optional confirm."""
from __future__ import annotations

from reservation.models import StayRequest
from reservation.pricing import price_stay
from reservation.search import search_rooms


class Orchestrator:
    def __init__(self, store, clock, service):
        self.store = store
        self.clock = clock
        self.service = service

    def book_stay(self, req: StayRequest, approved_by=None) -> dict:
        trace: list[str] = []
        now = self.clock.now()
        rooms = search_rooms(
            self.store, req.location, req.check_in, req.check_out, req.guests, now
        )
        if not rooms:
            trace.append("search: no_availability")
            return {"status": "no_availability", "trace": trace}

        room = rooms[0]
        trace.append(f"search: {room['room_id']}")
        guest = self.store.get("guests", req.guest_id) or {}
        tier = guest.get("tier") or "Member"
        quote = price_stay(
            self.store, room["room_id"], req.check_in, req.check_out, tier, now
        )
        trace.append(f"quote: {quote.total}")
        booking = self.service.hold(
            "room", room["room_id"], req.guest_id, req.check_in, req.check_out
        )
        trace.append(f"hold: {booking.booking_id}")
        auth = self.service.payment.authorize(
            booking.booking_id,
            booking.total,
            quote.currency,
            f"{booking.booking_id}:authorize",
        )
        self.store.update("bookings", booking.booking_id, auth_ref=auth["auth_ref"])
        trace.append("authorize")
        quote_payload = {"total": quote.total, "currency": quote.currency}
        if approved_by:
            confirmed = self.service.confirm(booking.booking_id, approved_by)
            trace.append("confirm")
            return {
                "status": "confirmed",
                "booking_id": confirmed.booking_id,
                "quote": quote_payload,
                "trace": trace,
            }
        return {
            "status": "awaiting_approval",
            "booking_id": booking.booking_id,
            "quote": quote_payload,
            "trace": trace,
        }
