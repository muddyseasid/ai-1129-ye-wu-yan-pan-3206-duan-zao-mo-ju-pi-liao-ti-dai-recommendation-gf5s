from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Reasons:
    near_net_shape: float
    grade_risk: float
    furnace_hours: float
    retrieval_cost: float
    usable_tail: float

    @property
    def score(self):
        return self.near_net_shape+self.grade_risk+self.furnace_hours+self.retrieval_cost+self.usable_tail


@dataclass(frozen=True)
class Recommendation:
    id: str
    title: str
    furnace: str
    grade: str
    heat: str
    clearance: str
    readiness: str
    details: Reasons
    layout: dict
    evidence: dict
