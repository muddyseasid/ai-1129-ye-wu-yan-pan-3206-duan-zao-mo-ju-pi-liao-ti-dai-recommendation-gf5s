from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta

from .contracts import Candidate, OrderRequest, RouteOption
from .contracts import OPEN_STATE

# 决策口径，按优先级：
# 1) 本班准时放行的工单数最多；
# 2) 替代链累计风险最小（能等下一炉走低风险路线，就不挤占别单唯一的炉位）；
# 3) 替代热处理附加时长与放行时刻最早；
# 4) 单号与排位固定次序，同一输入重放结果一致。
NODE_BUDGET = 200_000


@dataclass(frozen=True)
class Plan:
    order: OrderRequest
    candidate: Candidate
    route: RouteOption
    run: object
    readiness: datetime


@dataclass(frozen=True)
class Placement:
    order: OrderRequest
    candidate: Candidate
    route: RouteOption
    run: object
    slot: int
    readiness: datetime

    @property
    def release_at(self):
        return self.run.end


def free_slots(run):
    taken = {booking.slot for booking in run.booked}
    return [index for index in range(run.slots) if index not in taken]


def readiness_of(candidate, route):
    return candidate.cut_ready_at + timedelta(hours=route.extra_hours)


def feasibility(candidate, route, run, order):
    """坯料到齐、锯够件数、替代热处理与质保都覆盖放行才可进炉。"""
    if run.state != OPEN_STATE:
        return None, '炉次已开炉，不接受新排程'
    if run.furnace != order.furnace:
        return None, '炉台与工单指定炉区不一致'
    readiness = readiness_of(candidate, route)
    if readiness > run.start:
        return None, '坯料到齐、锯切或替代热处理赶不上开炉'
    if run.end > order.deadline:
        return None, '炉次放行晚于交期'
    if candidate.expires < run.end:
        return None, '炉批质保不能覆盖放行'
    return readiness, ''


def candidate_plans(order, runs):
    plans, seen = [], set()
    for candidate in order.candidates:
        if not candidate.routes:
            continue
        for run in runs:
            for route in candidate.routes:
                readiness, _ = feasibility(candidate, route, run, order)
                if readiness is None:
                    continue
                fingerprint = (candidate.id, route.rules, run.id)
                if fingerprint in seen:
                    continue
                seen.add(fingerprint)
                plans.append(Plan(order, candidate, route, run, readiness))
    plans.sort(key=lambda plan: (plan.run.start, plan.route.risk, plan.route.extra_hours,
                                 plan.candidate.id, plan.route.rules))
    return plans


def _solution_key(solution):
    placed = len(solution)
    risk = sum(plan.route.risk for plan in solution)
    extra = sum(plan.route.extra_hours for plan in solution)
    urgency = tuple(sorted(plan.order.deadline.timestamp() for plan in solution))
    ends = sum(plan.run.end.timestamp() for plan in solution)
    signature = tuple(sorted((plan.order.order_id, plan.candidate.id, plan.run.id) for plan in solution))
    return (-placed, risk, extra, urgency, ends, signature)


def _search(order_plans, capacity):
    sequences = [plans for plans in order_plans.values() if plans]
    sequence = sorted(sequences,
                      key=lambda plans: (len(plans), plans[0].order.deadline, plans[0].order.order_id))
    state = {'best': (), 'key': None, 'nodes': NODE_BUDGET}

    def walk(index, remaining, used_stock, chosen):
        state['nodes'] -= 1
        if state['nodes'] < 0:
            return
        if state['key'] is not None and len(chosen) + (len(sequence) - index) < -state['key'][0]:
            return
        if index == len(sequence):
            key = _solution_key(chosen)
            if state['key'] is None or key < state['key']:
                state['best'], state['key'] = tuple(chosen), key
            return
        walk(index + 1, remaining, used_stock, chosen)
        for plan in sequence[index]:
            if plan.candidate.id in used_stock or remaining.get(plan.run.id, 0) <= 0:
                continue
            remaining[plan.run.id] -= 1
            used_stock.add(plan.candidate.id)
            chosen.append(plan)
            walk(index + 1, remaining, used_stock, chosen)
            chosen.pop()
            used_stock.remove(plan.candidate.id)
            remaining[plan.run.id] += 1

    walk(0, dict(capacity), set(), [])
    return list(state['best'])


def _assign_slots(chosen, runs):
    by_run = defaultdict(list)
    for plan in chosen:
        by_run[plan.run.id].append(plan)
    index = {run.id: run for run in runs}
    placed = []
    for run_id, plans in by_run.items():
        run = index[run_id]
        plans.sort(key=lambda plan: (plan.order.deadline, plan.order.order_id))
        for plan, slot in zip(plans, free_slots(run)):
            placed.append(Placement(plan.order, plan.candidate, plan.route, run, slot, plan.readiness))
    placed.sort(key=lambda row: (row.run.start, row.run.id, row.slot))
    return placed


