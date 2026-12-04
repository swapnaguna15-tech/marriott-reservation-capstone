# Implementation Plan: Reservation and Booking Orchestration

**Branch**: `001-reservation` | **Date**: 2026-12-04 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-reservation/spec.md`

**Note**: Clarification session 2026-12-04 locked rounding, occupied nights, inventory blocking, and approver rules (see [spec.md](./spec.md) Clarifications). Design details are in [research.md](./research.md).

## Summary

Guests search rooms and flights, receive a dynamic stay quote (season → occupancy surge → length-of-stay → tier, rounded once half-up to 2 decimals), then book through a 15-minute hold, mock payment authorize, named-human confirm (capture), and cancel with a single refund.

Implementation is an in-process orchestrator over three owned modules: `search` (AC-1), `pricing` (AC-2, pricing-agent), `booking` (AC-3..AC-6, booking-agent), plus the provided `MockPaymentGateway` (payment-agent). Public signatures are fixed by [docs/INTERFACE.md](../../docs/INTERFACE.md). Data is the in-memory store from `seed.get_store()`. FastAPI handlers stay thin and are not required to pass `checks/`.

## Technical Context

**Language/Version**: Python 3.11+

**Primary Dependencies**: FastAPI, Pydantic v2, pytest (already in `requirements.txt`). No new runtime dependencies.

**Storage**: In-memory `seed.Store` via `seed.get_store(1)` (fresh copy per call / per test). Canonical dataset: `data/capstone1_reservation_dataset.json`. Never read `data/pii/`.

**Testing**: pytest. Learner tests in `tests/` written first (failing). Final gate: `python -m pytest checks -q` (do not edit `checks/`).

**Target Platform**: Local library + thin FastAPI service (macOS/Linux, CI Ubuntu). No UI.

**Project Type**: Library with thin HTTP façade (web-service optional; acceptance is Python import).

**Performance Goals**: Correctness on the synthetic catalog (10 flights, 18 rooms, 6 guests, 4 seed bookings). No throughput target.

**Constraints**: Injected clock only (`reservation.clock.Clock`); never `datetime.now()` in business logic. Idempotency key `{booking_id}:{operation}`. Named `approved_by` on confirm and refund-on-cancel. Audit every transition. No guest PII or payment refs in logs, prompts, test names, or commits.

**Scale/Scope**: AC-1..AC-6 + governance + orchestrator `book_stay`. Out of scope: real payments, loyalty points, UI.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Gate | Status |
|------|--------|
| Python 3.11+, FastAPI, Pydantic v2, pytest; no new runtime deps without a spec change | PASS — stack already in `requirements.txt` |
| Business logic in `src/reservation/*`; FastAPI handlers thin | PASS — see Project Structure |
| Injected clock; never `datetime.now()` in business logic | PASS — use `clock.now()` / `now` argument |
| No code without approved spec; requirements MUST / MUST NOT | PASS — `specs/001-reservation/spec.md` |
| Failing test per AC-1..AC-6 before implementation | PASS — planned in agent mapping |
| Out-of-spec work requires `changes/CR-###.md` | PASS — no extras in this plan |
| Public signatures follow `docs/INTERFACE.md`; never edit `checks/` | PASS — contracts copy that interface |
| Read data only through `seed.get_store()`; never `data/pii/` | PASS |
| Identifiers only: `booking_id`, `guest_id` | PASS |
| States: `PENDING → CONFIRMED → CANCELLED` or `PENDING → CANCELLED` | PASS |
| Holds expire after `pricing_rules.hold_minutes` (15); expired holds never block | PASS |
| `confirm()` and refund-on-cancel require named `approved_by` | PASS |
| Payment idempotency key from `booking_id` + operation | PASS |
| Every transition writes audit `(booking_id, from, to, at, actor)` | PASS |

**Post-design re-check**: PASS. Design adds no extra runtime dependency, no PII path, no alternate state machine, and no defaulted approver.

## Project Structure

### Documentation (this feature)

```text
specs/001-reservation/
├── spec.md
├── plan.md              # This file
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── python-api.md
│   └── openapi.yaml
└── tasks.md             # Created by /speckit.tasks — not this command
```

### Source Code (repository root)

```text
src/reservation/
├── __init__.py          # package
├── clock.py             # PROVIDED — Clock protocol, SystemClock
├── payment.py           # PROVIDED — MockPaymentGateway
├── errors.py            # NotAvailable, ApprovalRequired, InvalidTransition, NotFound
├── models.py            # StayRequest, Quote, BreakdownStep, Booking
├── availability.py      # night range, overlap, active-inventory helpers (booking-agent)
├── search.py            # AC-1 — search_rooms, search_flights
├── pricing.py           # AC-2 — price_stay (pricing-agent)
├── booking.py           # AC-3..AC-6 — BookingService (booking-agent)
├── orchestrator.py      # book_stay
└── api.py               # thin FastAPI routes; no business rules

seed.py                  # PROVIDED — get_store()
conftest.py              # PROVIDED — store, clock (FakeClock)
checks/                  # PROVIDED — DO NOT EDIT
mcp_payment/server.py    # PROVIDED — authorize / capture / refund
hooks/approval_gate.py   # PROVIDED — gates capture and refund

tests/
├── test_seed.py         # PROVIDED
├── test_search.py       # AC-1
├── test_pricing.py      # AC-2
├── test_booking.py      # AC-3..AC-6 + governance
└── test_orchestrator.py # book_stay statuses
```

**Structure Decision**: Single Python package `src/reservation` matching the starter layout. Tests live in `tests/` (TDD). Acceptance remains `checks/`. No frontend.

### Agent topology and AC map

| AC | Behavior | Module | Learner tests | Owner | Model |
|----|----------|--------|---------------|-------|-------|
| AC-1 | Search rooms/flights | `search.py` | `tests/test_search.py` | main agent (CRUD/search) | fast |
| AC-2 | Dynamic quote | `pricing.py` | `tests/test_pricing.py` | **pricing-agent** | reasoning |
| AC-3 | 15-minute PENDING hold | `booking.py` | `tests/test_booking.py` | **booking-agent** | inherit |
| AC-4 | No double-booking | `booking.py` + `availability.py` | `tests/test_booking.py` | **booking-agent** | inherit |
| AC-5 | Hold expiry | `booking.py` | `tests/test_booking.py` | **booking-agent** | inherit |
| AC-6 | Cancel + refund once | `booking.py` | `tests/test_booking.py` | **booking-agent** | inherit |
| Pay | authorize / capture / refund | `payment.py` (provided) | asserted via booking tests | **payment-agent** | read-mostly |
| E2E | `book_stay` | `orchestrator.py` | `tests/test_orchestrator.py` | main agent | inherit |
| Gov | approval + audit | `booking.py` | `tests/test_booking.py` | **booking-agent** | inherit |

Implementation order (TDD): search → pricing-agent → booking-agent (hold, double-book, expiry, refund) → orchestrator → thin API.

## Complexity Tracking

None. All constitution gates pass; no extra projects, stores, or frameworks.
