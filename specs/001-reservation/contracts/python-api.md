# Python contract (acceptance imports)

Canonical signatures: [docs/INTERFACE.md](../../../docs/INTERFACE.md). Do not edit `checks/`.

Dates: `datetime.date`. `now` / clock: timezone-aware UTC `datetime`. Payment: `reservation.payment.MockPaymentGateway`.

## `reservation.errors`

- `NotAvailable`
- `ApprovalRequired`
- `InvalidTransition`
- `NotFound`

## `reservation.models`

- `StayRequest(location, check_in, check_out, guests, guest_id)`
- `Quote`: `.total: float`, `.breakdown` (items with `.step`)
- `Booking`: `.booking_id`, `.status`, `.expires_at`, `.total`, `.refund_id`, `.payment_ref`

## `reservation.search`

```text
search_rooms(store, location, check_in, check_out, guests, now) -> list[dict]
search_flights(store, origin, destination, on, seats, now) -> list[dict]
```

Room dicts are catalog records (`room_id`, …). Invalid range (`check_in >= check_out`) raises `ValueError`.

## `reservation.pricing`

```text
price_stay(store, room_id, check_in, check_out, tier, now) -> Quote
```

`breakdown[].step` order: `season`, `occupancy_surge`, `los_discount`, `tier_discount`.

## `reservation.booking`

```text
BookingService(store, clock, payment)
  .hold(item_type, item_id, guest_id, check_in, check_out) -> Booking
  .confirm(booking_id, approved_by) -> Booking
  .expire_holds() -> list[str]
  .cancel(booking_id, approved_by) -> Booking
  .audit.entries -> list[dict]   # keys: booking_id, from, to, at, actor
  .payment                         # the injected gateway (tests inspect .calls)
```

Idempotency keys: `f"{booking_id}:authorize"`, `f"{booking_id}:capture"`, `f"{booking_id}:refund"`.

`confirm` authorizes if needed (idempotent), then captures. `approved_by` falsy → `ApprovalRequired`. Expired PENDING → `InvalidTransition`.

## `reservation.orchestrator`

```text
Orchestrator(store, clock, service).book_stay(StayRequest, approved_by=None) -> dict
```

`status` ∈ `no_availability`, `awaiting_approval`, `confirmed`.

## Payment MCP (live agents, not checks)

Tools on `marriott-payment-mock`: `authorize`, `capture`, `refund`.  
Hook gates **capture** and **refund** unless `approvals/approved.json` lists the `booking_id`.
