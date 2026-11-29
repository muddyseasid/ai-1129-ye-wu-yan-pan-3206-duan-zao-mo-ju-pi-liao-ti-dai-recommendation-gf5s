from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Link:
    original: str
    alternate: str
    rating: int
    approval: str
    valid_from: datetime
    valid_until: datetime
    furnace: str
    critical_allowed: bool
    added_hours: int


@dataclass(frozen=True)
class Route:
    grades: tuple[str, ...]
    rules: tuple[str, ...]
    risk: int
    extra_hours: int


MAX_RISK_POINTS = 18
