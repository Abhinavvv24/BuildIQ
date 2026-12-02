"""Reusable Material Calculation Engine with configurable assumptions, wastage, and WHY? traces.

Pipeline: Base Engineering Quantity -> Material Conversion -> Wastage Adjustment -> Final Material Requirement.
All assumptions are stored in DB (global defaults + project-specific overrides) and labeled as indicative.
"""

from __future__ import annotations

import math
from typing import Any
from sqlalchemy.orm import Session

from app.models import (
    BuildingElement,
    CalculationTrace,
    Material,
    MaterialAssumption,
    MaterialCalculation,
    QuantityCalculation,
    WastageAssumption,
)
from app.services.trace_service import create_trace


DEFAULT_ASSUMPTIONS: list[dict[str, Any]] = [
    {"category": "concrete", "key": "concrete_dry_volume_factor", "label": "Concrete Dry Volume Factor", "value": "1.54", "numeric_value": 1.54, "unit": "factor", "description": "Indicative wet-to-dry volume bulking/void factor for concrete batching."},
    {"category": "concrete", "key": "cement_density_kg_m3", "label": "Cement Bulk Density", "value": "1440", "numeric_value": 1440.0, "unit": "kg/m3", "description": "Indicative loose bulk density of OPC/PPC cement."},
    {"category": "concrete", "key": "cement_bag_weight_kg", "label": "Cement Bag Weight", "value": "50", "numeric_value": 50.0, "unit": "kg/bag", "description": "Standard cement bag weight."},
    {"category": "concrete", "key": "mix_ratio_M10", "label": "M10 Nominal Mix Ratio (C:S:A)", "value": "1:3:6", "numeric_value": None, "unit": "ratio", "description": "Indicative nominal mix for M10 PCC bedding."},
    {"category": "concrete", "key": "mix_ratio_M15", "label": "M15 Nominal Mix Ratio (C:S:A)", "value": "1:2:4", "numeric_value": None, "unit": "ratio", "description": "Indicative nominal mix for M15 PCC."},
    {"category": "concrete", "key": "mix_ratio_M20", "label": "M20 Mix Ratio (C:S:A)", "value": "1:1.5:3", "numeric_value": None, "unit": "ratio", "description": "Indicative volumetric equivalent for M20 RCC; verify against mix design."},
    {"category": "concrete", "key": "mix_ratio_M25", "label": "M25 Mix Ratio (C:S:A)", "value": "1:1:2", "numeric_value": None, "unit": "ratio", "description": "Indicative volumetric equivalent for M25 RCC; verify against mix design."},
    {"category": "concrete", "key": "mix_ratio_M30", "label": "M30 Mix Ratio (C:S:A)", "value": "1:0.75:1.5", "numeric_value": None, "unit": "ratio", "description": "Indicative volumetric proxy for M30 RCC; design mix required for execution."},
    {"category": "masonry", "key": "mortar_dry_volume_factor", "label": "Mortar Dry Volume Factor", "value": "1.33", "numeric_value": 1.33, "unit": "factor", "description": "Indicative wet-to-dry factor for cement-sand mortar."},
    {"category": "masonry", "key": "brick_length_m", "label": "Modular Brick Length", "value": "0.19", "numeric_value": 0.19, "unit": "m", "description": "Indicative modular brick length (without mortar)."},
    {"category": "masonry", "key": "brick_width_m", "label": "Modular Brick Width", "value": "0.09", "numeric_value": 0.09, "unit": "m", "description": "Indicative modular brick width (without mortar)."},
    {"category": "masonry", "key": "brick_height_m", "label": "Modular Brick Height", "value": "0.09", "numeric_value": 0.09, "unit": "m", "description": "Indicative modular brick height (without mortar)."},
    {"category": "masonry", "key": "mortar_joint_m", "label": "Masonry Mortar Joint Thickness", "value": "0.01", "numeric_value": 0.01, "unit": "m", "description": "Indicative mortar joint thickness (10 mm)."},
    {"category": "masonry", "key": "block_length_m", "label": "Concrete/AAC Block Length", "value": "0.40", "numeric_value": 0.40, "unit": "m", "description": "Indicative masonry block length (without mortar)."},
    {"category": "masonry", "key": "block_width_m", "label": "Concrete/AAC Block Width", "value": "0.20", "numeric_value": 0.20, "unit": "m", "description": "Indicative masonry block width/thickness."},
    {"category": "masonry", "key": "block_height_m", "label": "Concrete/AAC Block Height", "value": "0.20", "numeric_value": 0.20, "unit": "m", "description": "Indicative masonry block height."},
    {"category": "finishing", "key": "plaster_unevenness_factor", "label": "Plaster Surface Wastage/Joint Factor", "value": "1.20", "numeric_value": 1.20, "unit": "factor", "description": "Indicative allowance for masonry joint filling & surface unevenness."},
    {"category": "finishing", "key": "tile_length_m", "label": "Default Floor/Wall Tile Length", "value": "0.60", "numeric_value": 0.60, "unit": "m", "description": "Indicative 600 mm tile length (override per element if needed)."},
    {"category": "finishing", "key": "tile_width_m", "label": "Default Floor/Wall Tile Width", "value": "0.60", "numeric_value": 0.60, "unit": "m", "description": "Indicative 600 mm tile width."},
    {"category": "finishing", "key": "tile_adhesive_kg_per_m2", "label": "Tile Adhesive Consumption", "value": "4.5", "numeric_value": 4.5, "unit": "kg/m2", "description": "Indicative polymer-modified tile adhesive spread rate (~3-4 mm bed)."},
    {"category": "finishing", "key": "paint_coverage_m2_per_l", "label": "Finish Paint Coverage (per coat)", "value": "12.0", "numeric_value": 12.0, "unit": "m2/L", "description": "Indicative emulsion paint spreading rate per coat."},
    {"category": "finishing", "key": "primer_coverage_m2_per_l", "label": "Primer Coverage (per coat)", "value": "14.0", "numeric_value": 14.0, "unit": "m2/L", "description": "Indicative wall primer spreading rate per coat."},
    {"category": "finishing", "key": "waterproofing_kg_per_m2", "label": "Waterproofing Coating Consumption", "value": "1.8", "numeric_value": 1.8, "unit": "kg/m2", "description": "Indicative 2-coat acrylic/cementitious waterproofing consumption."},
]

