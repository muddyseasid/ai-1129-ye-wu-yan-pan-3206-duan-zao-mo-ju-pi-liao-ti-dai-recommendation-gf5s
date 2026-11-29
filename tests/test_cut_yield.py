import pytest
from forging_catalog.cut_yield.contracts import CutBar
from forging_catalog.cut_yield.cut_patterns import axial_limit,balance,cut_proof,demand_fit,layout


def stock(length,bars=5,waste=.15):
    return CutBar('A-1',length,bars,'HS7',waste)


def test_exact_factory_face_does_not_require_final_cut():
    got = layout(stock(620),3,204,4)
    assert got.pieces_per_bar == (3,) and got.kerf_mm==8
    assert got.offcuts_mm==(0,) and axial_limit(620,204,4)==3


def test_one_millimeter_short_requires_another_bar():
    assert layout(stock(619,1),3,204,4) is None
    proposal = layout(stock(619,2),3,204,4)
    assert proposal.pieces_per_bar==(2,1) and proposal.bar_count==2


def test_length_ledger_conserves_machined_and_retained_pieces():
    got = layout(stock(712),5,194,5)
    assert got.input_mm==got.finished_mm+got.kerf_mm+got.retained_offcuts_mm+got.scrap_offcuts_mm
    assert got.finished_mm==970 and got.retained_offcuts_mm==314 and got.scrap_offcuts_mm==115


def test_cross_section_waste_reduces_recovery():
    first = layout(stock(620,waste=.005),3,204,4)
    second = layout(stock(620,waste=.15),3,204,4)
    assert first.waste_fraction < second.waste_fraction < 1


def test_redistribution_stays_within_per_bar_capacity():
    assert balance(10,3,4)==(4,3,3)
    with pytest.raises(ValueError):
        balance(10,2,4)


def test_cut_evidence_reports_useful_tail_and_positive_recovery():
    plan = layout(stock(712),5,194,5)
    details = cut_proof(plan)
    assert details['difference_mm']==0
    assert details['reusable_offcuts']==1
    assert details['mean_cut_piece_mm']==194
    assert details['material_used_percent']==pytest.approx(68.118,abs=.001)


def test_empty_yield_stays_empty_without_guessing_another_lot():
    assert demand_fit([],3,50,3)==([], {})


def test_clamp_subtracted_input_when_stock_is_short():
    rows = [{'id':'X','heat':'H','after_clamp_mm':200,'available':9,'transverse_waste':.01}]
    choices, rejected = demand_fit(rows,4,201,4)
    assert choices==[] and '完整' in rejected['X']
