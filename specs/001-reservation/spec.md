# Feature Specification: Reservation and Booking Orchestration

**Feature Branch**: `001-reservation`

**Created**: 2026-12-04

**Status**: Draft

**Input**: User description: "Reservation and booking orchestration: guests search rooms and flights, get a dynamic price (season, occupancy surge, length-of-stay and tier discounts, in that order), and book through hold (15 min) then pay, confirm & cancel with refund. Include AC-1 through AC-6 as Given/When/Then. Out of scope: real payments, loyalty points, UI."

## Clarifications

### Session 2026-12-04

- Q: How should a stay total be rounded when season, occupancy surge, length-of-stay, and tier discounts have been applied? → A: Round the stay total once, half-up, to 2 decimals; do not round nightly rates first
- Q: Which dates of a stay count as occupied nights (and therefore as nights that get a season rate)? → A: Occupied nights are check-in through the night before check-out; checkout day is free; season windows are inclusive and may wrap year-end
- Q: Which bookings must keep a room from appearing in search or being held for overlapping nights? → A: Confirmed stays and unexpired pending holds block; cancelled and expired holds do not, even before an expiry sweep
- Q: Who is allowed to confirm a stay or approve a refund when a confirmed stay is cancelled? → A: Any non-empty named person; never default it; required for confirm and refund-on-cancel only

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Search available rooms and flights (Priority: P1)

A guest looking for a stay or a journey needs a truthful list of rooms and flights. Search MUST return only inventory that can actually be taken for the whole requested period: the party fits the room, every night of the stay is free, and a flight still has enough seats. Inventory that is confirmed, or on an unexpired hold, MUST NOT appear. Inventory that is cancelled or whose hold has already expired MUST appear again.

**Why this priority**: Search is the first step of booking. A false-available result causes failed holds and oversells.

**Independent Test**: Can be fully tested against the seeded catalog (Miami, New York, London rooms and the ten flights) without pricing or payment.

**Acceptance Scenarios**:

1. **AC-1** **Given** a confirmed stay on room `R-MIA-101` covering 20–23 December 2026, an already-expired hold on `R-MIA-102`, and a cancelled stay on `R-MIA-103`, **When** a party of 2 searches Miami rooms for 21–24 December 2026, **Then** the result MUST be exactly `{R-MIA-102, R-MIA-103, R-MIA-104, R-MIA-105, R-MIA-106}` and MUST NOT include `R-MIA-101`.
2. **AC-1** **Given** `R-MIA-101` sleeps 2 and Queen Queen rooms `R-MIA-103` and `R-MIA-104` sleep 4, and a confirmed stay on `R-MIA-101` checks out on 23 December 2026, **When** a party of 4 searches Miami rooms for 23–25 December 2026, **Then** `R-MIA-101` MUST be omitted (occupancy too low) and `{R-MIA-103, R-MIA-104}` MUST be included (checkout night is free).
3. **AC-1** **Given** a requested room stay whose check-in date is not before check-out, **When** search is requested, **Then** the request MUST be rejected as invalid.
4. **AC-1** **Given** flight `FL-1001` MIA→JFK on 20 December 2026 has seats and flight `FL-1004` LHR→MIA on 27 December 2026 has zero seats, **When** a traveler searches those routes for 1 seat, **Then** the MIA→JFK search MUST return only `FL-1001` and the LHR→MIA search MUST return no flights.

---

### User Story 2 - Quote a stay with dynamic pricing (Priority: P1)

Before holding a room, the guest MUST see a single stay total built from the room's base rate with four adjustments applied in this exact order: season, occupancy surge, length-of-stay discount, tier discount. The quote MUST show that breakdown so the guest can see how the total was produced.

**Why this priority**: Price is the decision to book. Applying discounts in the wrong order, or rounding more than once, produces a different total than the published offer.

**Independent Test**: Can be fully tested by quoting known rooms and dates from the catalog, including occupancy created by other holds, without confirming payment.

**Acceptance Scenarios**:

