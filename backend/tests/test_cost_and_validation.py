"""Tests for Cost Estimation (overheads, contingency, taxes) and Validation Engine."""

from __future__ import annotations

import pytest

from app.models import BOQItem, BuildingElement, CostConfig, Project, WastageAssumption
from app.services.cost_engine import calculate_project_cost_summary
from app.services.quantity_engine import recalculate_project_quantities
from app.services.validation_engine import run_project_validation


def test_cost_estimation_markups_and_taxes(db_session):
    p = Project(name="Cost Test", code="CST-01", built_up_area_sqm=100.0)
    db_session.add(p)
    db_session.flush()
    db_session.add(CostConfig(
        project_id=p.id, overhead_pct=10.0, contingency_pct=5.0, profit_margin_pct=5.0,
        other_charges_flat=10000.0, tax_pct=18.0,
    ))
    db_session.add(BOQItem(
        project_id=p.id, item_no="BOQ-001", source_key="custom:test", category="RCC",
        description="Test Work", quantity=10.0, unit="m3", rate=10000.0, amount=100000.0, is_custom=True,
    ))
    db_session.flush()

    res = calculate_project_cost_summary(db_session, p.id, persist_trace=True)
    # Direct = 100,000
    # OH (10%) = 10,000; Cont (5%) = 5,000; Margin (5%) = 5,000; Flat = 10,000 -> Pre-tax = 130,000
    # Tax (18% of 130,000) = 23,400 -> Grand Total = 153,400 -> Cost/m2 = 1534.0
    assert res["direct_subtotal"] == pytest.approx(100000.0)
    assert res["pre_tax_total"] == pytest.approx(130000.0)
    assert res["tax_amount"] == pytest.approx(23400.0)
    assert res["grand_total"] == pytest.approx(153400.0)
    assert res["cost_per_sqm"] == pytest.approx(1534.0)
    assert res["trace_id"] is not None


def test_validation_engine_detects_anomalies(db_session):
    p = Project(name="Bad Project", code="VAL-01", built_up_area_sqm=0.0)
    db_session.add(p)
    db_session.flush()

    # Duplicate slabs + unusual thickness + missing rate BOQ + anomalous wastage
    for _ in range(2):
        db_session.add(BuildingElement(
            project_id=p.id, name="Thin Slab", element_type="slab", category="concrete",
            count=1, length_m=4.0, width_m=4.0, thickness_m=0.05,
        ))
    db_session.add(WastageAssumption(project_id=p.id, material_code="cement", material_name="Cement", wastage_pct=30.0))
    db_session.add(BOQItem(
        project_id=p.id, item_no="BOQ-001", source_key="custom:norate", category="Other",
        description="Unpriced Item", quantity=5.0, unit="ls", rate=0.0, amount=0.0, is_custom=True,
    ))
    db_session.flush()
    recalculate_project_quantities(db_session, p.id)

    val = run_project_validation(db_session, p.id)
    codes = {i.code for i in val["issues"]}
    assert "MISSING_BUILT_UP_AREA" in codes
    assert "DUPLICATE_ELEMENT" in codes
    assert "UNUSUAL_SLAB_THICKNESS" in codes
    assert "ANOMALOUS_WASTAGE" in codes
    assert "MISSING_RATE" in codes
    assert val["data_quality_score"] < 80
