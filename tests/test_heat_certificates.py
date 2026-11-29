from datetime import datetime
import pytest
from forging_catalog.heat_certificates.certificate_book import chemistry_limits,read_sheet,select_as_of,verified


AS_OF = datetime.fromisoformat('2026-11-29T10:00:00+08:00')
RELEASE = datetime.fromisoformat('2026-11-29T18:00:00+08:00')
MAIN = dict(heat='HS12',version=1,grade='D2',status='可用',announced='2026-11-25T11:30:00+08:00',
            expires='2026-12-19T11:30:00+08:00',hardness=235,carbon_pct=1.45,ultrasonic='一级',lab='计量室')


def cert(**changes):
    return read_sheet(MAIN | changes)


# TRAP-42

def test_future_retraction_never_changes_historical_heat_snapshot():
    present = cert()
    cancelled = cert(version=2,status='撤销',announced='2026-11-29T10:01:00+08:00')
    assert verified([cancelled,present],AS_OF,RELEASE,True)[0] == {'HS12':present}
    assert verified([cancelled,present],cancelled.announced,RELEASE,True)[1] == {'HS12':'撤销'}


def test_same_version_conflict_requires_human_review():
    values = [cert(),cert(hardness=241)]
    assert verified(values,AS_OF,RELEASE,True) == verified(values[::-1],AS_OF,RELEASE,True)
    assert not verified(values,AS_OF,RELEASE,True)[0]


def test_expiry_is_compared_with_release_not_intake_time():
    until = '2026-11-29T15:00:00+08:00'
    assert '覆盖' in verified([cert(expires=until)],AS_OF,RELEASE,False)[1]['HS12']
    assert verified([cert(expires=RELEASE.isoformat())],AS_OF,RELEASE,False)[0]


def test_critical_grade_needs_ultrasound_measurement():
    proof = cert(ultrasonic='二级')
    assert verified([proof],AS_OF,RELEASE,False)[0]
    assert not verified([proof],AS_OF,RELEASE,True)[0]


def test_furnace_card_does_not_accept_nonfinite_values():
    with pytest.raises(ValueError,match='数值'):
        cert(carbon_pct='nan')


def test_new_version_resolves_historical_disagreement():
    records = [cert(hardness=237),cert(hardness=235),cert(version=2,hardness=236)]
    got,disputes = select_as_of(records,AS_OF)
    assert got['HS12'].hardness == 236 and not disputes


def test_material_revision_exposes_out_of_band_hardness():
    table = chemistry_limits({'D2':{'carbon_pct':[1.42,1.51],'hardness_hb':[230,255]}})
    assert verified([cert()],AS_OF,RELEASE,False,table)[0]
    reject = verified([cert(hardness=260)],AS_OF,RELEASE,False,table)[1]
    assert reject == {'HS12':'炉批实验读数超牌号复核区间'}


def test_grade_lab_identifier_both_required_for_audit():
    for field in ('heat','grade','lab'):
        with pytest.raises(ValueError,match='签发'):
            cert(**{field:''})
