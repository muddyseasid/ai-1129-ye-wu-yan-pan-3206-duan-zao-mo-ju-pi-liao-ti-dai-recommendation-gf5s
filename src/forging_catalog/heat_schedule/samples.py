from json import loads
from pathlib import Path

DATA = Path(__file__).resolve().parents[3] / 'sample_data' / 'shifts.json'


def shift_cases() -> dict[str, dict]:
    return loads(DATA.read_text(encoding='utf-8'))
