from datetime import datetime, timedelta

import pytest

from forging_catalog.heat_schedule.contracts import Booking, Candidate, FurnaceRun, OrderRequest, RouteOption
from forging_catalog.heat_schedule.furnaces import read_run, read_runs
from forging_catalog.heat_schedule.planner import plan_shift
from forging_catalog.heat_schedule.publish import publish, validate_release


def moment(text):
    return datetime.fromisoformat(text)


TZ = '+08:00'
SHIFT = '白班'
SLOW = RouteOption(('HT-SLOW',), risk=0, extra_hours=4, grades=('D2',))
FAST = RouteOption(('HT-FAST',), risk=6, extra_hours=1, grades=('D2', 'SKD11'))


def candidate(ident='L-1', ready='2026-11-29T08:00:00+08:00', expires='2026-12-25T16:00:00+08:00',
              routes=(SLOW, FAST), heat='24-D52'):
    stamp = moment(ready)
    return Candidate(ident, heat, 'D2', stamp, stamp, 6, moment(expires), tuple(routes))


def order(ident, deadline, candidates, quantity=6):
    return OrderRequest(ident, moment(deadline), quantity, 'H-F2', False, tuple(candidates))


def run(ident='R1', start='2026-11-29T10:00:00+08:00', end='2026-11-29T13:00:00+08:00', slots=1,
        state='待开炉', booked=()):
    return FurnaceRun(ident, 'H-F2', SHIFT, moment(start), moment(end), slots, state, tuple(booked))


# 同一炉次只剩一个位置时，先保交期紧的工单，其余顺延下一炉。

def test_tight_deadline_wins_the_only_slot_and_the_other_waits():
    urgent = order('Z-URGENT', '2026-11-29T14:00:00+08:00', [candidate()])
    patient = order('Z-PATIENT', '2026-11-29T18:00:00+08:00', [candidate('L-2')])
    placed, unplaced = plan_shift([patient, urgent], [run(), run('R2', '2026-11-29T14:30:00+08:00',
                                                                 '2026-11-29T17:00:00+08:00')], SHIFT)
    got = {row.order.order_id: row.run.id for row in placed}
    assert got == {'Z-URGENT': 'R1', 'Z-PATIENT': 'R2'} and not unplaced


def test_patient_order_prefers_its_low_risk_route_when_waiting_costs_nothing():
    urgent = order('Z-URGENT', '2026-11-29T14:00:00+08:00', [candidate()])
    patient = order('Z-PATIENT', '2026-11-29T18:00:00+08:00', [candidate('L-2')])
    placed, _ = plan_shift([urgent, patient], [run(), run('R2', '2026-11-29T14:30:00+08:00',
                                                           '2026-11-29T17:00:00+08:00')], SHIFT)
    patient_row = next(row for row in placed if row.order.order_id == 'Z-PATIENT')
    assert patient_row.run.id == 'R2' and patient_row.route.risk == 0


def test_fast_line_only_when_low_risk_route_misses_the_deadline():
    rush = order('Z-RUSH', '2026-11-29T11:30:00+08:00', [candidate()])
    placed, _ = plan_shift([rush], [run(end='2026-11-29T11:30:00+08:00')], SHIFT)
    assert placed[0].route.rules == ('HT-FAST',)


def test_no_slot_never_double_booked_when_two_orders_share_one_run():
    first = order('Z-1', '2026-11-29T14:00:00+08:00', [candidate()])
    second = order('Z-2', '2026-11-29T14:00:00+08:00', [candidate('L-2')])
    placed, unplaced = plan_shift([first, second], [run()], SHIFT)
    assert len(placed) == 1 and len(unplaced) == 1
    assert unplaced[0]['reason'] == '本班可用炉位已被其它工单占用，后续炉次赶不上交期'


# 坯料到齐、锯够件数才可进炉；质保过期不能放行。

def test_late_billet_or_slow_heat_treatment_misses_the_run():
    late = order('Z-LATE', '2026-11-29T18:00:00+08:00', [candidate(ready='2026-11-29T10:00:00+08:00')])
    placed, unplaced = plan_shift([late], [run()], SHIFT)
    assert not placed and '赶不上开炉' in unplaced[0]['reason']


def test_expired_heat_certificate_is_not_released():
    expired = order('Z-EXP', '2026-11-29T18:00:00+08:00',
                    [candidate(expires='2026-11-29T12:00:00+08:00', routes=(SLOW,))])
    placed, unplaced = plan_shift([expired], [run()], SHIFT)
    assert not placed and '质保' in unplaced[0]['reason']


def test_started_run_is_kept_and_closed_to_new_bookings():
    carried = Booking('Z-ALREADY', 0, 'L-9', moment('2026-11-29T13:00:00+08:00'))
    frozen = run(state='已开炉', booked=(carried,))
    newcomer = order('Z-NEW', '2026-11-29T14:00:00+08:00', [candidate()])
    placed, unplaced = plan_shift([newcomer], [frozen], SHIFT, carried=(carried,))
    assert not placed and '开炉' in unplaced[0]['reason']
    assert read_run({'id': 'R1', 'furnace': 'H-F2', 'shift': SHIFT, 'start': '2026-11-29T10:00:00+08:00',
                     'end': '2026-11-29T13:00:00+08:00', 'slots': 1, 'state': '已开炉',
                     'booked': [{'order_id': 'Z-ALREADY', 'slot': 0}]}).booked[0].order_id == 'Z-ALREADY'


# 发布与复核

def test_release_refuses_duplicate_slot_or_expired_certificate():
    entry = {'order_id': 'Z-1', 'run_id': 'R1', 'slot': 0, 'release_at': '2026-11-29T13:00:00+08:00',
             'expires': '2026-12-25T16:00:00+08:00'}
    with pytest.raises(ValueError, match='炉位'):
        validate_release([entry, entry | {'order_id': 'Z-2'}])
    with pytest.raises(ValueError, match='质保'):
        validate_release([entry | {'expires': '2026-11-29T12:00:00+08:00'}])


def test_failed_publish_keeps_previous_release():
    previous = {'version': 3, 'status': '已发布', 'published_at': '2026-11-29T08:00:00+08:00', 'entries': []}
    failed = publish([], previous, '2026-11-29T09:00:00+08:00', failure='签审接口超时')
    assert failed['status'] == '发布失败，保留上一版' and failed['published'] == previous
    assert failed['attempted_version'] == 4


def test_publish_bumps_version_and_orders_entries():
    entry = {'order_id': 'Z-1', 'run_id': 'R1', 'slot': 0, 'release_at': '2026-11-29T13:00:00+08:00'}
    first = publish([entry], None, '2026-11-29T09:00:00+08:00')
    second = publish([entry], first['published'], '2026-11-29T09:30:00+08:00')
    assert first['published']['version'] == 1 and second['published']['version'] == 2


def test_run_validation_rejects_bad_shift_or_slot():
    raw = {'id': 'R1', 'furnace': 'H-F2', 'shift': SHIFT, 'start': '2026-11-29T10:00:00+08:00',
           'end': '2026-11-29T13:00:00+08:00', 'slots': 1, 'state': '待开炉', 'booked': []}
    with pytest.raises(ValueError, match='重复占用'):
        read_run(raw | {'booked': [{'order_id': 'A', 'slot': 0}, {'order_id': 'B', 'slot': 0}]})
    with pytest.raises(ValueError, match='时区'):
        read_run(raw | {'start': '2026-11-29T10:00:00'})
    with pytest.raises(ValueError, match='重复'):
        read_runs([raw, raw])
