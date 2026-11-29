import json

import pytest

from forging_catalog.heat_schedule.samples import shift_cases
from forging_catalog.heat_schedule.service import build_shift


def test_day_shift_publishes_release_and_records_every_order():
    outcome = build_shift(shift_cases()['day'])
    assert outcome['release']['status'] == '已发布'
    assert outcome['release']['published']['version'] == 8
    scheduled = {row['order_id']: row for row in outcome['assignments']}
    assert set(scheduled) == {order['order']['id'] for order in shift_cases()['day']['orders']}
    for row in outcome['assignments']:
        if row['scheduled']:
            assert row['run_id'] and row['slot'] is not None
        else:
            assert row['reason']


def test_tight_order_takes_the_only_slot_and_the_patient_order_waits():
    outcome = build_shift(shift_cases()['day'])
    runs = {row['order_id']: row['run_id'] for row in outcome['assignments'] if row['scheduled']}
    assert runs['ZF-MJ-1129-027'] == 'H-F2-B-01'
    assert runs['ZF-MJ-1129-026'] == 'H-F2-B-02'
    waiting = next(row for row in outcome['assignments'] if row['order_id'] == 'ZF-MJ-1129-026')
    assert waiting['deferred'] and waiting['defer_note']['reason'] == '前一炉次炉位已满，顺延至下一炉'


def test_fast_line_is_chosen_only_when_low_risk_route_cannot_make_the_run():
    outcome = build_shift(shift_cases()['day'])
    fast = next(row for row in outcome['assignments'] if row['order_id'] == 'ZF-MJ-1129-028')
    assert fast['route_switched'] and fast['route_rules'] == ['HT-099']
    assert fast['route_change']['from_risk'] > 0 and fast['route_change']['to_risk'] > fast['route_change']['from_risk']
    assert '快线' in fast['route_change']['reason']


def test_unplaced_reasons_separate_deadline_certificate_and_capacity():
    outcome = build_shift(shift_cases()['day'])
    reasons = {row['order_id']: row['reason'] for row in outcome['assignments'] if not row['scheduled']}
    assert '晚于交期' in reasons['ZF-MJ-1129-029']
    assert '无可用坯料' in reasons['ZF-MJ-1129-030']
    assert '炉位' in reasons['ZF-MJ-1129-031']


def test_started_furnace_run_is_carried_and_keeps_its_bookings():
    outcome = build_shift(shift_cases()['day'])
    first = next(row for row in outcome['runs'] if row['run_id'] == 'H-F2-B-00')
    assert first['state'] == '已开炉' and first['slots'][0]['order_id'] == 'ZF-MJ-1128-019'
    assert first['slots'][0]['state'] == '已开炉'
    released = outcome['release']['published']['entries']
    carried = next(entry for entry in released if entry['order_id'] == 'ZF-MJ-1128-019')
    assert carried['carried'] and carried['run_id'] == 'H-F2-B-00'


def test_no_furnace_slot_is_booked_twice_across_orders():
    outcome = build_shift(shift_cases()['day'])
    seen = set()
    for row in outcome['assignments']:
        if row['scheduled']:
            assert (row['run_id'], row['slot']) not in seen
            seen.add((row['run_id'], row['slot']))


def test_failed_publish_keeps_previous_release_document():
    outcome = build_shift(shift_cases()['failed'])
    assert outcome['release']['status'] == '发布失败，保留上一版'
    assert outcome['release']['published']['version'] == 7
    assert '超时' in outcome['release']['message']


def test_release_csv_lists_scheduled_orders_and_unplaced_reasons():
    from forging_catalog.exports import shift_release_csv
    text = shift_release_csv(build_shift(shift_cases()['day']))
    lines = text.splitlines()
    assert lines[0].startswith('order_id,run_id,shift,slot')
    body = '\n'.join(lines[1:])
    assert 'ZF-MJ-1129-027,H-F2-B-01' in body
    assert 'ZF-MJ-1129-030' in body and '本班炉次放行晚于交期' in body


def test_shift_rejects_duplicate_order_ids_or_missing_shift():
    raw = json.loads(json.dumps(shift_cases()['night']))
    raw['orders'].append(raw['orders'][0])
    with pytest.raises(ValueError, match='重复工单号'):
        build_shift(raw)
    with pytest.raises(ValueError, match='班次'):
        build_shift(raw | {'shift': ' '})
