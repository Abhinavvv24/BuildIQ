"""Unit tests for Material Calculation Engine, Wastage, and Project Overrides."""

from __future__ import annotations

import pytest

from app.models import BuildingElement, MaterialAssumption, Project, WastageAssumption
from app.services.material_engine import recalculate_project_materials, summarize_project_materials
from app.services.quantity_engine import recalculate_project_quantities


def test_concrete_material_conversion_and_wastage(db_session):
    p = Project(name="Mat Test", code="MAT-01", built_up_area_sqm=100.0)
    db_session.add(p)
    db_session.flush()

    # Exactly 10 m3 of M20 slab concrete (1:1.5:3, dry=1.54, cement density=1440, bag=50)
    slab = BuildingElement(
        project_id=p.id, name="10m3 Slab", element_type="slab", category="concrete",
        count=1, length_m=10.0, width_m=8.0, thickness_m=0.125, concrete_grade="M20", include_formwork=False,
    )
    db_session.add(slab)
    db_session.flush()

    recalculate_project_quantities(db_session, p.id)
    recalculate_project_materials(db_session, p.id)
    summary = {m["material_code"]: m for m in summarize_project_materials(db_session, p.id)}

    # Hand calc:
    # dry_vol = 10 * 1.54 = 15.4 m3
    # cement_vol = 15.4 * (1 / 5.5) = 2.8 m3 -> * 1440 = 4032 kg -> / 50 = 80.64 bags base
    # + 3% wastage = 80.64 * 1.03 = 83.0592 bags
    assert summary["cement"]["base_quantity"] == pytest.approx(80.64, abs=0.05)
    assert summary["cement"]["final_quantity"] == pytest.approx(83.059, abs=0.05)

    # sand = 15.4 * (1.5 / 5.5) = 4.2 m3 base; +5% = 4.41 m3
    assert summary["sand"]["base_quantity"] == pytest.approx(4.20, abs=0.02)
    assert summary["sand"]["final_quantity"] == pytest.approx(4.41, abs=0.02)

    # aggregate = 15.4 * (3 / 5.5) = 8.4 m3 base; +5% = 8.82 m3
    assert summary["coarse_aggregate"]["base_quantity"] == pytest.approx(8.40, abs=0.02)
    assert summary["coarse_aggregate"]["final_quantity"] == pytest.approx(8.82, abs=0.02)


def test_wastage_override_recalculates_accurately(db_session):
    p = Project(name="Wastage Override Test", code="WOV-01", built_up_area_sqm=80.0)
    db_session.add(p)
    db_session.flush()

    floor = BuildingElement(
        project_id=p.id, name="Flooring", element_type="flooring", category="finishing",
        count=1, length_m=6.0, width_m=6.0, extra_params={"tile_length_mm": 600, "tile_width_mm": 600},
    )
    db_session.add(floor)
    db_session.flush()

    # Override tile wastage to 10% for this project
    db_session.add(WastageAssumption(project_id=p.id, material_code="tiles", material_name="Tiles", wastage_pct=10.0))
    db_session.flush()

    recalculate_project_quantities(db_session, p.id)
    recalculate_project_materials(db_session, p.id)
    summary = {m["material_code"]: m for m in summarize_project_materials(db_session, p.id)}

    # 36 m2 / (0.6*0.6 = 0.36) = 100 base tiles + 10% = 110 tiles
    assert summary["tiles"]["base_quantity"] == pytest.approx(100.0, abs=0.01)
    assert summary["tiles"]["final_quantity"] == pytest.approx(110.0, abs=0.01)