DEFAULT_WASTAGE: list[dict[str, Any]] = [
    {"material_code": "cement", "material_name": "Cement (50 kg bags)", "wastage_pct": 3.0, "rationale": "Handling, transit & storage loss allowance (indicative)"},
    {"material_code": "sand", "material_name": "Fine Aggregate / River Sand", "wastage_pct": 5.0, "rationale": "Stockpile & screening loss allowance (indicative)"},
    {"material_code": "coarse_aggregate", "material_name": "Coarse Aggregate (20mm/10mm)", "wastage_pct": 5.0, "rationale": "Handling & stockpile base loss (indicative)"},
    {"material_code": "bricks", "material_name": "Modular Clay Bricks", "wastage_pct": 5.0, "rationale": "Breakage & cutting waste allowance (indicative)"},
    {"material_code": "blocks", "material_name": "Concrete / AAC Blocks", "wastage_pct": 4.0, "rationale": "Breakage & cut-piece allowance (indicative)"},
    {"material_code": "plaster_cement", "material_name": "Plaster Cement (50 kg bags)", "wastage_pct": 3.0, "rationale": "Mixing & rebound loss (indicative)"},
    {"material_code": "plaster_sand", "material_name": "Plaster Fine Sand", "wastage_pct": 5.0, "rationale": "Screening & rebound loss (indicative)"},
    {"material_code": "tiles", "material_name": "Ceramic / Vitrified Tiles", "wastage_pct": 7.0, "rationale": "Perimeter cutting & breakage allowance (indicative)"},
    {"material_code": "tile_adhesive", "material_name": "Polymer Tile Adhesive", "wastage_pct": 4.0, "rationale": "Trowel & bucket residue allowance (indicative)"},
    {"material_code": "paint", "material_name": "Interior/Exterior Emulsion Paint", "wastage_pct": 5.0, "rationale": "Roller & surface absorption allowance (indicative)"},
    {"material_code": "primer", "material_name": "Wall Primer", "wastage_pct": 5.0, "rationale": "Surface porosity & application loss (indicative)"},
    {"material_code": "waterproofing_compound", "material_name": "Waterproofing Compound", "wastage_pct": 4.0, "rationale": "Brush/container residue allowance (indicative)"},
    {"material_code": "reinforcement_steel", "material_name": "Reinforcement Steel (TMT)", "wastage_pct": 3.0, "rationale": "Bar cutting & rolling margin allowance (indicative)"},
]

