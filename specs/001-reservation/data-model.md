# Data Model: Reservation and Booking Orchestration

**Branch**: `001-reservation` | **Date**: 2026-12-04

Catalog entities live in `seed.Store` (copy of `data/capstone1_reservation_dataset.json`). Runtime types are in `reservation.models`. Dates are `datetime.date`. Clock times are timezone-aware UTC `datetime`.

## Room

| Field | Type | Rules |
|-------|------|--------|
| room_id | str | Unique, e.g. `R-MIA-104` |
| property_id | str | Groups rooms for occupancy surge |
| hotel | str | Display only |
| location | str | Exact match for search |
| room_type | str | |
| base_rate | float | Nightly before adjustments |
| max_occupancy | int | Party size MUST be ≤ this |
| currency | str | USD in the catalog |

## Flight

| Field | Type | Rules |
|-------|------|--------|
| flight_id | str | Unique |
| origin, destination | str | Airport codes |
| depart_at | str/datetime | Search matches calendar date of departure |
| seats_available | int | Search requires `seats_available >= seats` |
| fare | float | Published fare; no stay pricing stack |
| currency | str | |

## Guest

| Field | Type | Rules |
|-------|------|--------|
| guest_id | str | Only public guest key |
| tier | str | Member, Silver, Gold, Platinum, Titanium, Ambassador |
| home_country | str | Unused by pricing |

Contact fields MUST NOT be read (`data/pii/` is out of bounds).

## Pricing rules (store.pricing_rules)

- `hold_minutes`: 15
- `order`: season, occupancy_surge, los_discount, tier_discount
- `seasons[]`: `{name, from, to, multiplier}` inclusive `MM-DD`, may wrap year-end
- `default_season_multiplier`: 1.0
- `occupancy_surge[]`: `{min_occupancy, multiplier}` — highest matching band
- `los_discounts[]`: `{min_nights, discount}` — highest matching band
- `tier_discounts`: map tier → discount fraction
- Rounding: stay total once, half-up, 2 decimals

## Quote (computed)

| Field | Type | Rules |
|-------|------|--------|
| total | float | Rounded stay total |
| currency | str | From the room |
| breakdown | list[BreakdownStep] | Exactly four items, `.step` in published order |

Nightly (unrounded): `base_rate × season(night) × surge(occupancy that night)`.  
Stay before round: `sum(nightly) × (1 − LOS) × (1 − tier)`.

## Booking (store + Booking object)

| Field | Type | Rules |
|-------|------|--------|
| booking_id | str | `store.next_id("bookings", "B-")` |
| item_type | str | `room` or `flight` |
| item_id | str | room_id or flight_id |
| guest_id | str | |
| check_in, check_out | date | Room: check_in < check_out; nights `[check_in, check_out)` |
| status | str | `PENDING` \| `CONFIRMED` \| `CANCELLED` |
| created_at | datetime | `clock.now()` |
| expires_at | datetime \| null | `now + hold_minutes` while PENDING; null after confirm |
| total | float | Quoted stay (or fare) |
| payment_ref | str \| null | After capture |
| auth_ref | str \| null | After authorize (may be store-only) |
| refund_id | str \| null | After refund; same value on repeat cancel |

`Booking.audit` is not a field; `BookingService.audit.entries` is the trail.

### State machine

```text
(none) --hold--> PENDING --confirm--> CONFIRMED --cancel--> CANCELLED
                    |                                      ^
                    +-----expire_holds / cancel------------+
```

No other transitions. Confirm of expired PENDING → `InvalidTransition`. Repeat cancel of a refunded CONFIRMED→CANCELLED stay is idempotent (same `refund_id`).

### Validation

- Room hold/search: `check_in < check_out` else `ValueError`
- Overlap on an **active** booking for the same `item_id` → `NotAvailable`
- Active = `CONFIRMED`, or `PENDING` with `expires_at > now`
- Confirm/refund-on-cancel: non-empty `approved_by` else `ApprovalRequired`
- Unknown booking_id → `NotFound`

## Audit entry

| Field | Type | Rules |
|-------|------|--------|
| booking_id | str | |
| from | str \| None | `None` on first hold |
| to | str | PENDING, CONFIRMED, CANCELLED |
| at | datetime | `clock.now()` |
| actor | str | guest_id on hold; `approved_by` on confirm/cancel; `"system"` on expiry |

## StayRequest

| Field | Type | Rules |
|-------|------|--------|
| location | str | |
| check_in, check_out | date | |
| guests | int | |
| guest_id | str | |

## Orchestrator result

| Field | Type | Rules |
|-------|------|--------|
| status | str | `no_availability` \| `awaiting_approval` \| `confirmed` |
| booking_id | str \| omitted | Present when a hold was created |
| quote | dict | `total`, `currency` (when quoted) |
| trace | list[str] | Step labels for the demo |

## Relationships

- Room N — 1 Property (via `property_id`); occupancy denominator = count of rooms with that `property_id`
- Guest 1 — N Booking
- Booking 1 — N Audit entry
- Booking 0..1 Quote (total copied onto the booking at hold)
