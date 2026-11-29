from copy import deepcopy
from datetime import datetime

from ..pipeline import cases, execute
from .contracts import Candidate, OrderRequest, RouteOption
from .furnaces import read_runs
from .planner import deferral, plan_shift, route_switch
from .publish import publish

# 只在排程证据里需要的阶段
EVIDENCE_STAGES = ('heat_certificates', 'grade_paths', 'stock_geometry', 'cut_yield')


def _instant(value):
    return datetime.fromisoformat(value)


def resolve_order(order_case):
    """工单可用 base 引用内置样例，再叠加 order/查询等覆盖字段。"""
    if not isinstance(order_case, dict):
        raise ValueError('工单须为与样例同形的 JSON 对象')
    base_key = order_case.get('base')
    if base_key is None:
        return order_case
    samples = cases()
    if base_key not in samples:
        raise KeyError(f'内置样例不存在：{base_key}')
    merged = deepcopy(samples[base_key])
    keep = order_case.get('include_inventory')
    patches = order_case.get('inventory_overrides', ())
    for key, value in order_case.items():
        if key in ('base', 'include_inventory', 'inventory_overrides'):
            continue
        if key == 'order' and isinstance(value, dict):
            merged['order'] = {**merged.get('order', {}), **value}
        else:
            merged[key] = deepcopy(value)
    if keep is not None:
        if not isinstance(keep, list):
            raise ValueError('include_inventory 须为库存号列表')
        merged['inventory'] = [row for row in merged.get('inventory', ()) if row['id'] in set(keep)]
    if patches:
        if not isinstance(patches, list):
            raise ValueError('inventory_overrides 须为库存补丁列表')
        for patch in patches:
            target = next((row for row in merged.get('inventory', ()) if row['id'] == patch.get('id')), None)
            if target is None:
                raise ValueError(f"库存补丁指向不存在的余料：{patch.get('id')}")
            target.update({key: value for key, value in patch.items() if key != 'id'})
    return merged


def _routes(heat, stages):
    """把某一炉批的可选路线展开；原牌号路线风险为零，替代路线按风险升序。"""
    paths = stages['grade_paths']
    options = []
    for row in paths.get('route_options', {}).get(heat, ()):
        options.append(RouteOption(tuple(row['rules']), row['risk'], row['extra_hours'], tuple(row['grades'])))
    default = paths['paths'].get(heat)
    if default is not None:
        route = RouteOption(tuple(default['rules']), default['risk'], default['extra_hours'],
                            tuple(default['grades']))
        if all(route.rules != known.rules for known in options):
            options.append(route)
    options.sort(key=lambda route: (route.risk, route.extra_hours, route.rules))
    return tuple(options)


def _candidates(order_case, report):
    stages = report['stages']
    ticket = stages['billet_request']['ticket']
    eligible = {row['id']: row for row in stages['stock_geometry']['eligible']}
    store = {row['id']: row for row in order_case['inventory']}
    certificates = stages['heat_certificates']['accepted']
    quantity = ticket['quantity']
    rows = []
    for layout in stages['cut_yield']['layouts']:
        ident = layout['id']
        physical, choice = store.get(ident), eligible.get(ident)
        proof = certificates.get(physical['heat']) if physical else None
        if physical is None or choice is None or proof is None:
            continue
        pieces = sum(layout['pieces_per_bar'])
        # 坯料必须到齐且锯够件数才可进炉。
        if pieces < quantity:
            continue
        arrived = max(_instant(ticket['cutoff']), _instant(choice['ready']))
        rows.append(Candidate(ident, physical['heat'], physical['grade'], arrived, arrived,
                              pieces, _instant(proof['expires']), _routes(physical['heat'], stages)))
    return tuple(rows)


def _notes(report):
    notes = []
    for stage in EVIDENCE_STAGES:
        for reason in report['stages'][stage].get('rejected', {}).values():
            if reason and reason not in notes:
                notes.append(reason)
    return tuple(notes)


def _request(order_id, order_case, report, furnace):
    ticket = report['stages']['billet_request']['ticket']
    return OrderRequest(order_id, _instant(ticket['latest_release']), ticket['quantity'],
                        furnace or ticket['furnace'], bool(ticket['critical']),
                        _candidates(order_case, report), _notes(report))


def _entry(placement, shift, shift_runs, placed):
    switch = route_switch(placement, shift_runs)
    deferred = deferral(placement, shift_runs, placed)
    return {'order_id': placement.order.order_id, 'candidate_id': placement.candidate.id,
            'heat': placement.candidate.heat, 'grade': placement.candidate.grade,
            'furnace': placement.run.furnace, 'run_id': placement.run.id, 'shift': shift,
            'slot': placement.slot, 'route_rules': list(placement.route.rules),
            'route_risk': placement.route.risk, 'route_grades': list(placement.route.grades),
            'readiness': placement.readiness.isoformat(),
            'release_at': placement.release_at.isoformat(),
            'expires': placement.candidate.expires.isoformat(), 'carried': False,
            'route_switched': switch is not None, 'route_change': switch,
            'deferred': deferred is not None, 'defer_note': deferred}


