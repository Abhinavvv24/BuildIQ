"""Tests for BOQ generation, duplicate prevention, and Composite Rate Analysis."""

from __future__ import annotations

import pytest

from app.models import BOQItem, BuildingElement, Project, RateAnalysisLine, RateRecord
from app.services.boq_engine import generate_project_boq
from app.services.quantity_engine import recalculate_project_quantities
from app.services.rate_engine import compute_rate_totals, get_effective_rates


def test_boq_generation_and_duplicate_prevention(db_session):
    p = Project(name="BOQ Test", code="BOQ-01", built_up_area_sqm=100.0)
    db_session.add(p)
    db_session.flush()

    db_session.add(BuildingElement(
        project_id=p.id, name="Slab A", element_type="slab", category="concrete",
        count=1, length_m=5.0, width_m=4.0, thickness_m=0.15, concrete_grade="M20", include_formwork=True,
    ))
    db_session.add(BuildingElement(
        project_id=p.id, name="Slab B", element_type="slab", category="concrete",
        count=1, length_m=5.0, width_m=4.0, thickness_m=0.15, concrete_grade="M20", include_formwork=True,
    ))
    db_session.flush()

    recalculate_project_quantities(db_session, p.id)
    items1 = generate_project_boq(db_session, p.id)
    items2 = generate_project_boq(db_session, p.id)

    assert len(items1) == 2  # 1 aggregated RCC M20 + 1 aggregated Formwork
    assert len(items2) == 2  # Regenerating never duplicates rows
    rcc_boq = next(i for i in items2 if i.category == "RCC")
    assert rcc_boq.quantity == pytest.approx(6.0, abs=1e-3)
    assert rcc_boq.trace_id is not None


def test_composite_rate_override(db_session):
    p = Project(name="Rate Test", code="RAT-01", built_up_area_sqm=50.0)
    db_session.add(p)
    db_session.flush()

    rates = get_effective_rates(db_session, p.id)
    m20 = rates["RCC-M20"]
    assert m20.total_rate > 0
    assert m20.rate_source == "indicative_sample"

    ov = RateRecord(
        project_id=p.id, item_code="RCC-M20", item_name="Custom M20", category="RCC", unit="m3",
        rate_source="verified_external", is_composite=True,
    )
    db_session.add(ov)
    db_session.flush()
    db_session.add(RateAnalysisLine(rate_record_id=ov.id, component_type="material", component_name="RMC M20", coefficient=1.0, unit="m3", unit_rate=5200.0, amount=5200.0))
    db_session.add(RateAnalysisLine(rate_record_id=ov.id, component_type="labour", component_name="Pouring Crew", coefficient=1.0, unit="m3", unit_rate=800.0, amount=800.0))
    db_session.flush()
    db_session.refresh(ov)
    compute_rate_totals(ov)

    assert ov.total_rate == pytest.approx(6000.0, abs=0.01)
    merged = get_effective_rates(db_session, p.id)
    assert merged["RCC-M20"].total_rate == pytest.approx(6000.0, abs=0.01)
