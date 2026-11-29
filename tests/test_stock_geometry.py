from math import pi
import pytest
from forging_catalog.stock_geometry.stock_shapes import area,cross_section,find,measured


STOCK = dict(id='L1',heat='H-3',grade='D2',title='西仓余料',shape='圆棒',cross_mm=[80,80],
             length=1200,clamp=30,stock=4,reserved=2,lot='A1-17',ready='2026-11-29T09:00:00+08:00')
ROUND = dict(form='圆棒',cross_mm=[70,70],machining_mm=2,tolerance_mm=12,
             cutoff='2026-11-29T10:00:00+08:00',latest_release='2026-11-29T18:00:00+08:00')
QUERY = {'available_now':False,'same_form':False}
DOCS = {'H-3':{'grade':'D2'}}


def test_area_ratio_uses_actual_cut_section():
    assert cross_section(measured(STOCK),ROUND,False) == pytest.approx(1-(70/80)**2)
    assert area('圆棒',[80,80]) == pi*1600


def test_rectangular_forging_requires_circle_diagonal_and_margin():
    square = ROUND | {'form':'方坯','cross_mm':[55,55]}
    assert cross_section(measured(STOCK),square,False) is None
    enough = measured(STOCK | {'cross_mm':[84,84]})
    assert cross_section(enough,square,False) is not None
    assert cross_section(enough,square,True) is None


def test_huge_cross_section_would_consume_unapproved_machining_time():
    huge = measured(STOCK | {'cross_mm':[100,100]})
    assert cross_section(huge,ROUND,False) is None


def test_physically_available_stock_excludes_reservations_and_clamp():
    choices,denied = find([measured(STOCK)],DOCS,DOCS,ROUND,QUERY)
    assert not denied and (choices[0].available,choices[0].after_clamp_mm)==(2,1170)


def test_future_receipt_is_only_available_before_release():
    later = measured(STOCK | {'ready':'2026-11-29T14:00:00+08:00'})
    assert find([later],DOCS,DOCS,ROUND,QUERY)[0]
    assert not find([later],DOCS,DOCS,ROUND,QUERY | {'available_now':True})[0]


def test_false_round_bar_dimensions_are_quarantined():
    with pytest.raises(ValueError,match='直径'):
        measured(STOCK | {'cross_mm':[80,82]})


def test_same_inventory_identity_can_be_deduplicated_but_not_disputed():
    same = [measured(STOCK),measured(STOCK)]
    assert len(find(same,DOCS,DOCS,ROUND,QUERY)[0])==1
    disputed = [*same,measured(STOCK | {'stock':5})]
    assert find(disputed,DOCS,DOCS,ROUND,QUERY)[0]==[]
    assert '差异' in find(disputed,DOCS,DOCS,ROUND,QUERY)[1]['L1']


def test_certificate_grade_must_equal_stock_grade():
    _,denied = find([measured(STOCK | {'grade':'H13'})],DOCS,DOCS,ROUND,QUERY)
    assert '牌号' in denied['L1']
