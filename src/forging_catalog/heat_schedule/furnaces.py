from datetime import datetime

from .contracts import Booking, FurnaceRun, RUN_STATES


def _instant(value, label):
    try:
        stamp = datetime.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f'{label}需要带时区的 ISO-8601 时间') from exc
    if stamp.utcoffset() is None:
        raise ValueError(f'{label}必须含时区')
    return stamp


def read_run(raw):
    ident = str(raw['id']).strip()
    furnace = str(raw['furnace']).strip()
    shift = str(raw['shift']).strip()
    start = _instant(raw['start'], '炉次开炉时刻')
    end = _instant(raw['end'], '炉次放行时刻')
    slots = int(raw['slots'])
    state = raw['state']
    if not ident or not furnace or not shift:
        raise ValueError('炉次、炉台和班次须保留可追溯编号')
    if start >= end:
        raise ValueError('炉次开炉时刻必须早于放行时刻')
    if not 1 <= slots <= 12:
        raise ValueError('单炉炉位数量须为 1–12')
    if state not in RUN_STATES:
        raise ValueError('炉次状态无效')
    booked, used = [], set()
    for position, row in enumerate(raw.get('booked', ())):
        order_id = str(row['order_id']).strip()
        slot = int(row['slot'])
        if not order_id:
            raise ValueError('已占炉位须注明工单')
        if not 0 <= slot < slots:
            raise ValueError('炉位排位超出炉次容量')
        if slot in used:
            raise ValueError('同一炉位不得重复占用')
        used.add(slot)
        release = row.get('release_at')
        booked.append(Booking(order_id, slot, str(row.get('candidate_id', '')),
                              _instant(release, '已占炉位放行时刻') if release else None))
    return FurnaceRun(ident, furnace, shift, start, end, slots, state, tuple(booked))


def read_runs(rows):
    runs, seen = [], set()
    for position, raw in enumerate(rows):
        run = read_run(raw)
        if run.id in seen:
            raise ValueError(f'炉次编号重复：{run.id}')
        seen.add(run.id)
        runs.append(run)
    runs.sort(key=lambda run: (run.shift, run.start, run.id))
    return tuple(runs)


def runs_of_shift(runs, shift):
    return tuple(run for run in runs if run.shift == shift)
