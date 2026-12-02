"""Tests for Scenario Lab, Material Optimization, Procurement, and Carbon Intelligence."""

from __future__ import annotations

import pytest

from app.services.carbon_engine import calculate_project_carbon
from app.services.optimization_engine import run_material_optimization
from app.services.procurement_engine import adjust_stock, sync_project_procurement
from app.services.scenario_engine import create_and_run_scenario
from app.services.seed_service import ensure_demo_project


def test_scenario_lab_preserves_baseline_and_computes_delta(db_session):
    demo = ensure_demo_project(db_session, force=True)
    zero_scen = create_and_run_scenario(
        db_session,
        project_id=demo.id,
        name="Zero-Change Parity Check",
        description="Baseline parity check",
        changes=[],
    )
    assert zero_scen.scenario_cost == pytest.approx(zero_scen.baseline_cost, abs=5.0)

    scen = create_and_run_scenario(
        db_session,
        project_id=demo.id,
        name="Test 200mm Slab",
        description="Increase slab thickness to 200mm",
        changes=[{"parameter_type": "slab_thickness_mm", "new_value": "200"}],
    )
    assert scen.scenario_cost > scen.baseline_cost
    assert scen.cost_delta > 0
    assert scen.results_json["quantity_deltas"]["concrete_m3"] > 0


def test_procurement_prevents_negative_purchase_quantities(db_session):
    demo = ensure_demo_project(db_session, force=True)
    # Set huge stock exceeding project cement requirement -> net_to_purchase MUST clamp at 0.0
    adjust_stock(db_session, demo.id, "cement", "Cement (50 kg bags)", 999999.0, "bags")
    procs = sync_project_procurement(db_session, demo.id)
    cem = next(p for p in procs if p.material_code == "cement")
    assert cem.net_to_purchase == 0.0
    assert cem.estimated_cost == 0.0


def test_optimization_and_carbon_disclaimers(db_session):
    demo = ensure_demo_project(db_session, force=True)
    opts = run_material_optimization(db_session, demo.id)
    assert len(opts) >= 2
    assert all("structural" in o.safety_notice.lower() for o in opts)

    carbon = calculate_project_carbon(db_session, demo.id)
    assert carbon["total_kgco2e"] > 0
    assert "preliminary" in carbon["disclaimer"].lower()
