import pytest
from forging_catalog.forge_pick.release_rank import rank,score


STOCK = dict(id='L',heat='H-1',grade='D2',title='材料 A',ready='2026-11-29T10:00:00+08:00',slot='W8')
PLAN = dict(id='L',waste_fraction=.16,ledger_ok=True,input_mm=770,bar_count=2,retained_offcuts_mm=170)
PATH = dict(risk=0,extra_hours=0,rules=[],grades=['D2'])
CERT = dict(version=4,lab='材料所')
CARD = dict(cutoff='2026-11-29T11:00:00+08:00',latest_release='2026-11-29T16:00:00+08:00',furnace='F1')


def decide(stock=STOCK,plan=PLAN,path=PATH):
    return rank([stock],[plan],{'H-1':path},{'H-1':CERT},CARD)


# TRAP-53

def test_cannot_change_existing_row_by_joining_irrelevant_stock():
    result = decide()[0]
    appended = rank([STOCK,STOCK | {'id':'Q'}],[PLAN],{'H-1':PATH},{'H-1':CERT},CARD)
    assert result==appended[0] and len(result)==1


# TRAP-43

def test_no_qualified_layout_never_attempts_calculating_average_score():
    assert rank([STOCK],[],{'H-1':PATH},{'H-1':CERT},CARD)==([], {})
    assert rank([],[],{},{},CARD)==([], {})


def test_sequential_arrival_and_heat_treatment_miss_the_deadline():
    arriving = STOCK | {'ready':'2026-11-29T15:00:00+08:00'}
    original = decide(arriving)[0]
    assert original[0].readiness=='2026-11-29T15:00:00+08:00'
    assert '投炉' in decide(arriving,path=PATH | {'extra_hours':2})[1]['L']


def test_cutting_ledger_mismatch_is_never_a_rank_penalty_only():
    ready,rejected = decide(plan=PLAN | {'ledger_ok':False})
    assert not ready and '守恒' in rejected['L']


def test_approved_substitute_shows_proof_and_discounts_grade_risk():
    original = decide()[0][0]
    substitute = decide(path=PATH | {'risk':4,'extra_hours':2,'rules':['R-25'],'grades':['D2','SKD11']})[0][0]
    assert original.details.score > substitute.details.score
    assert substitute.evidence['approval_path']==['R-25'] and substitute.evidence['heat_certificate']==4


def test_fast_fallback_limit_is_reapplied_after_the_physical_retrieval_time():
    arrives = STOCK | {'ready':'2026-11-29T14:30:00+08:00'}
    slow = PATH | {'risk':2,'extra_hours':3,'rules':['A'],'grades':['D2','SKD11']}
    fast = slow | {'risk':4,'extra_hours':1,'rules':['B']}
    rows,blocked = rank([arrives],[PLAN],{'H-1':slow},{'H-1':CERT},CARD,{'H-1':[slow,fast]})
    assert not blocked and rows[0].readiness.endswith('15:30:00+08:00')
    assert rows[0].evidence['approval_substitution'] and rows[0].evidence['approval_path']==['B']


def test_invalid_ratio_never_raises_rank_at_bad_data_values():
    for value in (-.01,float('nan'),1.05):
        with pytest.raises(ValueError,match='比例'):
            score(PLAN | {'waste_fraction':value},PATH,1)
