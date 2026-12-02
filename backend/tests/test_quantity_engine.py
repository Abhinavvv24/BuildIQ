"""Unit tests for Civil Engineering Quantity Calculation Engine with independent hand-checked values."""

from __future__ import annotations

import math
import pytest

from app.models import BuildingElement, CalculationTrace, Project
from app.services.quantity_engine import recalculate_element_quantities


def _make_project(db):
    p = Project(name="Qty Test Project", code="QTY-01", built_up_area_sqm=120.0)
    db.add(p)
    db.flush()
    return p


def test_slab_quantity_and_why_trace(db_session):
    p = _make_project(db_session)
    slab = BuildingElement(
        project_id=p.id,
        name="Main Slab S1",
        element_type="slab",
        category="concrete",
        count=1,
        length_m=12.0,
        width_m=10.0,
        thickness_m=0.125,
        openings_area_sqm=0.0,
        concrete_grade="M20",
        include_formwork=True,
    )
    db_session.add(slab)
    db_session.flush()

    calcs = recalculate_element_quantities(db_session, slab)
    rcc = next(c for c in calcs if c.activity_type == "rcc")
    fw = next(c for c in calcs if c.activity_type == "formwork")

    assert rcc.net_quantity == pytest.approx(15.0, abs=1e-4)
    # Soffit = 120 m2, edge = 2*(12+10)*0.125 = 5.5 m2 -> 125.5 m2
    assert fw.net_quantity == pytest.approx(125.5, abs=1e-4)

    trace = db_session.query(CalculationTrace).filter(CalculationTrace.id == rcc.trace_id).first()
    assert trace is not None
    assert trace.final_result == pytest.approx(15.0, abs=1e-4)
    assert len(trace.steps) == 4


def test_isolated_footing_trapezoidal_pcc_and_excavation(db_session):
    p = _make_project(db_session)
    ftg = BuildingElement(
        project_id=p.id,
        name="F1 Footings",
        element_type="isolated_footing",
        category="concrete",
        count=4,
        length_m=2.0,
        width_m=2.0,
        thickness_m=0.30,
        include_formwork=True,
        extra_params={
            "top_length_m": 0.5,
            "top_width_m": 0.5,
            "sloped_height_m": 0.30,
            "pcc_thickness_m": 0.10,
            "pcc_offset_m": 0.15,
            "excavation_depth_m": 1.50,
            "working_space_m": 0.30,
        },
    )
    db_session.add(ftg)
    db_session.flush()

    calcs = recalculate_element_quantities(db_session, ftg)
    rcc = next(c for c in calcs if c.activity_type == "rcc")
    pcc = next(c for c in calcs if c.activity_type == "pcc")
    exc = next(c for c in calcs if c.activity_type == "excavation")

    # Pad = 2*2*0.3 = 1.2; Frustum = (0.3/3)*(4 + 0.25 + sqrt(4*0.25)) = 0.1*(5.25) = 0.525; x4 = 6.90 m3
    assert rcc.net_quantity == pytest.approx(6.90, abs=1e-3)
    # PCC = 2.3 * 2.3 * 0.1 * 4 = 2.116 m3
    assert pcc.net_quantity == pytest.approx(2.116, abs=1e-3)
    # Excavation = 2.6 * 2.6 * 1.5 * 4 = 40.56 m3
    assert exc.net_quantity == pytest.approx(40.56, abs=1e-3)


def test_staircase_geometric_method(db_session):
    p = _make_project(db_session)
    st = BuildingElement(
        project_id=p.id,
        name="Staircase",
        element_type="staircase",
        category="concrete",
        count=1,
        width_m=1.2,
        thickness_m=0.15,
        include_formwork=False,
        extra_params={
            "riser_m": 0.15,
            "tread_m": 0.25,
            "num_steps": 10,
            "stair_width_m": 1.2,
            "waist_thickness_m": 0.15,
            "landing_length_m": 2.0,
            "landing_width_m": 1.2,
            "landing_thickness_m": 0.15,
        },
    )
    db_session.add(st)
    db_session.flush()

    calcs = recalculate_element_quantities(db_session, st)
    inc = 10 * math.sqrt(0.15**2 + 0.25**2)
    expected = (inc * 1.2 * 0.15) + (10 * 0.5 * 0.15 * 0.25 * 1.2) + (2.0 * 1.2 * 0.15)
    assert calcs[0].net_quantity == pytest.approx(expected, abs=1e-3)


def test_masonry_plaster_flooring_and_explicit_rebar(db_session):
    p = _make_project(db_session)
    wall = BuildingElement(
        project_id=p.id, name="Ext Wall", element_type="external_wall", category="masonry",
        count=2, length_m=10.0, height_or_depth_m=3.0, thickness_m=0.23, openings_area_sqm=4.0,
    )
    plaster = BuildingElement(
        project_id=p.id, name="Int Plaster", element_type="internal_plaster", category="finishing",
        count=1, length_m=10.0, height_or_depth_m=3.0, openings_area_sqm=4.0, extra_params={"faces": 2},
    )
    rebar_bad = BuildingElement(
        project_id=p.id, name="Bad Rebar", element_type="reinforcement", category="reinforcement", count=1, extra_params={},
    )
    rebar_good = BuildingElement(
        project_id=p.id, name="Good Rebar", element_type="reinforcement", category="reinforcement",
        count=10, extra_params={"bar_diameter_mm": 16, "bar_length_m": 12.0},
    )
    for el in (wall, plaster, rebar_bad, rebar_good):
        db_session.add(el)
    db_session.flush()

    w_calc = recalculate_element_quantities(db_session, wall)[0]
    # ((10*3) - 4) * 0.23 * 2 = 26 * 0.23 * 2 = 11.96 m3
    assert w_calc.net_quantity == pytest.approx(11.96, abs=1e-4)

    p_calc = recalculate_element_quantities(db_session, plaster)[0]
    # ((10*3) - 4) * 2 * 1 = 52 m2
    assert p_calc.net_quantity == pytest.approx(52.0, abs=1e-4)

    with pytest.raises(ValueError):
        recalculate_element_quantities(db_session, rebar_bad)

    r_calc = recalculate_element_quantities(db_session, rebar_good)[0]
    assert r_calc.net_quantity == pytest.approx((16**2 / 162.0) * 12.0 * 10, abs=1e-2)
