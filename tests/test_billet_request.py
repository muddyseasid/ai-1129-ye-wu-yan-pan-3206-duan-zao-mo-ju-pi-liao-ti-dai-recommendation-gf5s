import pytest
from forging_catalog.billet_request.work_order import from_ticket,grade,instant,mm,restrictions
from forging_catalog.billet_request.service import run


BASE = dict(as_of='2026-11-29T10:00:00+08:00',order=dict(id='ZG-18',grade='Ｄ２',form='圆',cross=[6,6],
            unit='cm',length=19.5,quantity=5,tolerance_mm=15,machining_mm=3,saw_kerf_mm=4,
            latest_release='2026-11-29T18:00:00+08:00',critical=False,furnace='F-01'))


def test_unicode_grade_without_losing_alloy_digits():
    assert grade(' Ｃｒ１２ＭｏＶ ') == 'CR12MOV'
    assert grade('Ｈ１３') == 'H13'


def test_millimeter_rounding_conservatively_preserves_machining_allowance():
    assert mm('2.501','cm') == 26
    report = run(BASE,{})['ticket']
    assert report['length_mm'] == 195 and report['purchase_piece_min_mm'] == 201
    assert report['cross_mm'] == [60,60]


def test_nonfinite_or_unknown_dimensions_rejected():
    for raw in ('NaN','inf','-2','尺寸'):
        with pytest.raises(ValueError):
            mm(raw)
    with pytest.raises(ValueError):
        mm(20,'英里')


def test_critical_job_caps_substitution_hops():
    assert from_ticket(BASE).max_steps == 3
    critical = BASE | {'order':BASE['order'] | {'critical':True}}
    assert from_ticket(critical).max_steps == 1


def test_query_original_grade_and_same_form_are_distinct():
    values = restrictions('原牌号，同形状 空运')
    assert not values['allow_substitution'] and values['same_form']
    assert values['unknown'] == ['空运']


def test_ambiguous_timezone_is_not_assumed_to_be_factory_default():
    with pytest.raises(ValueError,match='时区'):
        instant('2026-11-29T10:00:00')
    assert instant(BASE['as_of']) == instant('2026-11-29T02:00:00Z')


def test_fractional_piece_counts_do_not_round_down_to_an_order():
    for volume in (True,5.3):
        with pytest.raises(ValueError,match='整件'):
            from_ticket(BASE | {'order':BASE['order'] | {'quantity':volume}})


def test_out_of_spec_orders_stop_at_input():
    invalid = [{'cross':[6,7]},{'saw_kerf_mm':0},{'machining_mm':20},{'quantity':0}]
    for change in invalid:
        with pytest.raises(ValueError):
            from_ticket(BASE | {'order':BASE['order'] | change})
