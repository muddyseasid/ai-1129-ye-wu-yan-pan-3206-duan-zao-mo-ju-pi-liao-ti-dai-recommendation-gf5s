from dataclasses import dataclass
from datetime import datetime


def _order_key(entry):
    return (entry['order_id'], entry.get('candidate_id', ''), entry['run_id'], entry['slot'])


def _check_entry(entry):
    if not entry['order_id'] or not entry['run_id']:
        raise ValueError('放行单条目须同时列明工单与炉次')
    if 'release_at' not in entry:
        raise ValueError('放行单条目须列明放行时刻')


def validate_release(entries):
    """放行单发布前复核：炉位唯一、工单唯一、质保覆盖放行。"""
    seen_slots, seen_orders = set(), set()
    for entry in entries:
        _check_entry(entry)
        slot = (entry['run_id'], entry['slot'])
        if slot in seen_slots:
            raise ValueError(f"同一炉位被重复占用：{entry['run_id']} 第 {entry['slot']} 位")
        seen_slots.add(slot)
        if entry['order_id'] in seen_orders:
            raise ValueError(f"同一工单在放行单中出现多次：{entry['order_id']}")
        seen_orders.add(entry['order_id'])
        expires = entry.get('expires')
        if expires and datetime.fromisoformat(expires) < datetime.fromisoformat(entry['release_at']):
            raise ValueError(f"炉批质保已过期，不能放行：{entry['order_id']}")
    return tuple(sorted(entries, key=_order_key))


@dataclass(frozen=True)
class Release:
    version: int
    published_at: str
    status: str
    entries: tuple[dict, ...]
    message: str = ''


def publish(entries, previous=None, as_of=None, failure=None):
    """发布新版放行单；失败时保留上一版并返回原因。"""
    version = (previous or {}).get('version', 0) + 1
    if as_of is None:
        stamp = datetime.now().astimezone().isoformat()
    else:
        stamp = as_of.isoformat() if isinstance(as_of, datetime) else datetime.fromisoformat(as_of).isoformat()
    if failure:
        kept = previous or {}
        return {'status': '发布失败，保留上一版', 'published': kept,
                'attempted_version': version, 'published_at': stamp,
                'message': str(failure), 'entries': list(entries)}
    try:
        ordered = validate_release(entries)
    except ValueError as exc:
        kept = previous or {}
        return {'status': '发布失败，保留上一版', 'published': kept,
                'attempted_version': version, 'published_at': stamp,
                'message': str(exc), 'entries': list(entries)}
    document = {'version': version, 'published_at': stamp, 'status': '已发布',
                'entries': [dict(entry) for entry in ordered]}
    return {'status': '已发布', 'published': document, 'attempted_version': version,
            'published_at': stamp, 'message': '', 'entries': list(ordered)}
