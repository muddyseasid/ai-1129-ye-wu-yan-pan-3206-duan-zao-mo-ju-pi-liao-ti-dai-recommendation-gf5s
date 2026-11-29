from dataclasses import dataclass
from datetime import datetime
from math import isfinite


@dataclass(frozen=True)
class Certificate:
    heat: str
    version: int
    grade: str
    status: str
    announced: datetime
    expires: datetime
    hardness: float
    carbon_pct: float
    ultrasonic: str
    lab: str

    @property
    def plausible(self):
        return isfinite(self.hardness) and isfinite(self.carbon_pct) and 100 <= self.hardness <= 700 and 0 < self.carbon_pct <= 2.3


STATES = {'可用','撤销','补检待定'}
