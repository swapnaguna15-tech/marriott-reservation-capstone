"""Hold → confirm → cancel lifecycle. Uses the injected clock and MockPaymentGateway."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from reservation.availability import as_date, as_dt, item_blocked
from reservation.errors import ApprovalRequired, InvalidTransition, NotAvailable, NotFound
from reservation.pricing import price_stay


@dataclass
class Booking:
    booking_id: str
    status: str
    expires_at: datetime | None
    total: float
    refund_id: str | None = None
    payment_ref: str | None = None
    guest_id: str | None = None
    item_id: str | None = None
    item_type: str | None = None
    auth_ref: str | None = None


@dataclass
class AuditLog:
    entries: list[dict] = field(default_factory=list)

    def record(self, booking_id, from_status, to_status, at, actor) -> None:
        self.entries.append(
            {
                "booking_id": booking_id,
                "from": from_status,
                "to": to_status,
                "at": at,
                "actor": actor,
            }
        )


class BookingService:
    def __init__(self, store, clock, payment):
        self.store = store
        self.clock = clock
        self.payment = payment
        self.audit = AuditLog()

    def hold(self, item_type, item_id, guest_id, check_in, check_out) -> Booking:
        check_in, check_out = as_date(check_in), as_date(check_out)
        if check_in >= check_out:
            raise ValueError("check_in must be before check_out")
        now = self.clock.now()
        if item_blocked(self.store, item_id, check_in, check_out, now):
            raise NotAvailable(item_id)

        total, currency = self._quote(item_type, item_id, guest_id, check_in, check_out, now)
        booking_id = self.store.next_id("bookings", "B-")
        hold_minutes = self.store.pricing_rules["hold_minutes"]
        expires_at = now + timedelta(minutes=hold_minutes)
        rec = {
            "booking_id": booking_id,
            "item_type": item_type,
            "item_id": item_id,
            "guest_id": guest_id,
            "check_in": check_in.isoformat(),
            "check_out": check_out.isoformat(),
            "status": "PENDING",
            "created_at": now,
            "expires_at": expires_at,
            "total": total,
            "currency": currency,
            "payment_ref": None,
            "auth_ref": None,
            "refund_id": None,
        }
        self.store.insert("bookings", rec)
        self.audit.record(booking_id, None, "PENDING", now, guest_id)
        return self._to_booking(rec)

    def confirm(self, booking_id, approved_by) -> Booking:
        if not approved_by:
            raise ApprovalRequired("approved_by is required to confirm")
        rec = self._require(booking_id)
        now = self.clock.now()
        exp = as_dt(rec.get("expires_at"))
        if rec.get("status") != "PENDING" or (exp is not None and exp <= now):
            raise InvalidTransition(booking_id)

        auth_ref = rec.get("auth_ref")
        if not auth_ref:
            auth = self.payment.authorize(
                booking_id,
                rec["total"],
                rec.get("currency") or "USD",
                f"{booking_id}:authorize",
            )
            auth_ref = auth["auth_ref"]
        captured = self.payment.capture(auth_ref, f"{booking_id}:capture")
        rec = self.store.update(
            "bookings",
            booking_id,
            status="CONFIRMED",
            expires_at=None,
            auth_ref=auth_ref,
            payment_ref=captured["payment_ref"],
        )
        self.audit.record(booking_id, "PENDING", "CONFIRMED", now, approved_by)
        return self._to_booking(rec)

    def expire_holds(self) -> list[str]:
        now = self.clock.now()
        cancelled: list[str] = []
        for rec in list(self.store.all("bookings")):
            if rec.get("status") != "PENDING":
                continue
            exp = as_dt(rec.get("expires_at"))
            if exp is None or exp > now:
                continue
            booking_id = rec["booking_id"]
            self.store.update("bookings", booking_id, status="CANCELLED")
            self.audit.record(booking_id, "PENDING", "CANCELLED", now, "system")
            cancelled.append(booking_id)
        return cancelled

    def cancel(self, booking_id, approved_by) -> Booking:
        rec = self._require(booking_id)
        status = rec.get("status")
        now = self.clock.now()

        if status == "CANCELLED" and rec.get("refund_id"):
            return self._to_booking(rec)
        if status == "PENDING":
            rec = self.store.update("bookings", booking_id, status="CANCELLED")
            actor = rec.get("guest_id") or "guest"
            self.audit.record(booking_id, "PENDING", "CANCELLED", now, actor)
            return self._to_booking(rec)
        if status != "CONFIRMED":
            raise InvalidTransition(booking_id)
        if not approved_by:
            raise ApprovalRequired("approved_by is required to refund on cancel")

        refund = self.payment.refund(
            rec.get("payment_ref"),
            booking_id,
            rec["total"],
            f"{booking_id}:refund",
        )
        rec = self.store.update(
            "bookings",
            booking_id,
            status="CANCELLED",
            refund_id=refund["refund_id"],
        )
        self.audit.record(booking_id, "CONFIRMED", "CANCELLED", now, approved_by)
        return self._to_booking(rec)

    def _require(self, booking_id: str) -> dict:
        rec = self.store.get("bookings", booking_id)
        if rec is None:
            raise NotFound(booking_id)
        return rec

    def _quote(self, item_type, item_id, guest_id, check_in, check_out, now):
        if item_type == "room":
            guest = self.store.get("guests", guest_id)
            tier = (guest or {}).get("tier") or "Member"
            quote = price_stay(self.store, item_id, check_in, check_out, tier, now)
            return quote.total, quote.currency
        flight = self.store.get("flights", item_id)
        if flight is None:
            raise NotAvailable(item_id)
        return flight["fare"], flight.get("currency", "USD")

    @staticmethod
    def _to_booking(rec: dict) -> Booking:
        return Booking(
            booking_id=rec["booking_id"],
            status=rec["status"],
            expires_at=as_dt(rec.get("expires_at")),
            total=rec["total"],
            refund_id=rec.get("refund_id"),
            payment_ref=rec.get("payment_ref"),
            guest_id=rec.get("guest_id"),
            item_id=rec.get("item_id"),
            item_type=rec.get("item_type"),
            auth_ref=rec.get("auth_ref"),
        )
