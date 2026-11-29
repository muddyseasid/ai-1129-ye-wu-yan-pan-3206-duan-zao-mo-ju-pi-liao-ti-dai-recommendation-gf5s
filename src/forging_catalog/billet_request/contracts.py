from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class BilletOrder:
    id: str
    grade: str
    form: str
    cross_mm: tuple[int, int]
    length_mm: int
    quantity: int
    tolerance_mm: int
    machining_mm: int
    saw_kerf_mm: int
    max_steps: int
    cutoff: datetime
    latest_release: datetime
    critical: bool
    furnace: str


FORM_LABELS = {'圆': '圆棒', '棒料': '圆棒', '方': '方坯', '矩形': '方坯'}
AVAILABLE_FORMS = {'圆棒', '方坯'}
