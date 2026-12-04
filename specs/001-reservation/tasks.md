# Tasks: Reservation and Booking Orchestration

**Input**: Design documents from `/specs/001-reservation/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: Required (constitution + plan: failing test per AC before implementation). Do not edit `checks/`.

**Organization**: Tasks are grouped by user story so each story can be implemented and tested independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: User story label (US1–US7)
- Include exact file paths

## Path Conventions

- Package: `src/reservation/`
- Learner tests: `tests/`
- Acceptance (read-only): `checks/`

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm the starter repo is ready; do not add runtime dependencies.

- [ ] T001 Verify Python 3.11 venv and existing deps in `requirements.txt` (`fastapi`, `pydantic>=2`, `pytest`); run `python -m pytest tests/test_seed.py -q`
- [ ] T002 Confirm data access is only `seed.get_store(1)` via fixtures in `conftest.py`; never read `data/pii/`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Shared types and availability helpers. No user story work until this phase is complete.

**⚠️ CRITICAL**: Blocks all user stories

- [ ] T003 [P] Add `NotAvailable`, `ApprovalRequired`, `InvalidTransition`, `NotFound` in `src/reservation/errors.py` per `contracts/python-api.md`
- [ ] T004 [P] Add `StayRequest`, `BreakdownStep`, `Quote`, `Booking` in `src/reservation/models.py` citing data-model.md `StayRequest.*`, `Quote.total`, `Quote.breakdown`, `Quote.currency`, `Booking.booking_id`, `Booking.status`, `Booking.expires_at`, `Booking.total`, `Booking.refund_id`, `Booking.payment_ref`
- [ ] T005 Implement night iterator, half-open overlap `[check_in, check_out)`, and `is_active(booking, now)` in `src/reservation/availability.py` citing data-model.md `Booking.check_in`, `Booking.check_out`, `Booking.status`, `Booking.expires_at` (active = CONFIRMED or PENDING with `expires_at > now`)

**Checkpoint**: Foundation ready — US1 and US2 can start in parallel

---

## Phase 3: User Story 1 - Search available rooms and flights (Priority: P1) 🎯 MVP

**Goal**: Return only rooms free for the full stay that fit the party, and flights with enough seats (AC-1).

**Independent Test**: `python -m pytest tests/test_search.py -q` (Miami 21–24 Dec party 2; checkout-day occupancy; invalid range; FL-1001 vs sold-out FL-1004)

### Tests for User Story 1

> Write these tests FIRST and ensure they FAIL before implementation

- [ ] T006 [US1] Write failing AC-1 tests in `tests/test_search.py` for `search_rooms` / `search_flights` matching `checks/test_acceptance.py` AC-1 cases and `contracts/python-api.md`

### Implementation for User Story 1

- [ ] T007 [US1] Implement `search_rooms` and `search_flights` in `src/reservation/search.py` using `availability.py`; cite data-model.md `Room.location`, `Room.max_occupancy`, `Flight.origin`, `Flight.destination`, `Flight.depart_at`, `Flight.seats_available`; reject `check_in >= check_out` with `ValueError`

**Checkpoint**: AC-1 learner tests green; search usable without pricing or payment

---

## Phase 4: User Story 2 - Quote a stay with dynamic pricing (Priority: P1)

**Goal**: `price_stay` applies season → occupancy surge → LOS → tier, rounds the stay total once half-up to 2 decimals (AC-2). Owner: **pricing-agent**.

**Independent Test**: `python -m pytest tests/test_pricing.py -q` (712.40, 759.89, 558.00 and breakdown step order)

### Tests for User Story 2

- [ ] T008 [P] [US2] Write failing AC-2 tests in `tests/test_pricing.py` (order, totals, occupancy surge, off-season Member)

### Implementation for User Story 2

- [ ] T009 [US2] Implement `price_stay` in `src/reservation/pricing.py` with `decimal.Decimal` `ROUND_HALF_UP`; cite data-model.md `Quote.total`, `Quote.breakdown`, `Room.base_rate`, `Room.property_id`, `Guest.tier`, and `pricing_rules` bands; unknown tier → 0 discount

**Checkpoint**: AC-2 green without hold/confirm

---

## Phase 5: User Story 3 - Hold inventory for 15 minutes (Priority: P1)

**Goal**: `hold` creates PENDING booking that expires in 15 minutes (AC-3). Owner: **booking-agent**.

**Independent Test**: `python -m pytest tests/test_booking.py -q -k ac3` (or the AC-3 test names) — status PENDING, `expires_at == clock.now() + 15 minutes`

### Tests for User Story 3

- [ ] T010 [US3] Write failing AC-3 tests in `tests/test_booking.py` for `BookingService.hold`

### Implementation for User Story 3

- [ ] T011 [US3] Implement `BookingService` constructor and `hold` in `src/reservation/booking.py` using injected `clock` and `price_stay`; persist via `store.insert`; cite data-model.md `Booking.booking_id`, `Booking.status` (`PENDING`), `Booking.expires_at`, `Booking.total`, `Booking.item_type`, `Booking.item_id`, `Booking.guest_id`; audit `(None, PENDING)`; actor = `guest_id`

**Checkpoint**: A free room can be held for 15 minutes

---

## Phase 6: User Story 4 - Prevent double booking (Priority: P1)

**Goal**: Overlapping active holds/confirmed stays raise `NotAvailable`; checkout-day arrival is allowed (AC-4). Owner: **booking-agent**.

**Independent Test**: Overlap on `R-LON-102` rejected; 24–26 Dec after 21–24 hold accepted; `R-MIA-101` confirmed blocks 22–23 Dec

### Tests for User Story 4

- [ ] T012 [US4] Write failing AC-4 tests in `tests/test_booking.py` (`NotAvailable` on overlap; checkout-day hold succeeds)

### Implementation for User Story 4

- [ ] T013 [US4] Enforce atomic check-then-insert in `src/reservation/booking.py` `hold` via `availability.py`; cite data-model.md `Booking.item_id`, `Booking.status`, `Booking.expires_at` (expired PENDING must not block)

**Checkpoint**: No two active bookings share a night on the same item

---

## Phase 7: User Story 6 - Confirm, cancel, and refund once (Priority: P1)

**Goal**: Named approver confirm (capture) and refund-on-cancel once; pending cancel needs no approver (AC-6 + governance). Owner: **booking-agent** + **payment-agent**.

**Independent Test**: Hold → confirm → cancel → cancel: same `refund_id`, one refund call, room holdable again; `approved_by` None/`""` raises `ApprovalRequired`

### Tests for User Story 6

- [ ] T014 [US6] Write failing AC-6 and governance tests in `tests/test_booking.py` (refund once, approval required, audit trail)

### Implementation for User Story 6

- [ ] T015 [US6] Implement `confirm` and `cancel` in `src/reservation/booking.py` with `MockPaymentGateway` keys `f"{booking_id}:authorize|capture|refund"`; cite data-model.md `Booking.status` transitions, `Booking.payment_ref`, `Booking.auth_ref`, `Booking.refund_id`, `Booking.expires_at` (null on confirm); never default `approved_by`; expose `audit.entries` and `.payment`

**Checkpoint**: Money movement and state changes require a named person; refund is idempotent

---

## Phase 8: User Story 5 - Release inventory when a hold expires (Priority: P2)

**Goal**: `expire_holds` cancels PENDING after 15 minutes; confirm of expired hold is `InvalidTransition` (AC-5). Owner: **booking-agent**.

**Independent Test**: Still pending at 14:59; cancelled after +2s; room searchable; confirm after 16 min raises `InvalidTransition`

### Tests for User Story 5

- [ ] T016 [US5] Write failing AC-5 tests in `tests/test_booking.py`

### Implementation for User Story 5

- [ ] T017 [US5] Implement `expire_holds` and expired-confirm guard in `src/reservation/booking.py`; cite data-model.md `Booking.expires_at`, `Booking.status` (`PENDING` → `CANCELLED`); actor `"system"`; search/hold must ignore expired PENDING even before the sweep (T005 `is_active`)

**Checkpoint**: Expired holds never block inventory

---

## Phase 9: User Story 7 - Orchestrate search, quote, hold, and pay (Priority: P2)

**Goal**: `book_stay` returns `no_availability` | `awaiting_approval` | `confirmed` (authorize on hold path; capture only on confirm).

**Independent Test**: `python -m pytest tests/test_orchestrator.py -q` — London 10–13 Jan 2027, 2 guests, `G-005`: `awaiting_approval` then `confirmed` with `approved_by`

### Tests for User Story 7

- [ ] T018 [P] [US7] Write failing orchestrator tests in `tests/test_orchestrator.py` (`status`, authorize-only without approver)

### Implementation for User Story 7

- [ ] T019 [US7] Implement `Orchestrator.book_stay` in `src/reservation/orchestrator.py` using first room from `search_rooms`, `Guest.tier` from store, `price_stay`, `hold`, authorize, optional `confirm`; return `status`, `booking_id`, `quote`, `trace` per `contracts/python-api.md` and data-model.md `StayRequest.*`

**Checkpoint**: End-to-end stay booking works without HTTP

---

## Phase 10: Polish & Cross-Cutting Concerns

**Purpose**: Thin HTTP, acceptance gate, demo, governance.

- [ ] T020 [P] Add thin FastAPI routes (no business rules) in `src/reservation/api.py` matching `specs/001-reservation/contracts/openapi.yaml`
- [ ] T021 Run `python -m pytest tests -q` then `python -m pytest checks -q`; fix `src/reservation/*` only — never edit `checks/`
- [ ] T022 Run `python demo/demo.py 1 2 3 4 5` and `python -m tools.mcp_smoke`
- [ ] T023 Review diff against `.cursor/BUGBOT.md` (audit, `approved_by`, idempotency keys, injected clock, no PII/payment refs in logs or test names)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Immediate
- **Foundational (Phase 2)**: After Setup — BLOCKS all stories
- **US1 (Phase 3)** and **US2 (Phase 4)**: After Phase 2; can proceed in parallel (different files)
- **US3 (Phase 5)**: After Phase 2 (uses pricing for `Booking.total`; wait for US2 if hold quotes via `price_stay`)
- **US4 (Phase 6)**: After US3 (`hold` exists)
- **US6 (Phase 7)**: After US3
- **US5 (Phase 8)**: After US3
- **US7 (Phase 9)**: After US1, US2, US3, US6
- **Polish (Phase 10)**: After intended stories

### User Story Dependencies

- **US1 (P1)**: After Phase 2 only — MVP
- **US2 (P1)**: After Phase 2; occupancy uses seed bookings + optional US3 holds
- **US3 (P1)**: After US2 if hold stores a quote
- **US4 (P1)**: After US3
- **US6 (P1)**: After US3
- **US5 (P2)**: After US3
- **US7 (P2)**: After US1–US3 and US6

### Within Each User Story

- Tests MUST fail before implementation
- Shared models (Phase 2) before services
- Story complete before the next dependent story

### Parallel Opportunities

- T003 and T004 (different files)
- T006 vs T008 (search tests vs pricing tests) after Phase 2
- T007 vs T009 after those tests fail
- T018 after US6 (orchestrator tests file is distinct); do not parallel T012–T017 (all `tests/test_booking.py` / `booking.py`)
- T020 can overlap with T022 once US7 works

---

## Parallel Example: User Story 1 + 2 (after Phase 2)

```bash
# After T005:
# Agent A (fast): T006 then T007 — tests/test_search.py, src/reservation/search.py
# Agent B (pricing-agent): T008 then T009 — tests/test_pricing.py, src/reservation/pricing.py
```

## Parallel Example: booking-agent after US3

```bash
# Sequential in booking.py (not parallel):
# T012 → T013 (AC-4)
# T014 → T015 (AC-6)
# T016 → T017 (AC-5)
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1 Setup
2. Phase 2 Foundational
3. Phase 3 US1 search
4. **STOP**: `python -m pytest tests/test_search.py -q`

### Incremental Delivery

1. Setup + Foundational
2. US1 search → demo search
3. US2 pricing-agent → AC-2 totals
4. US3 hold → AC-3
5. US4 no double-book → AC-4
6. US6 confirm/cancel/refund → AC-6 + governance
7. US5 expiry → AC-5
8. US7 orchestrator → `book_stay`
9. Polish → `python -m pytest checks -q`

### Parallel Team Strategy

1. Together: Phase 1–2
2. Fast model: US1 (`search.py`)
3. pricing-agent: US2 (`pricing.py`)
4. booking-agent: US3–US6 (`booking.py`) then US5
5. Main agent: US7 + FastAPI
6. payment-agent: review idempotency keys and MCP tools only

---

## Notes

- [P] = different files, no unfinished dependency
- Identifiers in tests: `booking_id` / `guest_id` only
- Injected clock only — never `datetime.now()` in `src/reservation` business logic
- Next: `/speckit.analyze` then implement in this task order