def _carried_entry(booking, run, shift):
    return {'order_id': booking.order_id, 'candidate_id': booking.candidate_id,
            'heat': '', 'grade': '', 'furnace': run.furnace, 'run_id': run.id, 'shift': shift,
            'slot': booking.slot, 'route_rules': [], 'route_risk': 0, 'route_grades': [],
            'readiness': '', 'release_at': booking.release_at.isoformat() if booking.release_at else '',
            'expires': '', 'carried': True, 'route_switched': False, 'route_change': None,
            'deferred': False, 'defer_note': None}


def _run_view(run, placed):
    fixed = {booking.slot: booking for booking in run.booked}
    scheduled = {row.slot: row for row in placed if row.run.id == run.id}
    slots = []
    for slot in range(run.slots):
        if slot in fixed:
            booking = fixed[slot]
            slots.append({'slot': slot, 'order_id': booking.order_id,
                          'candidate_id': booking.candidate_id,
                          'state': '已开炉' if run.state != '待开炉' else '已占',
                          'release_at': booking.release_at.isoformat() if booking.release_at else ''})
        elif slot in scheduled:
            row = scheduled[slot]
            slots.append({'slot': slot, 'order_id': row.order.order_id,
                          'candidate_id': row.candidate.id, 'state': '新排入',
                          'release_at': row.release_at.isoformat()})
        else:
            slots.append({'slot': slot, 'order_id': None, 'candidate_id': '',
                          'state': '空位', 'release_at': ''})
    return {'run_id': run.id, 'furnace': run.furnace, 'shift': run.shift,
            'start': run.start.isoformat(), 'end': run.end.isoformat(),
            'state': run.state, 'slots': slots}


def build_shift(raw):
    """按班次把同班工单排进炉次，输出放行单、未排原因与可查的逐单落位。"""
    if not isinstance(raw.get('shift'), str) or not raw['shift'].strip():
        raise ValueError('排程须注明班次')
    shift = raw['shift'].strip()
    orders = raw.get('orders')
    if not isinstance(orders, list) or not 1 <= len(orders) <= 20:
        raise ValueError('同一张排程须提交 1–20 张同班工单')
    runs = read_runs(raw.get('furnace_runs', ()))
    shift_runs = tuple(run for run in runs if run.shift == shift)
    if not shift_runs:
        raise ValueError('本班没有可用的炉次')
    carried = tuple((booking, run) for run in shift_runs if run.state != '待开炉' for booking in run.booked)
    carried_ids = {booking.order_id for booking, _ in carried}

    requests, replays, seen = [], {}, set()
    resolved = []
    for position, order_case in enumerate(orders):
        full = resolve_order(order_case)
        order_id = str(full.get('order', {}).get('id', '')).strip() or f'工单-{position + 1}'
        if order_id in seen:
            raise ValueError(f'同一班出现重复工单号：{order_id}')
        seen.add(order_id)
        resolved.append((order_id, full))
    for order_id, full in resolved:
        report = execute(full)
        replays[order_id] = report
        if order_id not in carried_ids:
            requests.append(_request(order_id, full, report, full.get('furnace', '')))

    placed, unplaced = plan_shift(requests, runs, shift, tuple(booking for booking, _ in carried))
    entries = [_carried_entry(booking, run, shift) for booking, run in carried]
    entries += [_entry(row, shift, shift_runs, placed) for row in placed]
    outcome = publish(entries, raw.get('previous_release'), raw.get('as_of'), raw.get('publish_failure'))

    assignments = {}
    by_order = {entry['order_id']: entry for entry in entries}
    for row in placed:
        entry = by_order[row.order.order_id]
        assignments[row.order.order_id] = {
            'order_id': row.order.order_id, 'scheduled': True, 'run_id': row.run.id,
            'slot': row.slot, 'candidate_id': row.candidate.id, 'heat': row.candidate.heat,
            'release_at': row.release_at.isoformat(), 'shift': shift,
            'route_rules': list(row.route.rules),
            'route_switched': entry['route_switched'], 'deferred': entry['deferred'],
            'route_change': entry['route_change'], 'defer_note': entry['defer_note']}
    for booking, run in carried:
        assignments[booking.order_id] = {
            'order_id': booking.order_id, 'scheduled': True, 'carried': True,
            'run_id': run.id, 'slot': booking.slot, 'candidate_id': booking.candidate_id,
            'heat': '', 'release_at': booking.release_at.isoformat() if booking.release_at else '',
            'shift': shift, 'route_rules': [], 'route_switched': False, 'deferred': False,
            'route_change': None, 'defer_note': None}
    for order in requests:
        assignments.setdefault(order.order_id, {'order_id': order.order_id, 'scheduled': False,
                                                 'run_id': None, 'slot': None, 'shift': shift})
    for row in unplaced:
        assignments[row['order_id']]['reason'] = row['reason']
        assignments[row['order_id']]['stage_status'] = replays[row['order_id']]['decision'].get('status')

    summary = {'orders': len(replays), 'placed': len(placed), 'unplaced': len(unplaced),
               'carried': len(carried),
               'route_switched': sum(1 for entry in entries if entry['route_switched']),
               'deferred': sum(1 for entry in entries if entry['deferred'])}
    return {'shift': shift, 'runs': [_run_view(run, placed) for run in shift_runs],
            'summary': summary, 'release': outcome,
            'assignments': [assignments[order_id] for order_id in replays],
            'unplaced': unplaced,
            'rejections_by_order': {order_id: report['decision'].get('rejections_by_stage', {})
                                    for order_id, report in replays.items()}}


def run(case, prior):
    return build_shift(case)