def _baseline(candidate):
    return min(candidate.routes, key=lambda route: (route.risk, route.extra_hours, route.rules))


def route_switch(placement, shift_runs):
    """判断是否为了赶交期走了风险更高、耗时更短的快线。"""
    if not placement.candidate.routes:
        return None
    baseline = _baseline(placement.candidate)
    if placement.route.rules == baseline.rules:
        return None
    low_risk_reachable = any(feasibility(placement.candidate, baseline, run, placement.order)[0] is not None
                             for run in shift_runs)
    reason = '低风险路线赶不上交期，改走快线' if low_risk_reachable else '低风险路线赶不上本班炉次，改走快线'
    return {'from_rules': list(baseline.rules), 'from_risk': baseline.risk,
            'from_extra_hours': baseline.extra_hours, 'to_rules': list(placement.route.rules),
            'to_risk': placement.route.risk, 'to_extra_hours': placement.route.extra_hours,
            'reason': reason}


def _slot_taken(run, placed):
    fixed = {booking.slot for booking in run.booked}
    scheduled = {row.slot for row in placed if row.run.id == run.id}
    return fixed | scheduled


def deferral(placement, shift_runs, placed):
    """低风险路线本可进更早炉次，但该炉位已被别单占用，只能顺延下一炉。"""
    if not placement.candidate.routes:
        return None
    baseline = _baseline(placement.candidate)
    for run in sorted(shift_runs, key=lambda row: row.start):
        if run.start >= placement.run.start:
            continue
        if feasibility(placement.candidate, baseline, run, placement.order)[0] is None:
            continue
        if len(_slot_taken(run, placed)) >= run.slots:
            return {'earlier_run_id': run.id, 'reason': '前一炉次炉位已满，顺延至下一炉'}
        return None
    return None


def diagnose(order, shift_runs, all_runs):
    """本班没有落位时，写清是无法进炉还是本班无炉可进。"""
    if not order.candidates:
        detail = '；'.join(dict.fromkeys(order.notes)) if order.notes else '库存、排样或质保未通过'
        return '无可用坯料：' + detail
    open_runs = [run for run in shift_runs if run.state == OPEN_STATE]
    if not open_runs:
        return '本班炉次均已开炉，不再接受新排程'
    flags = set()
    for candidate in order.candidates:
        if not candidate.routes:
            flags.add('no_route')
            continue
        for route in candidate.routes:
            for run in open_runs:
                if run.furnace != order.furnace:
                    flags.add('furnace')
                    continue
                if readiness_of(candidate, route) > run.start:
                    flags.add('not_ready')
                if candidate.expires < run.end:
                    flags.add('cert_expired')
                if run.end > order.deadline:
                    flags.add('late')
                if (readiness_of(candidate, route) <= run.start and candidate.expires >= run.end
                        and run.end <= order.deadline):
                    flags.add('capacity')
    for key, text in (('cert_expired', '炉批质保过期，不能放行'),
                      ('not_ready', '坯料到齐、锯切或替代热处理赶不上开炉'),
                      ('late', '本班炉次放行晚于交期'),
                      ('furnace', '本班炉台与工单炉区不一致'),
                      ('no_route', '无生效替代路径')):
        if key in flags:
            return text
    return '本班炉位已满'


def _later_run_feasible(order, shift_run_ids, all_runs, shift_start):
    """本班之外、开炉时刻不早于本班的后续炉次是否还能接这单。"""
    for candidate in order.candidates:
        for route in candidate.routes:
            for run in all_runs:
                if run.id in shift_run_ids or run.start < shift_start:
                    continue
                if feasibility(candidate, route, run, order)[0] is not None:
                    return run
    return None


def plan_shift(orders, all_runs, shift, carried=()):
    """为同一班全部工单生成放行放置与未排原因。"""
    carried_ids = {booking.order_id for booking in carried}
    shift_runs = tuple(run for run in all_runs if run.shift == shift)
    open_runs = tuple(run for run in shift_runs if run.state == OPEN_STATE)
    pending = [order for order in orders if order.order_id not in carried_ids]
    order_plans = {order.order_id: candidate_plans(order, open_runs) for order in pending}
    chosen = _search(order_plans, {run.id: len(free_slots(run)) for run in open_runs})
    placed = _assign_slots(chosen, open_runs)
    placed_ids = {row.order.order_id for row in placed}
    shift_ids = {run.id for run in shift_runs}
    shift_start = min((run.start for run in shift_runs), default=None)
    unplaced = []
    for order in pending:
        if order.order_id in placed_ids:
            continue
        if order_plans.get(order.order_id):
            later = _later_run_feasible(order, shift_ids, all_runs, shift_start)
            reason = '本班可用炉位已被其它工单占用，需等下一炉' if later else \
                '本班可用炉位已被其它工单占用，后续炉次赶不上交期'
        else:
            reason = diagnose(order, shift_runs, all_runs)
        unplaced.append({'order_id': order.order_id, 'reason': reason})
    return placed, unplaced
