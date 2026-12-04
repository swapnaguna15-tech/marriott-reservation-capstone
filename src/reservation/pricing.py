"""Dynamic stay pricing (AC-2). Season → occupancy surge → LOS → tier."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal

from reservation.availability import as_date, as_dt, nights


@dataclass(frozen=True)
class BreakdownStep:
    step: str


@dataclass(frozen=True)
class Quote:
    total: float
    breakdown: list[BreakdownStep]
    currency: str = "USD"


def _parse_mmdd(mmdd: str) -> tuple[int, int]:
    month_s, day_s = mmdd.split("-")
    return int(month_s), int(day_s)


def _season_multiplier(night: date, rules: dict) -> Decimal:
    md = (night.month, night.day)
    for season in rules.get("seasons", []):
        start = _parse_mmdd(season["from"])
        end = _parse_mmdd(season["to"])
        if start <= end:
            matched = start <= md <= end
        else:
            matched = md >= start or md <= end
        if matched:
            return Decimal(str(season["multiplier"]))
    return Decimal(str(rules.get("default_season_multiplier", 1.0)))


def _is_occupancy_active(booking: dict, now: datetime) -> bool:
    status = booking.get("status")
    if status == "CONFIRMED":
        return True
    if status == "PENDING":
        exp = as_dt(booking.get("expires_at"))
        return exp is not None and exp > now
    return False


def _property_occupancy(store, property_id: str, night: date, now: datetime) -> Decimal:
    rooms = store.where("rooms", property_id=property_id)
    if not rooms:
        return Decimal("0")
    room_ids = {r["room_id"] for r in rooms}
    active = 0
    for booking in store.all("bookings"):
        if booking.get("item_id") not in room_ids:
            continue
        if not _is_occupancy_active(booking, now):
            continue
        if as_date(booking["check_in"]) <= night < as_date(booking["check_out"]):
            active += 1
    return Decimal(active) / Decimal(len(rooms))


def _highest_band(value: Decimal | int, bands: list[dict], min_key: str, out_key: str) -> Decimal:
    best_min = None
    best_out = Decimal("0") if out_key == "discount" else Decimal("1")
    cmp_value = Decimal(value) if not isinstance(value, Decimal) else value
    for band in bands:
        threshold = Decimal(str(band[min_key]))
        if cmp_value >= threshold and (best_min is None or threshold > best_min):
            best_min = threshold
            best_out = Decimal(str(band[out_key]))
    return best_out


def _surge_multiplier(occupancy: Decimal, rules: dict) -> Decimal:
    return _highest_band(
        occupancy, rules.get("occupancy_surge", []), "min_occupancy", "multiplier"
    )


def _los_discount(night_count: int, rules: dict) -> Decimal:
    return _highest_band(
        night_count, rules.get("los_discounts", []), "min_nights", "discount"
    )


def _tier_discount(tier: str, rules: dict) -> Decimal:
    discounts = rules.get("tier_discounts", {})
    if tier not in discounts:
        return Decimal("0")
    return Decimal(str(discounts[tier]))


def _round_stay_total(amount: Decimal) -> float:
    quantized = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return float(quantized)


def price_stay(store, room_id, check_in, check_out, tier, now) -> Quote:
    room = store.get("rooms", room_id)
    if room is None:
        raise ValueError(f"unknown room_id {room_id}")
    check_in, check_out = as_date(check_in), as_date(check_out)
    stay_nights = nights(check_in, check_out)
    if not stay_nights:
        raise ValueError("check_in must be before check_out")

    rules = store.pricing_rules
    base = Decimal(str(room["base_rate"]))
    property_id = room["property_id"]

    nightly_sum = Decimal("0")
    for night in stay_nights:
        season = _season_multiplier(night, rules)
        occupancy = _property_occupancy(store, property_id, night, now)
        surge = _surge_multiplier(occupancy, rules)
        nightly_sum += base * season * surge

    los = _los_discount(len(stay_nights), rules)
    tier_off = _tier_discount(tier, rules)
    stay = nightly_sum * (Decimal("1") - los) * (Decimal("1") - tier_off)

    breakdown = [
        BreakdownStep(step="season"),
        BreakdownStep(step="occupancy_surge"),
        BreakdownStep(step="los_discount"),
        BreakdownStep(step="tier_discount"),
    ]
    return Quote(
        total=_round_stay_total(stay),
        breakdown=breakdown,
        currency=room.get("currency", rules.get("currency", "USD")),
    )
