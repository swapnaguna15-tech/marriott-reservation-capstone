# Quickstart: Reservation and Booking Orchestration

**Branch**: `001-reservation` | **Date**: 2026-12-04

Validation guide. Implementation lives in `src/reservation/` per [plan.md](./plan.md). Contracts: [python-api.md](./contracts/python-api.md). Data shape: [data-model.md](./data-model.md).

## Prerequisites

- Python 3.11+
- Repo root as cwd

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Starter should already pass seed tests:

```bash
python -m pytest tests -q
```

## TDD sequence

Write **failing** tests in `tests/` before production code. Do not edit `checks/`.

1. `tests/test_search.py` — AC-1 (`search_rooms`, `search_flights`)
2. `tests/test_pricing.py` — AC-2 (pricing-agent)
3. `tests/test_booking.py` — AC-3..AC-6, approval, audit (booking-agent)
4. `tests/test_orchestrator.py` — `book_stay` statuses

After each slice:

```bash
python -m pytest tests/test_search.py -q    # then pricing, booking, orchestrator
```

## Final gate

```bash
python -m pytest -q
python -m pytest checks -q
```

Expected when complete: learner tests green; **16** checks in `checks/test_acceptance.py` green (AC-1..AC-6, governance, orchestrator).

## Smoke

```bash
python -m tools.mcp_smoke
python demo/demo.py 1 2
```

Scenes 3–5 of `demo/demo.py` need the implementation. Optional HTTP:

```bash
uvicorn reservation.api:app --reload
```

## Fixtures to trust

| Check | Expectation |
|-------|-------------|
| AC-1 Miami 21–24 Dec, 2 guests | `{R-MIA-102, R-MIA-103, R-MIA-104, R-MIA-105, R-MIA-106}` |
| AC-2 Platinum `R-MIA-104` 21–24 Dec | total `712.40`, steps season → occupancy_surge → los_discount → tier_discount |
| AC-3 hold | `PENDING`, expiry `now + 15 minutes` |
| AC-4 overlap | `NotAvailable`; checkout-day arrival allowed |
| AC-5 | still pending at 14:59; cancelled after 15:01; cannot confirm |
| AC-6 | one `refund_id`; second cancel does not refund again |
| Orchestrator London 10–13 Jan 2027, 2 guests | `awaiting_approval` then `confirmed` with `approved_by` |

Use `store` and `clock` from `conftest.py`. Identify people only as `guest_id` / `booking_id`.
