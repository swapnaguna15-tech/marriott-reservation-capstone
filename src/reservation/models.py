"""Public request models. Signatures follow docs/INTERFACE.md."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass
class StayRequest:
    location: str
    check_in: date
    check_out: date
    guests: int
    guest_id: str