DEFAULT_MATERIALS_CATALOG: list[dict[str, Any]] = [
    {"code": "cement", "name": "Cement (50 kg bags)", "category": "binder", "unit": "bags", "default_wastage_pct": 3.0, "density_kg_per_m3": 1440.0, "unit_weight_kg": 50.0},
    {"code": "sand", "name": "Fine Aggregate / Sand", "category": "aggregate", "unit": "m3", "default_wastage_pct": 5.0, "density_kg_per_m3": 1600.0, "unit_weight_kg": None},
    {"code": "coarse_aggregate", "name": "Coarse Aggregate", "category": "aggregate", "unit": "m3", "default_wastage_pct": 5.0, "density_kg_per_m3": 1550.0, "unit_weight_kg": None},
    {"code": "bricks", "name": "Modular Bricks", "category": "masonry_unit", "unit": "nos", "default_wastage_pct": 5.0, "density_kg_per_m3": 1800.0, "unit_weight_kg": 3.2},
    {"code": "blocks", "name": "Masonry Blocks", "category": "masonry_unit", "unit": "nos", "default_wastage_pct": 4.0, "density_kg_per_m3": 700.0, "unit_weight_kg": 11.2},
    {"code": "plaster_cement", "name": "Plaster Cement (50 kg bags)", "category": "binder", "unit": "bags", "default_wastage_pct": 3.0, "density_kg_per_m3": 1440.0, "unit_weight_kg": 50.0},
    {"code": "plaster_sand", "name": "Plaster Fine Sand", "category": "aggregate", "unit": "m3", "default_wastage_pct": 5.0, "density_kg_per_m3": 1600.0, "unit_weight_kg": None},
    {"code": "tiles", "name": "Floor / Wall Tiles", "category": "finishing", "unit": "nos", "default_wastage_pct": 7.0, "density_kg_per_m3": None, "unit_weight_kg": None},
    {"code": "tile_adhesive", "name": "Tile Adhesive", "category": "finishing", "unit": "kg", "default_wastage_pct": 4.0, "density_kg_per_m3": None, "unit_weight_kg": 1.0},
    {"code": "paint", "name": "Emulsion Paint", "category": "finishing", "unit": "L", "default_wastage_pct": 5.0, "density_kg_per_m3": None, "unit_weight_kg": 1.3},
    {"code": "primer", "name": "Wall Primer", "category": "finishing", "unit": "L", "default_wastage_pct": 5.0, "density_kg_per_m3": None, "unit_weight_kg": 1.25},
    {"code": "waterproofing_compound", "name": "Waterproofing Compound", "category": "chemical", "unit": "kg", "default_wastage_pct": 4.0, "density_kg_per_m3": None, "unit_weight_kg": 1.0},
    {"code": "reinforcement_steel", "name": "Reinforcement Steel (TMT)", "category": "reinforcement", "unit": "kg", "default_wastage_pct": 3.0, "density_kg_per_m3": 7850.0, "unit_weight_kg": 1.0},
]


def ensure_default_assumptions(db: Session) -> None:
    """Seed global materials, material assumptions, and wastage defaults idempotently."""
    for item in DEFAULT_MATERIALS_CATALOG:
        if not db.query(Material).filter(Material.code == item["code"]).first():
            db.add(Material(**item))

    for item in DEFAULT_ASSUMPTIONS:
        exists = (
            db.query(MaterialAssumption)
            .filter(MaterialAssumption.project_id.is_(None), MaterialAssumption.key == item["key"])
            .first()
        )
        if not exists:
            db.add(MaterialAssumption(project_id=None, is_indicative=True, **item))

    for item in DEFAULT_WASTAGE:
        exists = (
            db.query(WastageAssumption)
            .filter(WastageAssumption.project_id.is_(None), WastageAssumption.material_code == item["material_code"])
            .first()
        )
        if not exists:
            db.add(WastageAssumption(project_id=None, is_indicative=True, **item))
    db.flush()


def get_effective_assumptions(db: Session, project_id: int | None) -> dict[str, MaterialAssumption]:
    """Merge global default assumptions with project-specific overrides."""
    ensure_default_assumptions(db)
    globals_list = db.query(MaterialAssumption).filter(MaterialAssumption.project_id.is_(None)).all()
    merged: dict[str, MaterialAssumption] = {a.key: a for a in globals_list}
    if project_id is not None:
        overrides = db.query(MaterialAssumption).filter(MaterialAssumption.project_id == project_id).all()
        for ov in overrides:
            merged[ov.key] = ov
    return merged


def get_effective_wastage(db: Session, project_id: int | None) -> dict[str, WastageAssumption]:
    """Merge global wastage percentages with project-specific overrides."""
    ensure_default_assumptions(db)
    globals_list = db.query(WastageAssumption).filter(WastageAssumption.project_id.is_(None)).all()
    merged: dict[str, WastageAssumption] = {w.material_code: w for w in globals_list}
    if project_id is not None:
        overrides = db.query(WastageAssumption).filter(WastageAssumption.project_id == project_id).all()
        for ov in overrides:
            merged[ov.material_code] = ov
    return merged


def _parse_ratio(ratio_str: str) -> list[float]:
    parts = [float(p.strip()) for p in ratio_str.split(":") if p.strip()]
    if len(parts) not in (2, 3) or any(p <= 0 for p in parts):
        raise ValueError(f"Invalid mix ratio '{ratio_str}'. Expected format like '1:1.5:3' or '1:6'.")
    return parts


def _add_material_row(
    db: Session,
    *,
    project_id: int,
    qcalc: QuantityCalculation,
    material_code: str,
    material_name: str,
    base_qty: float,
    unit: str,
    wastage_map: dict[str, WastageAssumption],
    formula: str,
    method: str,
    inputs: dict[str, Any],
    steps: list[dict[str, Any]],
    assumptions: dict[str, Any],
    basis: str,
) -> MaterialCalculation:
    w_obj = wastage_map.get(material_code)
    w_pct = float(w_obj.wastage_pct) if w_obj else 0.0
    w_qty = base_qty * (w_pct / 100.0)
    final_qty = base_qty + w_qty

    all_steps = list(steps) + [
        {"label": f"Wastage allowance ({w_pct}%)", "expression": f"{base_qty:.4f} × ({w_pct} / 100)", "value": w_qty, "unit": unit},
        {"label": "Final wastage-adjusted requirement", "expression": f"{base_qty:.4f} + {w_qty:.4f}", "value": final_qty, "unit": unit},
    ]

    mcalc = MaterialCalculation(
        project_id=project_id,
        quantity_calc_id=qcalc.id,
        element_id=qcalc.element_id,
        material_code=material_code,
        material_name=material_name,
        source_activity=qcalc.description,
        base_quantity=round(base_qty, 4),
        base_unit=unit,
        wastage_pct=w_pct,
        wastage_quantity=round(w_qty, 4),
        final_quantity=round(final_qty, 4),
        unit=unit,
    )
    db.add(mcalc)
    db.flush()

    trace = create_trace(
        db,
        project_id=project_id,
        entity_type="material",
        entity_id=mcalc.id,
        title=f"{material_name} for {qcalc.description}",
        inputs=inputs,
        formula=f"({formula}) × (1 + {w_pct}/100)",
        calculation_method=method,
        steps=all_steps,
        final_result=final_qty,
        unit=unit,
        assumptions={**assumptions, "wastage_pct": w_pct},
        reference_basis=basis,
        wastage_pct=w_pct,
    )
    mcalc.trace_id = trace.id
    db.flush()
    return mcalc


