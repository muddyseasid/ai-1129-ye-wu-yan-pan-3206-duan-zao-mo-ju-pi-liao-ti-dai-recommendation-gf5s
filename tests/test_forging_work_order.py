from copy import deepcopy
from csv import DictReader
from io import StringIO
from math import isfinite

from fastapi.testclient import TestClient
import pytest

from forging_catalog.api import app
from forging_catalog.pipeline import cases, execute


@pytest.fixture
def order():
    return deepcopy(cases()['normal'])


def test_clearance_traces_each_rank_to_certificate_and_one_stock_lot(order):
    report = execute(order)
    incoming = {lot['id']: lot for lot in order['inventory']}
    wanted = order['order']['quantity']
    for rank in report['results']:
        stock = incoming[rank['id']]
        z = rank['layout']
        cert = rank['evidence']
        assert rank['heat'] == stock['heat']
        assert cert['pickup_zone'] == stock['lot']
        assert cert['heat_certificate'] == 1
        assert sum(z['pieces_per_bar']) == wanted
        assert z['bar_count'] == len(z['pieces_per_bar']) <= stock['stock'] - stock['reserved']
        assert z['input_mm'] == z['finished_mm'] + z['kerf_mm'] + z['retained_offcuts_mm'] + z['scrap_offcuts_mm']
        assert z['ledger_ok'] and isfinite(rank['score'])


def test_future_revocation_changes_only_later_work_order_snapshot(order):
    earlier = execute(order)
    later = execute(order | {'as_of': '2026-11-29T13:00:00+08:00'})
    assert 'RM-33' in {row['id'] for row in earlier['results']}
    assert 'RM-33' not in {row['id'] for row in later['results']}
    assert '25-P22' in later['stages']['heat_certificates']['rejected']
    assert earlier['results'][0]['id'] == later['results'][0]['id']


def test_original_grade_query_cuts_remnant_substitutions_without_rewriting_certificates(order):
    original = execute(order | {'query': '原牌号 同形状'})
    ordinary = execute(order)
    assert original['stages']['heat_certificates'] == ordinary['stages']['heat_certificates']
    assert all(row['grade'] == 'D2' and not row['evidence']['approval_path'] for row in original['results'])
    assert any(row['evidence']['approval_path'] for row in ordinary['results'])


def test_cannot_fill_a_large_order_by_combining_different_furnace_lots(order):
    order['order']['quantity'] = 20
    result = execute(order)
    assert result['results'] == []
    assert result['decision']['status'] == '需转外采或工艺复核'
    assert result['stages']['cut_yield']['rejected']


def test_csv_repeats_the_same_shortlist_and_does_not_include_late_clearance():
    api = TestClient(app)
    response = api.get('/api/export/normal.csv')
    assert response.status_code == 200
    rows = list(DictReader(StringIO(response.text)))
    expected = api.get('/api/replay/normal').json()
    assert [row['id'] for row in rows] == [row['id'] for row in expected['results']]
    assert 'RM-07' in expected['decision']['rejected']
    assert 'RM-07' not in {row['id'] for row in rows}
    assert all(row['layout'] and row['evidence'] for row in rows)


def test_administration_cannot_sign_unrecognized_stock_shape(order):
    order['order']['form'] = '无规则短料'
    response = TestClient(app).post('/api/run', json=order)
    assert response.status_code == 422
    assert '形' in response.json()['detail']
