from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class RouteOption:
    rules: tuple[str, ...]
    risk: int
    extra_hours: int
    grades: tuple[str, ...] = ()


@dataclass(frozen=True)
class Candidate:
    id: str
    heat: str
    grade: str
    arrived_at: datetime
    cut_ready_at: datetime
    pieces: int
    expires: datetime
    routes: tuple[RouteOption, ...]


@dataclass(frozen=True)
class OrderRequest:
    order_id: str
    deadline: datetime
    quantity: int
    furnace: str
    critical: bool
    candidates: tuple[Candidate, ...]
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class Booking:
    order_id: str
    slot: int
    candidate_id: str = ''
    release_at: datetime | None = None


@dataclass(frozen=True)
class FurnaceRun:
    id: str
    furnace: str
    shift: str
    start: datetime
    end: datetime
    slots: int
    state: str
    booked: tuple[Booking, ...] = ()


RUN_STATES = {'待开炉', '已开炉', '已结束'}
OPEN_STATE = '待开炉'