def recalculate_project_materials(db: Session, project_id: int) -> list[MaterialCalculation]:
    """Convert all QuantityCalculation rows in a project into material requirements with WHY? traces."""
    # Clear old material calculations and their traces
    old_mcalcs = db.query(MaterialCalculation).filter(MaterialCalculation.project_id == project_id).all()
    old_trace_ids = [m.trace_id for m in old_mcalcs if m.trace_id]
    for om in old_mcalcs:
        db.delete(om)
    if old_trace_ids:
        db.query(CalculationTrace).filter(CalculationTrace.id.in_(old_trace_ids)).delete(synchronize_session=False)
    db.flush()

    assump_map = get_effective_assumptions(db, project_id)
    wastage_map = get_effective_wastage(db, project_id)

    def num_assump(key: str, fallback: float) -> float:
        a = assump_map.get(key)
        if a and a.numeric_value is not None:
            return float(a.numeric_value)
        if a:
            try:
                return float(a.value)
            except ValueError:
                return fallback
        return fallback

    def str_assump(key: str, fallback: str) -> str:
        a = assump_map.get(key)
        return a.value if a else fallback

    qcalcs = db.query(QuantityCalculation).filter(QuantityCalculation.project_id == project_id).order_by(QuantityCalculation.id).all()
    elements_by_id = {
        e.id: e
        for e in db.query(BuildingElement).filter(BuildingElement.project_id == project_id).all()
    }

    created: list[MaterialCalculation] = []
    dry_concrete_factor = num_assump("concrete_dry_volume_factor", 1.54)
    cement_density = num_assump("cement_density_kg_m3", 1440.0)
    bag_weight = num_assump("cement_bag_weight_kg", 50.0)
    dry_mortar_factor = num_assump("mortar_dry_volume_factor", 1.33)

    for qc in qcalcs:
        el = elements_by_id.get(qc.element_id)
        extra = (el.extra_params or {}) if el else {}
        qty = float(qc.net_quantity)
        if qty <= 0:
            continue

        if qc.activity_type in ("rcc", "pcc"):
            grade = (el.concrete_grade if el else None) or ("M10" if qc.activity_type == "pcc" else "M20")
            if qc.activity_type == "pcc":
                grade = str(extra.get("pcc_grade", "M10"))
            ratio_key = f"mix_ratio_{grade}"
            ratio_str = str_assump(ratio_key, "1:1.5:3" if qc.activity_type == "rcc" else "1:3:6")
            c_part, s_part, a_part = _parse_ratio(ratio_str)
            total_parts = c_part + s_part + a_part
            dry_vol = qty * dry_concrete_factor

            cem_vol = dry_vol * (c_part / total_parts)
            cem_kg = cem_vol * cement_density
            cem_bags = cem_kg / bag_weight
            sand_vol = dry_vol * (s_part / total_parts)
            agg_vol = dry_vol * (a_part / total_parts)

            common_inputs = {
                "wet_concrete_volume_m3": qty,
                "grade": grade,
                "mix_ratio": ratio_str,
                "dry_volume_factor": dry_concrete_factor,
                "cement_density_kg_m3": cement_density,
                "bag_weight_kg": bag_weight,
            }
            created.append(_add_material_row(
                db,
                project_id=project_id,
                qcalc=qc,
                material_code="cement",
                material_name="Cement (50 kg bags)",
                base_qty=cem_bags,
                unit="bags",
                wastage_map=wastage_map,
                formula=f"({qty} × {dry_concrete_factor} × ({c_part}/{total_parts}) × {cement_density}) / {bag_weight}",
                method="Volumetric Dry-Volume Mix Proportioning (Indicative)",
                inputs=common_inputs,
                steps=[
                    {"label": "Dry concrete volume", "expression": f"{qty} × {dry_concrete_factor}", "value": dry_vol, "unit": "m3"},
                    {"label": "Cement absolute volume", "expression": f"{dry_vol:.4f} × ({c_part} / {total_parts})", "value": cem_vol, "unit": "m3"},
                    {"label": "Cement mass", "expression": f"{cem_vol:.4f} × {cement_density}", "value": cem_kg, "unit": "kg"},
                    {"label": "Base cement bags", "expression": f"{cem_kg:.2f} / {bag_weight}", "value": cem_bags, "unit": "bags"},
                ],
                assumptions={"grade": grade, "mix_ratio": ratio_str, "dry_volume_factor": dry_concrete_factor, "indicative": True},
                basis="Indicative volumetric batching conversion; design mix proportions govern site batching.",
            ))
            created.append(_add_material_row(
                db,
                project_id=project_id,
                qcalc=qc,
                material_code="sand",
                material_name="Fine Aggregate / Sand",
                base_qty=sand_vol,
                unit="m3",
                wastage_map=wastage_map,
                formula=f"{qty} × {dry_concrete_factor} × ({s_part}/{total_parts})",
                method="Volumetric Dry-Volume Sand Proportion",
                inputs=common_inputs,
                steps=[
                    {"label": "Dry concrete volume", "expression": f"{qty} × {dry_concrete_factor}", "value": dry_vol, "unit": "m3"},
                    {"label": "Base sand volume", "expression": f"{dry_vol:.4f} × ({s_part} / {total_parts})", "value": sand_vol, "unit": "m3"},
                ],
                assumptions={"grade": grade, "mix_ratio": ratio_str, "dry_volume_factor": dry_concrete_factor},
                basis="Indicative volumetric sand conversion from wet concrete volume.",
            ))
            created.append(_add_material_row(
                db,
                project_id=project_id,
                qcalc=qc,
                material_code="coarse_aggregate",
                material_name="Coarse Aggregate",
                base_qty=agg_vol,
                unit="m3",
                wastage_map=wastage_map,
                formula=f"{qty} × {dry_concrete_factor} × ({a_part}/{total_parts})",
                method="Volumetric Dry-Volume Coarse Aggregate Proportion",
                inputs=common_inputs,
                steps=[
                    {"label": "Dry concrete volume", "expression": f"{qty} × {dry_concrete_factor}", "value": dry_vol, "unit": "m3"},
                    {"label": "Base coarse aggregate volume", "expression": f"{dry_vol:.4f} × ({a_part} / {total_parts})", "value": agg_vol, "unit": "m3"},
                ],
                assumptions={"grade": grade, "mix_ratio": ratio_str, "dry_volume_factor": dry_concrete_factor},
                basis="Indicative volumetric aggregate conversion from wet concrete volume.",
            ))

        elif qc.activity_type == "masonry":
            unit_kind = str(extra.get("masonry_unit", "block" if (el and el.element_type == "block_masonry") else "brick")).lower()
            joint = num_assump("mortar_joint_m", 0.01)
            if unit_kind == "block":
                uL = float(extra.get("unit_length_m", num_assump("block_length_m", 0.40)))
                uW = float(extra.get("unit_width_m", num_assump("block_width_m", 0.20)))
                uH = float(extra.get("unit_height_m", num_assump("block_height_m", 0.20)))
                m_code, m_name = "blocks", "Masonry Blocks"
            else:
                uL = float(extra.get("unit_length_m", num_assump("brick_length_m", 0.19)))
                uW = float(extra.get("unit_width_m", num_assump("brick_width_m", 0.09)))
                uH = float(extra.get("unit_height_m", num_assump("brick_height_m", 0.09)))
                m_code, m_name = "bricks", "Modular Bricks"

            vol_with_mortar = (uL + joint) * (uW + joint) * (uH + joint)
            vol_net_unit = uL * uW * uH
            units_count = qty / vol_with_mortar
            wet_mortar = max(0.0, qty - (units_count * vol_net_unit))
            dry_mortar = wet_mortar * dry_mortar_factor

            mortar_ratio_str = (el.mortar_ratio if el and el.mortar_ratio else "1:6")
            mc_part, ms_part = _parse_ratio(mortar_ratio_str)[:2]
            m_total = mc_part + ms_part
            m_cem_bags = (dry_mortar * (mc_part / m_total) * cement_density) / bag_weight
            m_sand_vol = dry_mortar * (ms_part / m_total)

            created.append(_add_material_row(
                db,
                project_id=project_id,
                qcalc=qc,
                material_code=m_code,
                material_name=m_name,
                base_qty=units_count,
                unit="nos",
                wastage_map=wastage_map,
                formula=f"{qty} / (({uL}+{joint}) × ({uW}+{joint}) × ({uH}+{joint}))",
                method="Modular Masonry Unit + Mortar Joint Volume Method",
                inputs={"masonry_volume_m3": qty, "unit_dims_m": [uL, uW, uH], "mortar_joint_m": joint},
                steps=[
                    {"label": "Unit volume with mortar joint", "expression": f"({uL}+{joint}) × ({uW}+{joint}) × ({uH}+{joint})", "value": vol_with_mortar, "unit": "m3"},
                    {"label": f"Base {m_code} count", "expression": f"{qty} / {vol_with_mortar:.6f}", "value": units_count, "unit": "nos"},
                ],
                assumptions={"unit_dimensions_m": f"{uL}×{uW}×{uH}", "mortar_joint_m": joint},
                basis="Volume division by nominal unit size including mortar joint.",
            ))
            created.append(_add_material_row(
                db,
                project_id=project_id,
                qcalc=qc,
                material_code="cement",
                material_name="Cement (50 kg bags)",
                base_qty=m_cem_bags,
                unit="bags",
                wastage_map=wastage_map,
                formula=f"({wet_mortar:.4f} × {dry_mortar_factor} × ({mc_part}/{m_total}) × {cement_density}) / {bag_weight}",
                method="Net Mortar Void Volume -> Dry Mortar -> Cement Bags",
                inputs={"masonry_volume_m3": qty, "wet_mortar_m3": round(wet_mortar, 4), "mortar_ratio": mortar_ratio_str, "dry_mortar_factor": dry_mortar_factor},
                steps=[
                    {"label": "Wet mortar volume", "expression": f"{qty} - ({units_count:.1f} × {vol_net_unit:.6f})", "value": wet_mortar, "unit": "m3"},
                    {"label": "Dry mortar volume", "expression": f"{wet_mortar:.4f} × {dry_mortar_factor}", "value": dry_mortar, "unit": "m3"},
                    {"label": "Base mortar cement bags", "expression": f"({dry_mortar:.4f} × ({mc_part}/{m_total}) × {cement_density}) / {bag_weight}", "value": m_cem_bags, "unit": "bags"},
                ],
                assumptions={"mortar_ratio": mortar_ratio_str, "dry_mortar_factor": dry_mortar_factor},
                basis="Masonry mortar derived from net volume minus solid masonry units.",
            ))
            created.append(_add_material_row(
                db,
                project_id=project_id,
                qcalc=qc,
                material_code="sand",
                material_name="Fine Aggregate / Sand",
                base_qty=m_sand_vol,
                unit="m3",
                wastage_map=wastage_map,
                formula=f"{wet_mortar:.4f} × {dry_mortar_factor} × ({ms_part}/{m_total})",
                method="Net Mortar Void Volume -> Dry Mortar -> Sand Volume",
                inputs={"wet_mortar_m3": round(wet_mortar, 4), "mortar_ratio": mortar_ratio_str, "dry_mortar_factor": dry_mortar_factor},
                steps=[
                    {"label": "Dry mortar volume", "expression": f"{wet_mortar:.4f} × {dry_mortar_factor}", "value": dry_mortar, "unit": "m3"},
                    {"label": "Base mortar sand volume", "expression": f"{dry_mortar:.4f} × ({ms_part} / {m_total})", "value": m_sand_vol, "unit": "m3"},
                ],
                assumptions={"mortar_ratio": mortar_ratio_str, "dry_mortar_factor": dry_mortar_factor},
                basis="Sand component of masonry bedding mortar.",
            ))

        elif qc.activity_type == "plaster":
            plaster_t_m = float(extra.get("plaster_thickness_mm", 12.0 if (el and el.element_type == "internal_plaster") else 18.0)) / 1000.0
            uneven = num_assump("plaster_unevenness_factor", 1.20)
            wet_plaster = qty * plaster_t_m * uneven
            dry_plaster = wet_plaster * dry_mortar_factor
            p_ratio = (el.mortar_ratio if el and el.mortar_ratio else "1:4")
            pc, ps = _parse_ratio(p_ratio)[:2]
            ptotal = pc + ps
            p_cem_bags = (dry_plaster * (pc / ptotal) * cement_density) / bag_weight
            p_sand_vol = dry_plaster * (ps / ptotal)

            created.append(_add_material_row(
                db,
                project_id=project_id,
                qcalc=qc,
                material_code="plaster_cement",
                material_name="Plaster Cement (50 kg bags)",
                base_qty=p_cem_bags,
                unit="bags",
                wastage_map=wastage_map,
                formula=f"({qty} × {plaster_t_m} × {uneven} × {dry_mortar_factor} × ({pc}/{ptotal}) × {cement_density}) / {bag_weight}",
                method="Plaster Surface Area × Thickness × Joint Factor × Dry Mortar Factor",
                inputs={"plaster_area_m2": qty, "thickness_m": plaster_t_m, "unevenness_factor": uneven, "dry_mortar_factor": dry_mortar_factor, "mortar_ratio": p_ratio},
                steps=[
                    {"label": "Wet plaster mortar (with joint/uneven factor)", "expression": f"{qty} × {plaster_t_m} × {uneven}", "value": wet_plaster, "unit": "m3"},
                    {"label": "Dry mortar volume", "expression": f"{wet_plaster:.4f} × {dry_mortar_factor}", "value": dry_plaster, "unit": "m3"},
                    {"label": "Base plaster cement bags", "expression": f"({dry_plaster:.4f} × ({pc}/{ptotal}) × {cement_density}) / {bag_weight}", "value": p_cem_bags, "unit": "bags"},
                ],
                assumptions={"mortar_ratio": p_ratio, "plaster_thickness_mm": plaster_t_m * 1000, "unevenness_factor": uneven},
                basis="Indicative plaster mortar conversion including wall unevenness factor.",
            ))
            created.append(_add_material_row(
                db,
                project_id=project_id,
                qcalc=qc,
                material_code="plaster_sand",
                material_name="Plaster Fine Sand",
                base_qty=p_sand_vol,
                unit="m3",
                wastage_map=wastage_map,
                formula=f"{dry_plaster:.4f} × ({ps}/{ptotal})",
                method="Dry Plaster Mortar -> Fine Sand Volume",
                inputs={"dry_plaster_m3": round(dry_plaster, 4), "mortar_ratio": p_ratio},
                steps=[
                    {"label": "Base plaster sand volume", "expression": f"{dry_plaster:.4f} × ({ps} / {ptotal})", "value": p_sand_vol, "unit": "m3"},
                ],
                assumptions={"mortar_ratio": p_ratio},
                basis="Sand component of plaster mortar.",
            ))

        elif qc.activity_type in ("flooring", "tiling"):
            tL = float(extra.get("tile_length_mm", num_assump("tile_length_m", 0.60) * 1000.0)) / 1000.0
            tW = float(extra.get("tile_width_mm", num_assump("tile_width_m", 0.60) * 1000.0)) / 1000.0
            tile_area = tL * tW
            tiles_count = qty / tile_area
            created.append(_add_material_row(
                db,
                project_id=project_id,
                qcalc=qc,
                material_code="tiles",
                material_name="Floor / Wall Tiles",
                base_qty=tiles_count,
                unit="nos",
                wastage_map=wastage_map,
                formula=f"{qty} / ({tL} × {tW})",
                method="Net Area / Single Tile Area",
                inputs={"area_m2": qty, "tile_length_m": tL, "tile_width_m": tW},
                steps=[
                    {"label": "Single tile area", "expression": f"{tL} × {tW}", "value": tile_area, "unit": "m2"},
                    {"label": "Base tile count", "expression": f"{qty} / {tile_area:.4f}", "value": tiles_count, "unit": "nos"},
                ],
                assumptions={"tile_dimensions_m": f"{tL}×{tW}"},
                basis="Area coverage divided by tile plan area plus cutting wastage.",
            ))
            fixing_method = str(extra.get("fixing_method", "adhesive")).lower()
            if fixing_method == "mortar":
                bed_t = float(extra.get("bed_thickness_mm", 20.0)) / 1000.0
                dry_bed = qty * bed_t * dry_mortar_factor
                bc, bs = _parse_ratio("1:4")[:2]
                bt = bc + bs
                cem_b = (dry_bed * (bc / bt) * cement_density) / bag_weight
                sand_b = dry_bed * (bs / bt)
                created.append(_add_material_row(
                    db, project_id=project_id, qcalc=qc, material_code="cement", material_name="Cement (50 kg bags)",
                    base_qty=cem_b, unit="bags", wastage_map=wastage_map,
                    formula=f"({qty} × {bed_t} × {dry_mortar_factor} × ({bc}/{bt}) × {cement_density}) / {bag_weight}",
                    method="1:4 Cement-Sand Bedding Mortar Conversion",
                    inputs={"area_m2": qty, "bed_thickness_m": bed_t, "mortar_ratio": "1:4"},
                    steps=[{"label": "Dry mortar bed volume", "expression": f"{qty} × {bed_t} × {dry_mortar_factor}", "value": dry_bed, "unit": "m3"}],
                    assumptions={"fixing_method": "mortar", "bed_thickness_mm": bed_t * 1000},
                    basis="Cement-sand bedding under flooring.",
                ))
                created.append(_add_material_row(
                    db, project_id=project_id, qcalc=qc, material_code="sand", material_name="Fine Aggregate / Sand",
                    base_qty=sand_b, unit="m3", wastage_map=wastage_map,
                    formula=f"{dry_bed:.4f} × ({bs}/{bt})",
                    method="1:4 Bedding Mortar Sand Conversion",
                    inputs={"dry_bed_m3": round(dry_bed, 4)},
                    steps=[{"label": "Base bedding sand", "expression": f"{dry_bed:.4f} × ({bs}/{bt})", "value": sand_b, "unit": "m3"}],
                    assumptions={"fixing_method": "mortar"},
                    basis="Sand component for flooring bedding mortar.",
                ))
            else:
                adh_rate = float(extra.get("adhesive_kg_per_m2", num_assump("tile_adhesive_kg_per_m2", 4.5)))
                adh_kg = qty * adh_rate
                created.append(_add_material_row(
                    db,
                    project_id=project_id,
                    qcalc=qc,
                    material_code="tile_adhesive",
                    material_name="Tile Adhesive",
                    base_qty=adh_kg,
                    unit="kg",
                    wastage_map=wastage_map,
                    formula=f"{qty} × {adh_rate}",
                    method="Area × Adhesive Coverage Rate (kg/m²)",
                    inputs={"area_m2": qty, "adhesive_kg_per_m2": adh_rate},
                    steps=[{"label": "Base adhesive requirement", "expression": f"{qty} × {adh_rate}", "value": adh_kg, "unit": "kg"}],
                    assumptions={"fixing_method": "adhesive", "adhesive_kg_per_m2": adh_rate},
                    basis="Indicative polymer tile adhesive spread rate.",
                ))

        elif qc.activity_type == "painting":
            coats = int(extra.get("coats", 2))
            primer_coats = int(extra.get("primer_coats", 1))
            paint_cov = float(extra.get("paint_coverage_m2_per_l", num_assump("paint_coverage_m2_per_l", 12.0)))
            primer_cov = float(extra.get("primer_coverage_m2_per_l", num_assump("primer_coverage_m2_per_l", 14.0)))
            paint_l = (qty * coats) / paint_cov
            created.append(_add_material_row(
                db,
                project_id=project_id,
                qcalc=qc,
                material_code="paint",
                material_name="Emulsion Paint",
                base_qty=paint_l,
                unit="L",
                wastage_map=wastage_map,
                formula=f"({qty} × {coats}) / {paint_cov}",
                method="(Net Area × Coats) / Coverage Rate",
                inputs={"area_m2": qty, "coats": coats, "coverage_m2_per_l": paint_cov},
                steps=[{"label": "Base paint litres", "expression": f"({qty} × {coats}) / {paint_cov}", "value": paint_l, "unit": "L"}],
                assumptions={"coats": coats, "coverage_m2_per_l": paint_cov},
                basis="Indicative paint consumption per manufacturer spread assumptions.",
            ))
            if primer_coats > 0:
                primer_l = (qty * primer_coats) / primer_cov
                created.append(_add_material_row(
                    db,
                    project_id=project_id,
                    qcalc=qc,
                    material_code="primer",
                    material_name="Wall Primer",
                    base_qty=primer_l,
                    unit="L",
                    wastage_map=wastage_map,
                    formula=f"({qty} × {primer_coats}) / {primer_cov}",
                    method="(Net Area × Primer Coats) / Primer Coverage Rate",
                    inputs={"area_m2": qty, "primer_coats": primer_coats, "primer_coverage_m2_per_l": primer_cov},
                    steps=[{"label": "Base primer litres", "expression": f"({qty} × {primer_coats}) / {primer_cov}", "value": primer_l, "unit": "L"}],
                    assumptions={"primer_coats": primer_coats, "primer_coverage_m2_per_l": primer_cov},
                    basis="Indicative primer consumption.",
                ))

        elif qc.activity_type == "waterproofing":
            wp_rate = float(extra.get("waterproofing_kg_per_m2", num_assump("waterproofing_kg_per_m2", 1.8)))
            wp_kg = qty * wp_rate
            created.append(_add_material_row(
                db,
                project_id=project_id,
                qcalc=qc,
                material_code="waterproofing_compound",
                material_name="Waterproofing Compound",
                base_qty=wp_kg,
                unit="kg",
                wastage_map=wastage_map,
                formula=f"{qty} × {wp_rate}",
                method="Area × Coating Spread Rate (kg/m²)",
                inputs={"area_m2": qty, "consumption_kg_per_m2": wp_rate},
                steps=[{"label": "Base waterproofing material", "expression": f"{qty} × {wp_rate}", "value": wp_kg, "unit": "kg"}],
                assumptions={"consumption_kg_per_m2": wp_rate},
                basis="Indicative 2-coat waterproofing chemical consumption.",
            ))

        elif qc.activity_type == "reinforcement":
            created.append(_add_material_row(
                db,
                project_id=project_id,
                qcalc=qc,
                material_code="reinforcement_steel",
                material_name="Reinforcement Steel (TMT)",
                base_qty=qty,
                unit="kg",
                wastage_map=wastage_map,
                formula=f"{qty}",
                method="Explicit BBS Steel Mass + Cutting/Rolling Wastage",
                inputs={"base_steel_kg": qty},
                steps=[{"label": "Explicit BBS mass", "expression": f"{qty}", "value": qty, "unit": "kg"}],
                assumptions={"source": "Explicitly entered reinforcement element"},
                basis="Direct bar-bending mass plus wastage allowance.",
            ))

    return created


