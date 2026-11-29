from dataclasses import dataclass


@dataclass(frozen=True)
class CutBar:
    id: str
    usable_mm: int
    bars: int
    heat: str
    transverse_waste: float


@dataclass(frozen=True)
class Layout:
    id: str
    pieces_per_bar: tuple[int, ...]
    offcuts_mm: tuple[int, ...]
    bar_count: int
    input_mm: int
    finished_mm: int
    kerf_mm: int
    retained_offcuts_mm: int
    scrap_offcuts_mm: int
    waste_fraction: float


REUSABLE_TAIL_MM = 160
