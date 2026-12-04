# Research: Reservation and Booking Orchestration

**Branch**: `001-reservation` | **Date**: 2026-12-04

Phase 0 resolutions. Stakeholder clarifications (2026-12-04) locked rounding, occupied nights, inventory blocking, and approver rules. Remaining design choices come from the constitution, `pricing_rules`, and AC fixtures.

## 1. Stay-date inclusivity

- **Decision** (clarified): Room occupancy is the half-open interval `[check_in, check_out)`. Checkout morning is free for a new arrival. Season windows (`MM-DD` `from`/`to`) are inclusive of both ends and may wrap 31 December. Season applies only to occupied nights, not to checkout day.
- **Rationale**: Stakeholder Option A. AC-1 asserts checkout day is free (`R-MIA-101` checkout 23 Dec is available for a 23–25 Dec search). Length of stay is `(check_out - check_in).days`.
- **Alternatives considered**: Inclusive checkout night (would fail AC-1 and AC-4 same-day arrival). Exclusive season end dates (would mis-price 3 January holiday peak).

## 2. What blocks inventory

- **Decision** (clarified): A night is blocked by a **CONFIRMED** booking or a **PENDING** hold whose `expires_at` is still in the future relative to `now`. **CANCELLED** bookings and **PENDING** holds with `expires_at <= now` MUST NOT block, even if `expire_holds()` has not yet rewritten status. Flight search uses `seats_available` on the flight record (AC-1), not room-style booking overlap.
- **Rationale**: Constitution: "Expired holds never block inventory." Seed `B-0002` is PENDING but expired and AC-1 includes `R-MIA-102`. `B-0004` CANCELLED includes `R-MIA-103`. `B-0001` CONFIRMED excludes `R-MIA-101`.
- **Alternatives considered**: Block until `expire_holds()` runs (fails AC-5 search-after-expiry if confirm also checks wall expiry, and would keep expired seed hold blocking AC-1). Count flight bookings against seats (AC-1 expects `FL-1001` still listed despite seed booking `B-0003`).

## 3. Approval roles

- **Decision** (clarified): `approved_by` is any non-empty string (after strip). No role directory. `confirm` and refund-on-cancel of **CONFIRMED** MUST raise `ApprovalRequired` when it is missing or blank. Cancel of **PENDING** releases inventory without refund and MUST NOT require a named approver; expiry records actor `"system"`. Never default `approved_by`.
- **Rationale**: Constitution and `test_gov_human_approval_required` use `"duty.manager"` vs `None` / `""`. Checks do not require a specific role value.
- **Alternatives considered**: Fixed allow-list of roles (not in spec or checks). Require approval to cancel a pending hold (no failing check; would block `expire_holds()`).

## 4. Money rounding

- **Decision** (clarified 2026-12-04): Compute nightly and stay math in `decimal.Decimal`. Round the stay total **once**, `ROUND_HALF_UP`, to 2 decimals. Return `float` on `Quote.total` to match the interface. Do not round nightly figures before the stay-level LOS and tier discounts.
- **Rationale**: Stakeholder accepted Option A. AC-2: `209 × 1.30 × 3 × 0.95 × 0.92 → 712.40`. Binary floats alone can miss the cent.
- **Alternatives considered**: Round each night first; banker's rounding; unrounded float — all fail AC-2.

## 5. Pricing formula and occupancy

- **Decision**: Nightly = `base_rate × season(night) × surge(property occupancy that night)`. Stay = `sum(nightly) × (1 − LOS) × (1 − tier)` then round once. Occupancy = (active bookings at the property that night) / (rooms at that property). Active = CONFIRMED or unexpired PENDING. Surge = highest matching band (0.0→1.0, 0.50→1.10, 0.80→1.25). LOS = highest matching band (3 nights 5%, 7 nights 12%). Unknown tier → 0 discount, not an error. Breakdown items `.step` in order `season`, `occupancy_surge`, `los_discount`, `tier_discount`.
- **Rationale**: `pricing_rules.notes` and AC-2 occupancy fixture (holds on `R-MIA-102` and `R-MIA-103` → 3/6 on nights 21–22 → 759.89).
- **Alternatives considered**: Occupancy across the whole stay as one ratio; apply discounts before summing nights — both fail AC-2.

## 6. Orchestrator room choice and payment sequence

- **Decision**: `book_stay` searches, takes the first room `search_rooms` returns, looks up the guest's `tier`, quotes, `hold`s, `authorize`s with `idempotency_key=f"{booking_id}:authorize"`. If `approved_by` is truthy, `confirm` (capture). Statuses: `no_availability` (no hold), `awaiting_approval` (hold + authorize only), `confirmed`. Return dict includes `status`, `booking_id` (when held), `quote`, and a `trace` list of step labels for the demo.
- **Rationale**: `checks/test_acceptance.py::test_orchestrator_end_to_end` and `demo/demo.py` scene 4. First-available is deterministic enough for London 10–13 Jan 2027 (several free rooms).
- **Alternatives considered**: Cheapest room (not required). Capture on hold (violates FR-020).

## 7. Stack and agents

- **Decision**: Python 3.11, FastAPI, Pydantic v2, pytest, in-memory `seed.get_store()`. Fast model for search/CRUD; **pricing-agent** (reasoning) owns `pricing.py`; **booking-agent** owns hold/confirm/cancel/expiry; **payment-agent** uses provided `MockPaymentGateway` / MCP tools `authorize`, `capture`, `refund`. Capture and refund are hook-gated (`hooks/approval_gate.py`). No new packages.
- **Rationale**: Constitution + `docs/PROMPTS.md` plan step. MCP is for live agent payment calls; tests inject `MockPaymentGateway` directly.
- **Alternatives considered**: SQL store, Stripe, extra HTTP client — all out of spec and would need a spec change for new deps.

## 8. Availability helper sharing

- **Decision**: One `availability` helper used by search, pricing occupancy, and `hold`: nights iterator, overlap on `[start, end)`, `is_active(booking, now)`. `hold` MUST check then `store.insert` in the same call (no yield between) so two sequential holds cannot double-book.
- **Rationale**: Bugbot rule: availability checks and inserts that are not atomic are a double-booking risk. Tests are single-threaded; atomicity is "same function, no intervening store writes."
- **Alternatives considered**: Duplicate overlap logic per module (drift risk).