1. **AC-2** **Given** room `R-MIA-104` (base 209) for 21–24 December 2026 (3 nights in holiday peak, no occupancy surge) quoted for a Platinum guest, **When** the stay is priced, **Then** the breakdown steps MUST be `season`, `occupancy_surge`, `los_discount`, `tier_discount` in that order and the total MUST be 712.40 (209 × 1.30 × 3 × 0.95 × 0.92, stay total rounded once half-up to 2 decimals).
2. **AC-2** **Given** additional unexpired holds on `R-MIA-102` and `R-MIA-103` for the same 21–24 December 2026 window so property occupancy on 21 and 22 December is 3 of 6 rooms, **When** `R-MIA-104` is priced for Platinum on those dates, **Then** the total MUST be 759.89 (nights 21 and 22 at the 1.10 occupancy surge).
3. **AC-2** **Given** room `R-NYC-101` for 10–12 February 2027 quoted for a Member, **When** the stay is priced, **Then** the total MUST be 558.00 (off-season, no surge, stay shorter than 3 nights, Member discount 0).

---

### User Story 3 - Hold inventory for 15 minutes (Priority: P1)

A guest who accepts a quote MUST be able to place a short exclusive hold so the room (or flight) is not sold to someone else while they arrange payment and human confirmation. The hold MUST start as pending and MUST expire 15 minutes after it is placed.

**Why this priority**: Without a hold, two guests can race for the same room. A hold that never expires blocks inventory forever.

**Independent Test**: Can be tested by holding a free London room and reading status and expiry against a controllable clock.

**Acceptance Scenarios**:

1. **AC-3** **Given** room `R-LON-101` is free for 21–23 December 2026, **When** a guest holds it, **Then** the booking MUST be `PENDING` and MUST expire exactly 15 minutes after the time of the hold.

---

### User Story 4 - Prevent double booking (Priority: P1)

Two guests MUST NOT be able to hold or confirm overlapping nights on the same room. The night of check-out MUST NOT block a new arrival that same day. Confirmed stays MUST block new holds the same way an active hold does.

**Why this priority**: Oversell is the primary operational failure of a reservation service.

**Independent Test**: Can be tested by two overlapping hold attempts and by holding a room that already has a confirmed stay in the seed catalog.

**Acceptance Scenarios**:

