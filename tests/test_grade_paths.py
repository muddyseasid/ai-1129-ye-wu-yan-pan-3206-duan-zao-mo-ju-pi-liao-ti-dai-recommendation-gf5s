import pytest
from forging_catalog.grade_paths.qualification import classify,from_rule,paths,paths_by_grade,with_capacity


TICKET = dict(grade='D2',cutoff='2026-11-29T10:00:00+08:00',critical=False,furnace='F1',max_steps=3)
RULE = dict(original='D2',alternate='SKD11',rating=5,approval='TP-25',valid_from='2026-10-01T00:00:00+08:00',
           valid_until='2027-02-01T00:00:00+08:00',furnace='F1',critical_allowed=True,added_hours=3)


def edge(**changes):
    return from_rule(RULE | changes)


# TRAP-20

def test_cycle_does_not_repeat_grade_or_hide_valid_alternate():
    data = [edge(), edge(original='SKD11',alternate='D2'), edge(original='SKD11',alternate='CR12MOV')]
    got = paths(data,TICKET,True)
    assert got['D2'].grades == ('D2',)
    assert got['CR12MOV'].grades == ('D2','SKD11','CR12MOV')


def test_lower_total_risk_path_beats_direct_link():
    data = [edge(alternate='DC53',rating=8),edge(rating=2),edge(original='SKD11',alternate='DC53',rating=2)]
    assert paths(data,TICKET,True)['DC53'].risk == 4


def test_graph_filters_inactive_and_wrong_furnace_edges():
    data = [edge(furnace='F2'),edge(valid_until=TICKET['cutoff'],alternate='DC53')]
    assert set(paths(data,TICKET,True)) == {'D2'}


def test_retrieval_respects_directed_qualification():
    assert set(paths([edge(original='SKD11',alternate='D2')],TICKET,True)) == {'D2'}


def test_critical_jobs_cannot_follow_noncritical_process_approvals():
    graph = paths([edge(critical_allowed=False)],TICKET | {'critical':True},True)
    assert 'SKD11' not in graph


def test_extra_heat_treatment_time_can_disqualify_a_grade():
    got = paths([edge()],TICKET,True)
    valid, rejected = classify({'A':{'grade':'SKD11'},'B':{'grade':'D2'}},got,2)
    assert set(valid)=={'B'} and '时限' in rejected['A']


def test_time_capacity_preserves_the_faster_nondominated_path():
    data = [edge(rating=1,added_hours=5,approval='R1'),edge(rating=2,added_hours=6,approval='R2'),
            edge(rating=4,added_hours=2,approval='R4')]
    reach = paths_by_grade(data,TICKET,True)
    assert [route.rules for route in reach['SKD11']] == [('R1',),('R4',)]
    assert with_capacity(reach,3)['SKD11'].rules == ('R4',)


def test_no_substitutes_and_self_reference_validation():
    assert set(paths([edge()],TICKET,False)) == {'D2'}
    with pytest.raises(ValueError,match='自循环'):
        edge(alternate='D2')
