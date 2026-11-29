from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Remnant:
    id: str
    heat: str
    grade: str
    title: str
    shape: str
    transverse: tuple[int, int]
    length: int
    clamp: int
    stock: int
    reserved: int
    lot: str
    ready: datetime


@dataclass(frozen=True)
class StockChoice:
    id: str
    heat: str
    title: str
    after_clamp_mm: int
    available: int
    transverse_waste: float
    slot: str
    ready: str
    grade: str
