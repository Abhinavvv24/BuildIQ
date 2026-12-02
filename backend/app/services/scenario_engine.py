"""Scenario Lab Engine: Non-destructive what-if comparison against project baseline."""

from __future__ import annotations

import copy
from typing import Any
from sqlalchemy.orm import Session

from app.models import (
    BOQItem,
    BuildingElement,
    MaterialCalculation,
    Project,
    QuantityCalculation,
    Scenario,
    ScenarioChange,
)
from app.services.carbon_engine import calculate_carbon_from_material_summary
from app.services.cost_engine import calculate_project_cost_summary, get_or_create_cost_config
from app.services.material_engine import get_effective_assumptions, get_effective_wastage, _parse_ratio
from app.services.quantity_engine import _compute_element_outputs
from app.services.rate_engine import get_effective_rates


def _simulate_project(
    db: Session,
    project: Project,
    changes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Run an in-memory simulation without modifying any baseline project tables."""
    elements = db.query(BuildingElement).filter(BuildingElement.project_id == project.id).all()
    assump_map = get_effective_assumptions(db, project.id)
    wastage_map = get_effective_wastage(db, project.id)
    rates_map = get_effective_rates(db, project.id)
    cost_cfg = get_or_create_cost_config(db, project.id)

    # Extract scenario modifiers
    slab_thickness_mm = None
    concrete_grade = None
    masonry_thickness_mm = None
    tile_size_mm = None
    wastage_override_pct = None
    wastage_target = "all"
    rate_multiplier_pct = 0.0
    floor_area_pct = 0.0

    for ch in changes:
        ptype = ch["parameter_type"]
        val = str(ch["new_value"]).strip()
        scope = str(ch.get("target_scope", "all")).strip()
        if ptype == "slab_thickness_mm":
            slab_thickness_mm = float(val)
        elif ptype == "concrete_grade":
            concrete_grade = val
        elif ptype == "masonry_thickness_mm":
            masonry_thickness_mm = float(val)
        elif ptype == "tile_size_mm":
            tile_size_mm = float(val)
        elif ptype == "wastage_pct":
            wastage_override_pct = float(val)
            wastage_target = scope
        elif ptype == "rate_multiplier_pct":
            rate_multiplier_pct = float(val)
        elif ptype == "floor_area_pct":
            floor_area_pct = float(val)

    area_scale = 1.0 + (floor_area_pct / 100.0)
    rate_scale = 1.0 + (rate_multiplier_pct / 100.0)

    total_concrete_m3 = 0.0
    total_masonry_m3 = 0.0
    total_finishing_m2 = 0.0
    total_formwork_m2 = 0.0

    # Aggregate BOQ-like buckets
    boq_direct_subtotal = 0.0
    material_totals: dict[str, dict[str, Any]] = {}

    dry_conc = float(assump_map["concrete_dry_volume_factor"].numeric_value or 1.54)
    cem_dens = float(assump_map["cement_density_kg_m3"].numeric_value or 1440.0)
    bag_wt = float(assump_map["cement_bag_weight_kg"].numeric_value or 50.0)
    dry_mort = float(assump_map["mortar_dry_volume_factor"].numeric_value or 1.33)
    uneven = float(assump_map["plaster_unevenness_factor"].numeric_value or 1.20)
    joint = float(assump_map["mortar_joint_m"].numeric_value or 0.01)

    def add_mat(code: str, name: str, base: float, unit: str):
        w_pct = wastage_override_pct if (wastage_override_pct is not None and wastage_target in ("all", code)) else (
            float(wastage_map[code].wastage_pct) if code in wastage_map else 0.0
        )
        final = base * (1.0 + w_pct / 100.0)
        b = material_totals.setdefault(code, {"material_code": code, "material_name": name, "unit": unit, "base_quantity": 0.0, "final_quantity": 0.0})
        b["base_quantity"] += base
        b["final_quantity"] += final

    for el in elements:
        # Clone transient element object (not attached to session)
        sim_el = BuildingElement(
            project_id=el.project_id,
            name=el.name,
            element_type=el.element_type,
            category=el.category,
            floor_level=el.floor_level,
            unit=el.unit,
            count=el.count,
            length_m=el.length_m * (area_scale if el.element_type in ("slab", "flooring", "tiling", "waterproofing") else 1.0),
            width_m=el.width_m,
            height_or_depth_m=el.height_or_depth_m,
            thickness_m=el.thickness_m,
            openings_area_sqm=el.openings_area_sqm,
            extra_params=copy.deepcopy(el.extra_params or {}),
            concrete_grade=concrete_grade if (concrete_grade and el.category == "concrete") else el.concrete_grade,
            mortar_ratio=el.mortar_ratio,
            include_formwork=el.include_formwork,
        )
        if slab_thickness_mm is not None and el.element_type == "slab":
            sim_el.thickness_m = slab_thickness_mm / 1000.0
        if masonry_thickness_mm is not None and el.category == "masonry":
            sim_el.thickness_m = masonry_thickness_mm / 1000.0
        if tile_size_mm is not None and el.element_type in ("flooring", "tiling"):
            sim_el.extra_params["tile_length_mm"] = tile_size_mm
            sim_el.extra_params["tile_width_mm"] = tile_size_mm

        outputs = _compute_element_outputs(sim_el)
        for out in outputs:
            act = out["activity_type"]
            qty = float(out["net_quantity"])
            if act in ("rcc", "pcc"):
                total_concrete_m3 += qty
                grade = str((sim_el.extra_params or {}).get("pcc_grade", "M10")) if act == "pcc" else (sim_el.concrete_grade or "M20")
                ratio_str = assump_map.get(f"mix_ratio_{grade}").value if f"mix_ratio_{grade}" in assump_map else ("1:3:6" if act == "pcc" else "1:1.5:3")
                cp, sp, ap = _parse_ratio(ratio_str)
                tot = cp + sp + ap
                dry_v = qty * dry_conc
                add_mat("cement", "Cement (50 kg bags)", (dry_v * (cp / tot) * cem_dens) / bag_wt, "bags")
                add_mat("sand", "Fine Aggregate / Sand", dry_v * (sp / tot), "m3")
                add_mat("coarse_aggregate", "Coarse Aggregate", dry_v * (ap / tot), "m3")
                rc = "PCC-10" if act == "pcc" else ("RCC-M25" if grade in ("M25", "M30") else "RCC-M20")
                r_val = (rates_map[rc].total_rate if rc in rates_map else 0.0) * rate_scale
                boq_direct_subtotal += qty * r_val
            elif act == "formwork":
                total_formwork_m2 += qty
                r_val = (rates_map["FWK-01"].total_rate if "FWK-01" in rates_map else 0.0) * rate_scale
                boq_direct_subtotal += qty * r_val
            elif act == "masonry":
                total_masonry_m3 += qty
                extra = sim_el.extra_params or {}
                ukind = str(extra.get("masonry_unit", "block" if sim_el.element_type == "block_masonry" else "brick")).lower()
                if ukind == "block":
                    uL, uW, uH = 0.40, 0.20, 0.20
                    mcode, mname, rcode = "blocks", "Masonry Blocks", "MAS-BLK"
                else:
                    uL, uW, uH = 0.19, 0.09, 0.09
                    mcode, mname, rcode = "bricks", "Modular Bricks", "MAS-BRK"
                ucount = qty / ((uL + joint) * (uW + joint) * (uH + joint))
                wet_m = max(0.0, qty - ucount * (uL * uW * uH))
                dry_m = wet_m * dry_mort
                mc, ms = _parse_ratio(sim_el.mortar_ratio or "1:6")[:2]
                mt = mc + ms
                add_mat(mcode, mname, ucount, "nos")
                add_mat("cement", "Cement (50 kg bags)", (dry_m * (mc / mt) * cem_dens) / bag_wt, "bags")
                add_mat("sand", "Fine Aggregate / Sand", dry_m * (ms / mt), "m3")
                r_val = (rates_map[rcode].total_rate if rcode in rates_map else 0.0) * rate_scale
                boq_direct_subtotal += qty * r_val
            elif act == "plaster":
                total_finishing_m2 += qty
                pt = float((sim_el.extra_params or {}).get("plaster_thickness_mm", 12.0)) / 1000.0
                dry_p = qty * pt * uneven * dry_mort
                pc, ps = _parse_ratio(sim_el.mortar_ratio or "1:4")[:2]
                ptot = pc + ps
                add_mat("plaster_cement", "Plaster Cement (50 kg bags)", (dry_p * (pc / ptot) * cem_dens) / bag_wt, "bags")
                add_mat("plaster_sand", "Plaster Fine Sand", dry_p * (ps / ptot), "m3")
                r_val = (rates_map["PLS-01"].total_rate if "PLS-01" in rates_map else 0.0) * rate_scale
                boq_direct_subtotal += qty * r_val
            elif act in ("flooring", "tiling"):
                total_finishing_m2 += qty
                tL = float((sim_el.extra_params or {}).get("tile_length_mm", 600.0)) / 1000.0
                tW = float((sim_el.extra_params or {}).get("tile_width_mm", 600.0)) / 1000.0
                add_mat("tiles", "Floor / Wall Tiles", qty / (tL * tW), "nos")
                add_mat("tile_adhesive", "Tile Adhesive", qty * 4.5, "kg")
                r_val = (rates_map["FLR-01"].total_rate if "FLR-01" in rates_map else 0.0) * rate_scale
                boq_direct_subtotal += qty * r_val
            elif act == "painting":
                total_finishing_m2 += qty
                add_mat("paint", "Emulsion Paint", (qty * 2) / 12.0, "L")
                add_mat("primer", "Wall Primer", qty / 14.0, "L")
                r_val = (rates_map["PNT-01"].total_rate if "PNT-01" in rates_map else 0.0) * rate_scale
                boq_direct_subtotal += qty * r_val
            elif act == "waterproofing":
                total_finishing_m2 += qty
                add_mat("waterproofing_compound", "Waterproofing Compound", qty * 1.8, "kg")
                r_val = (rates_map["WPF-01"].total_rate if "WPF-01" in rates_map else 0.0) * rate_scale
                boq_direct_subtotal += qty * r_val
            elif act == "reinforcement":
                add_mat("reinforcement_steel", "Reinforcement Steel (TMT)", qty, "kg")
                r_val = (rates_map["STL-FE500"].total_rate if "STL-FE500" in rates_map else 0.0) * rate_scale
                boq_direct_subtotal += qty * r_val
            elif act == "excavation":
                r_val = (rates_map["EXC-01"].total_rate if "EXC-01" in rates_map else 0.0) * rate_scale
                boq_direct_subtotal += qty * r_val

    # Include custom BOQ items unchanged (scaled by rate_scale if rate multiplier is active)
    custom_boqs = db.query(BOQItem).filter(BOQItem.project_id == project.id, BOQItem.is_custom.is_(True)).all()
    for cb in custom_boqs:
        boq_direct_subtotal += float(cb.quantity) * float(cb.rate) * rate_scale

    overhead = boq_direct_subtotal * (cost_cfg.overhead_pct / 100.0)
    contingency = boq_direct_subtotal * (cost_cfg.contingency_pct / 100.0)
    profit = boq_direct_subtotal * (cost_cfg.profit_margin_pct / 100.0)
    pre_tax = boq_direct_subtotal + overhead + contingency + profit + float(cost_cfg.other_charges_flat)
    tax = pre_tax * (cost_cfg.tax_pct / 100.0)
    grand_total = round(pre_tax + tax, 2)

    mat_summary = [
        {**v, "base_quantity": round(v["base_quantity"], 2), "final_quantity": round(v["final_quantity"], 2)}
        for v in material_totals.values()
    ]
    carbon_res = calculate_carbon_from_material_summary(db, mat_summary)

    return {
        "quantities": {
            "concrete_m3": round(total_concrete_m3, 3),
            "masonry_m3": round(total_masonry_m3, 3),
            "finishing_m2": round(total_finishing_m2, 3),
            "formwork_m2": round(total_formwork_m2, 3),
        },
        "materials": mat_summary,
        "direct_subtotal": round(boq_direct_subtotal, 2),
        "grand_total": grand_total,
        "total_carbon_kgco2e": carbon_res["total_kgco2e"],
    }


def create_and_run_scenario(
    db: Session,
    project_id: int,
    name: str,
    description: str,
    changes: list[dict[str, Any]],
) -> Scenario:
    """Create a scenario, compare against preserved baseline, and persist comparison metrics."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    baseline_cost_data = calculate_project_cost_summary(db, project_id)
    baseline_qcalcs = db.query(QuantityCalculation).filter(QuantityCalculation.project_id == project_id).all()
    baseline_mcalcs = db.query(MaterialCalculation).filter(MaterialCalculation.project_id == project_id).all()

    base_conc = round(sum(q.net_quantity for q in baseline_qcalcs if q.activity_type in ("rcc", "pcc")), 3)
    base_mas = round(sum(q.net_quantity for q in baseline_qcalcs if q.activity_type == "masonry"), 3)
    base_fin = round(sum(q.net_quantity for q in baseline_qcalcs if q.activity_type in ("plaster", "flooring", "tiling", "painting", "waterproofing")), 3)
    base_fw = round(sum(q.net_quantity for q in baseline_qcalcs if q.activity_type == "formwork"), 3)

    base_mat_map: dict[str, dict[str, Any]] = {}
    for m in baseline_mcalcs:
        b = base_mat_map.setdefault(m.material_code, {"material_code": m.material_code, "material_name": m.material_name, "unit": m.unit, "final_quantity": 0.0})
        b["final_quantity"] += m.final_quantity
    base_mat_list = [{**v, "final_quantity": round(v["final_quantity"], 2)} for v in base_mat_map.values()]
    base_carbon = calculate_carbon_from_material_summary(db, base_mat_list)["total_kgco2e"]

    sim = _simulate_project(db, project, changes)
    baseline_cost = float(baseline_cost_data["grand_total"])
    scenario_cost = float(sim["grand_total"])
    cost_delta = round(scenario_cost - baseline_cost, 2)
    cost_delta_pct = round((cost_delta / baseline_cost * 100.0) if baseline_cost > 0 else 0.0, 2)

    sim_mat_by_code = {m["material_code"]: m for m in sim["materials"]}
    mat_diffs = []
    all_codes = sorted(set(base_mat_map.keys()) | set(sim_mat_by_code.keys()))
    for code in all_codes:
        b_qty = round(base_mat_map.get(code, {}).get("final_quantity", 0.0), 2)
        s_qty = round(sim_mat_by_code.get(code, {}).get("final_quantity", 0.0), 2)
        diff = round(s_qty - b_qty, 2)
        pct = round((diff / b_qty * 100.0) if b_qty > 0 else 0.0, 2)
        mat_diffs.append({
            "material_code": code,
            "material_name": (sim_mat_by_code.get(code) or base_mat_map.get(code))["material_name"],
            "unit": (sim_mat_by_code.get(code) or base_mat_map.get(code))["unit"],
            "baseline_qty": b_qty,
            "scenario_qty": s_qty,
            "delta_qty": diff,
            "delta_pct": pct,
        })

    results_payload = {
        "baseline": {
            "quantities": {"concrete_m3": base_conc, "masonry_m3": base_mas, "finishing_m2": base_fin, "formwork_m2": base_fw},
            "grand_total": baseline_cost,
            "total_carbon_kgco2e": base_carbon,
        },
        "scenario": {
            "quantities": sim["quantities"],
            "grand_total": scenario_cost,
            "total_carbon_kgco2e": sim["total_carbon_kgco2e"],
        },
        "quantity_deltas": {
            "concrete_m3": round(sim["quantities"]["concrete_m3"] - base_conc, 3),
            "masonry_m3": round(sim["quantities"]["masonry_m3"] - base_mas, 3),
            "finishing_m2": round(sim["quantities"]["finishing_m2"] - base_fin, 3),
            "formwork_m2": round(sim["quantities"]["formwork_m2"] - base_fw, 3),
        },
        "material_comparisons": mat_diffs,
        "carbon_delta_kgco2e": round(sim["total_carbon_kgco2e"] - base_carbon, 2),
    }

    scen = Scenario(
        project_id=project_id,
        name=name,
        description=description,
        baseline_cost=baseline_cost,
        scenario_cost=scenario_cost,
        cost_delta=cost_delta,
        cost_delta_pct=cost_delta_pct,
        results_json=results_payload,
    )
    db.add(scen)
    db.flush()

    for ch in changes:
        db.add(
            ScenarioChange(
                scenario_id=scen.id,
                parameter_type=ch["parameter_type"],
                target_scope=ch.get("target_scope", "all"),
                original_value=str(ch.get("original_value", "")),
                new_value=str(ch["new_value"]),
                notes=ch.get("notes", ""),
            )
        )
    db.flush()
    db.refresh(scen)
    return scen