def summarize_project_materials(db: Session, project_id: int) -> list[dict[str, Any]]:
    """Aggregate material calculations by material_code for summaries, procurement, and carbon."""
    rows = db.query(MaterialCalculation).filter(MaterialCalculation.project_id == project_id).all()
    summary: dict[str, dict[str, Any]] = {}
    for r in rows:
        bucket = summary.setdefault(
            r.material_code,
            {
                "material_code": r.material_code,
                "material_name": r.material_name,
                "unit": r.unit,
                "base_quantity": 0.0,
                "wastage_quantity": 0.0,
                "final_quantity": 0.0,
                "effective_wastage_pct": r.wastage_pct,
                "line_count": 0,
            },
        )
        bucket["base_quantity"] += r.base_quantity
        bucket["wastage_quantity"] += r.wastage_quantity
        bucket["final_quantity"] += r.final_quantity
        bucket["line_count"] += 1

    result = []
    for item in summary.values():
        b = item["base_quantity"]
        w = item["wastage_quantity"]
        item["base_quantity"] = round(b, 3)
        item["wastage_quantity"] = round(w, 3)
        item["final_quantity"] = round(item["final_quantity"], 3)
        item["effective_wastage_pct"] = round((w / b * 100.0) if b > 0 else 0.0, 2)
        result.append(item)
    return sorted(result, key=lambda x: x["material_code"])