1. **AC-4** **Given** an active hold on `R-LON-102` for 21–24 December 2026, **When** another guest tries to hold the same room for 23–26 December 2026, **Then** the second hold MUST be rejected as not available; **When** that guest instead holds 24–26 December 2026 (arriving on the first stay's check-out day), **Then** the hold MUST succeed as `PENDING`.
2. **AC-4** **Given** a confirmed stay on `R-MIA-101` covering 22 December 2026, **When** a guest tries to hold that room for 22–23 December 2026, **Then** the hold MUST be rejected as not available.

---

### User Story 5 - Release inventory when a hold expires (Priority: P2)

A pending hold that outlives 15 minutes MUST be cancelled and MUST stop blocking search and new holds. A guest MUST NOT be able to confirm a hold after it has expired. A hold that is still inside the 15-minute window MUST remain pending.

**Why this priority**: Expired holds that still block rooms create false scarcity; confirming them after expiry creates a stay the guest never paid for in time.

**Independent Test**: Can be tested by advancing a controllable clock to 14:59 and then past 15:00 on a New York hold, then searching and attempting confirm.

**Acceptance Scenarios**:

1. **AC-5** **Given** a pending hold on `R-NYC-103` for 5–7 January 2027, **When** 14 minutes 59 seconds have passed and expiry is processed, **Then** that hold MUST NOT be cancelled; **When** 2 more seconds pass and expiry is processed, **Then** that booking MUST be `CANCELLED` and `R-NYC-103` MUST appear again in search for those dates.
2. **AC-5** **Given** a pending hold on `R-NYC-104` that has been expired for more than 15 minutes, **When** someone tries to confirm it with a named approver, **Then** the confirm MUST be rejected as an invalid transition.

---

### User Story 6 - Confirm, cancel, and refund once (Priority: P1)

After a hold, payment is authorized and a named human approver confirms the stay. A confirmed stay MAY be cancelled with a named approver; that cancellation MUST request a refund exactly once even if cancel is asked again. After cancel, the room MUST be free for a new hold. Confirming or refunding without a named approver MUST be refused.

**Why this priority**: Money movement and state changes need a human on the hook; duplicate refunds are a finance defect.

**Independent Test**: Can be tested by hold → confirm → cancel → cancel on a free London suite, then holding the same room again.

**Acceptance Scenarios**:

1. **AC-6** **Given** a pending hold on `R-LON-105` that is then confirmed by a named approver, **When** the stay is cancelled with a named approver and cancel is requested a second time, **Then** both results MUST be `CANCELLED`, both MUST share the same refund identifier, refund MUST have been requested exactly once, and a new hold on `R-LON-105` for the same dates MUST succeed as `PENDING`.

---

### User Story 7 - Orchestrate search, quote, hold, and pay (Priority: P2)

A guest who asks to book a stay (location, dates, party size, guest) MUST be taken through search, quote, hold, and payment authorize as one journey. If no room fits, the journey MUST stop with no availability. If a room is held but no named approver is present, the journey MUST wait for approval after authorizing payment. If a named approver is present, the stay MUST be confirmed.

**Why this priority**: The product is orchestration, not disconnected steps. Search, price, and booking still work without this journey, so it is P2.

**Independent Test**: Can be tested by booking a 10–13 January 2027 London stay for 2 guests once without an approver and once with an approver.

**Acceptance Scenarios**:

1. **Given** rooms are free in London for 10–13 January 2027 for a party of 2, **When** a stay is booked without a named approver, **Then** the result MUST be `awaiting_approval` and payment MUST have been authorized (not captured).
2. **Given** the same request with a named approver, **When** a stay is booked, **Then** the result MUST be `confirmed`.
3. **Given** no room at the location can sleep the party for the full stay, **When** a stay is booked, **Then** the result MUST be `no_availability` and MUST NOT create a hold.

---

### Edge Cases

- Check-in on the same calendar day as check-out, or after check-out, MUST be rejected for room search and for a room hold.
- A party larger than a room's maximum occupancy MUST NOT see or hold that room, even if the dates are free.
- A cancelled stay MUST NOT block inventory.
- An expired pending hold MUST NOT block inventory, even before a background expiry pass has rewritten its status, once its expiry time is in the past.
- Season windows MAY wrap the year end (holiday peak 18 December–3 January) and MUST apply to each night independently.
- Occupancy surge MUST use property occupancy that night: active bookings (confirmed, or pending and not expired) at the property divided by rooms at the property. Thresholds are 0.0 → 1.0, 0.50 → 1.10, 0.80 → 1.25; the highest matching threshold applies.
- Length-of-stay discount uses the highest matching band (3 nights → 5%, 7 nights → 12%). A 1- or 2-night stay gets no length-of-stay discount.
- Unknown membership tier MUST be treated as no tier discount (0), not as an error that blocks a quote.
- Confirm of a booking that is not `PENDING`, and cancel of a booking that is not `PENDING` or `CONFIRMED`, MUST be rejected as an invalid transition — except that cancel of an already `CANCELLED` confirmed-then-refunded stay MUST be idempotent (same refund identifier, no second refund).
- Confirm and refund-on-cancel MUST be rejected when the approver name is missing or blank.
- Payment authorize, capture, and refund MUST be safe to retry: the same booking and operation MUST NOT charge or refund twice.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Guests MUST be able to search rooms by location, check-in date, check-out date, and party size, and receive only rooms at that location whose maximum occupancy is at least the party size and that are free for every night of `[check-in, check-out)`.
- **FR-002**: Guests MUST be able to search flights by origin, destination, departure date, and seat count, and receive only flights on that date with at least that many seats remaining.
- **FR-003**: Room search and room hold MUST reject a range whose check-in is not strictly before check-out.
- **FR-004**: The stay quote MUST apply adjustments in this order and MUST expose them as a breakdown in the same order: season, occupancy surge, length-of-stay discount, tier discount.
- **FR-005**: Nightly rate MUST be `base_rate × season(night) × occupancy_surge(property occupancy that night)`. Stay total MUST be `sum(nightly) × (1 − length-of-stay discount) × (1 − tier discount)`.
- **FR-006**: Season MUST be evaluated per occupied night only (not checkout day) against inclusive season windows (holiday peak 18 December–3 January at 1.30, spring 1 March–30 April at 1.10, otherwise 1.0). Windows MAY wrap 31 December.
- **FR-007**: Occupancy for a night MUST be (confirmed stays, plus pending holds that have not expired, at that property that night) ÷ (rooms at that property). Cancelled stays and expired holds MUST NOT count. The surge multiplier MUST be the highest band whose minimum occupancy is met (0.0 → 1.0, 0.50 → 1.10, 0.80 → 1.25).
- **FR-008**: Length-of-stay discount MUST use the highest matching band of the published rules (3 nights 5%, 7 nights 12%).
- **FR-009**: Tier discount MUST use the guest tier's published rate (Member 0, Silver 2%, Gold 5%, Platinum 8%, Titanium 10%, Ambassador 12%).
- **FR-010**: The stay total MUST be rounded once, half-up, to 2 decimal places after season, occupancy surge, length-of-stay, and tier discounts. Intermediate nightly figures MUST NOT be rounded before that stay total.
- **FR-011**: A hold MUST create a booking in `PENDING` that expires after `hold_minutes` (15) from the time of the hold, at the quoted total, and MUST block that item for `[check-in, check-out)`.
- **FR-012**: A hold or confirm MUST be rejected as not available when another confirmed stay or unexpired pending hold occupies the same item on any overlapping night. Check-out day MUST NOT count as an occupied night. Search and hold MUST treat a pending hold as expired (not blocking) as soon as its expiry time is in the past, even if an expiry sweep has not yet rewritten its status to cancelled.
- **FR-013**: Booking state MUST allow only `PENDING → CONFIRMED → CANCELLED` or `PENDING → CANCELLED`. No other transitions are permitted.
- **FR-014**: Processing hold expiry MUST cancel every pending booking whose expiry time is in the past, MUST return those booking identifiers, and MUST leave unexpired pending holds untouched. Expired holds MUST never block inventory.
- **FR-015**: Confirm MUST capture authorized payment and move `PENDING → CONFIRMED` only when a named human approver is supplied (any non-empty name; no role directory). A missing or blank approver MUST be rejected as approval required. The service MUST NOT invent or default an approver. An expired or non-pending booking MUST be rejected as an invalid transition.
- **FR-016**: Cancel of a `CONFIRMED` stay MUST request a refund of the captured amount, MUST move the stay to `CANCELLED`, and MUST release inventory. Cancel of a `PENDING` hold MUST release inventory without a refund and MUST NOT require a named approver (expiry sweeps use actor `system`).
- **FR-017**: Refund-on-cancel of a `CONFIRMED` stay MUST require a named human approver (any non-empty name). A missing or blank approver MUST be rejected as approval required. A second cancel MUST return the same refund identifier and MUST NOT request a second refund.
- **FR-018**: Every payment authorize, capture, and refund MUST carry an idempotency key derived from the booking identifier and the operation so retries cannot double-charge or double-refund.
- **FR-019**: Every state transition MUST write an audit entry with booking identifier, previous state, new state, time, and actor. The first hold MUST audit `from` as empty/`none` to `PENDING`.
- **FR-020**: The book-a-stay journey MUST return `no_availability`, `awaiting_approval` (hold + authorize, no named approver), or `confirmed` (named approver present). It MUST NOT capture payment until confirm.
- **FR-021**: Operational records, messages, and audit trails MUST NOT contain guest names, e-mails, phone numbers, or payment references. Booking identifier and guest identifier are the only guest keys permitted.
- **FR-022**: Hold expiry, availability "as of", quotes, and audit timestamps MUST use a time source supplied to the service so that "now" is deterministic. The service MUST NOT read the wall-clock time itself when deciding expiry or availability.

### Key Entities

- **Room**: A bookable unit at a property (identifier, property, location, room type, base rate, maximum occupancy, currency).
- **Flight**: A bookable journey (identifier, origin, destination, departure, seats remaining, fare, currency).
- **Guest**: A traveler referenced only by guest identifier and membership tier. Contact details are out of this service's view.
- **Booking**: A hold or stay on one item (room or flight) for a guest, with status `PENDING` | `CONFIRMED` | `CANCELLED`, optional expiry, quoted total, and opaque payment/refund identifiers after money movement.
- **Quote**: A stay total plus an ordered breakdown of season, occupancy surge, length-of-stay discount, and tier discount.
- **Pricing rules**: Published season windows, occupancy-surge bands, length-of-stay bands, tier discounts, hold length (15 minutes), rounding rule, and application order.
- **Audit entry**: One state change (booking identifier, from, to, at, actor).
- **Stay request**: Location, check-in, check-out, party size, and guest identifier for the orchestrated book-a-stay journey.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every room and flight search used in acceptance returns exactly the available set defined in AC-1 (no oversell, no false unavailability of cancelled or expired inventory).
- **SC-002**: Every published quote in AC-2 matches to the cent (712.40, 759.89, 558.00) after a single half-up round of the stay total, and lists the four pricing steps in the required order.
- **SC-003**: 100% of new holds are pending and expire 15 minutes after placement (AC-3).
- **SC-004**: 100% of overlapping hold attempts on the same room are rejected; a stay that starts on another stay's check-out day is accepted (AC-4).
- **SC-005**: Holds become cancellable and searchable again the first time expiry is processed after 15 minutes, and cannot be confirmed after expiry (AC-5).
- **SC-006**: Cancelling a confirmed stay always yields one refund identifier; a repeated cancel does not create a second refund; the room is holdable again (AC-6).
- **SC-007**: Confirm and refund-on-cancel never succeed without a non-empty named approver.
- **SC-008**: Every completed hold → confirm → cancel path writes three audit entries `(none→PENDING)`, `(PENDING→CONFIRMED)`, `(CONFIRMED→CANCELLED)` with an actor on each.

## Assumptions

- Catalog, guests, bookings, and pricing rules are the synthetic capstone dataset (10 flights, 18 rooms, 6 guests, 4 seed bookings). Night occupancy and search examples in AC-1 and AC-2 are relative to that catalog.
- (Confirmed) Occupied nights are `[check-in, check-out)`; checkout morning is free for a new arrival. Season calendar windows are inclusive and may wrap year-end.
- Flight search matches the departure calendar date and remaining seats only; flight pricing stays at the published fare (no season/surge/LOS/tier stack on flights).
- "Pay" means authorize on hold and capture on confirm through a mock payment provider. Card data is never collected or stored.
- (Confirmed) Approver is any non-empty named person; there is no role directory. Confirm and refund-on-cancel require it; pending-hold cancel and expiry do not.
- Repeating authorize, capture, or refund for the same booking and operation MUST reuse the first result (no second charge or refund).
- Public search, quote, hold, confirm, cancel, and book-a-stay records follow the published booking contract so AC-1..AC-6 can be verified without changing that contract.
- Guest contact data is not required and MUST NOT be read.

## Out of Scope

- Real payment processing, card networks, or settlement.
- Loyalty points earn or burn (tier is used only as a rate discount).
- Any user interface (this is a service contract and orchestration, not screens).
- Packages that bind a room and a flight into one booking.
- Multi-room or multi-guest splits under a single booking identifier.
- Waitlists, overbooking by design, or paid hold extensions.
- Taxes, resort fees, currency conversion, or rate-plan inventory other than the published base rate plus the four adjustments.
