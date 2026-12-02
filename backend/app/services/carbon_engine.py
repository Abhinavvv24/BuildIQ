"""Carbon Intelligence Engine: Preliminary Embodied Carbon Estimation (kgCO2e).

All results are explicitly labeled as preliminary embodied-carbon estimates using configurable
indicative emission factors — not verified ISO 14040/EN 15978 lifecycle assessments (LCA).
"""

from __future__ import annotations

from typing import Any
from sqlalchemy.orm import Session

from app.models import CarbonFactor
from app.services.material_engine import summarize_project_materials


DEFAULT_CARBON_FACTORS: list[dict[str, Any]] = [
    {
        "material_code": "cement",
        "material_name": "Cement (50 kg bags)",
        "factor_kgco2e_per_unit": 41.5,  # ~0.83 kgCO2e/kg OPC indicative × 50 kg bag
        "unit": "bags",
        "source": "Indicative Cradle-to-Gate OPC Reference (~0.83 kgCO2e/kg × 50kg bag)",
        "publication_date": "2024-01",
        "geographic_scope": "India / General Indicative",
        "assumptions": "Assumes Ordinary Portland Cement (OPC); PPC/PSC blended cement lowers factor significantly.",
    },
    {
        "material_code": "plaster_cement",
        "material_name": "Plaster Cement (50 kg bags)",
        "factor_kgco2e_per_unit": 41.5,
        "unit": "bags",
        "source": "Indicative Cradle-to-Gate OPC Reference (~0.83 kgCO2e/kg × 50kg bag)",
        "publication_date": "2024-01",
        "geographic_scope": "India / General Indicative",
        "assumptions": "Assumes OPC; PPC lowers embodied carbon.",
    },
    {
        "material_code": "reinforcement_steel",
        "material_name": "Reinforcement Steel (TMT)",
        "factor_kgco2e_per_unit": 2.15,  # per kg indicative
        "unit": "kg",
        "source": "Indicative Cradle-to-Gate Structural Rebar Reference",
        "publication_date": "2024-01",
        "geographic_scope": "India / General Indicative",
        "assumptions": "Indicative mixed-route TMT steel factor; EAF recycled steel is lower.",
    },
    {
        "material_code": "bricks",
        "material_name": "Modular Bricks",
        "factor_kgco2e_per_unit": 0.68,  # per brick (~3.2 kg × ~0.21 kgCO2e/kg)
        "unit": "nos",
        "source": "Indicative Fired Clay Brick Reference",
        "publication_date": "2024-01",
        "geographic_scope": "India / General Indicative",
        "assumptions": "Assumes kiln-fired clay brick (~3.2 kg/brick).",
    },
    {
        "material_code": "blocks",
        "material_name": "Masonry Blocks",
        "factor_kgco2e_per_unit": 2.25,  # per block
        "unit": "nos",
        "source": "Indicative Concrete/AAC Block Reference",
        "publication_date": "2024-01",
        "geographic_scope": "India / General Indicative",
        "assumptions": "Indicative 400×200×200 mm block.",
    },
    {
        "material_code": "sand",
        "material_name": "Fine Aggregate / Sand",
        "factor_kgco2e_per_unit": 8.0,  # ~0.005 kgCO2e/kg × 1600 kg/m3
        "unit": "m3",
        "source": "Indicative Aggregate Extraction Reference",
        "publication_date": "2024-01",
        "geographic_scope": "General Indicative",
        "assumptions": "Excludes long-haul transport variability.",
    },
    {
        "material_code": "plaster_sand",
        "material_name": "Plaster Fine Sand",
        "factor_kgco2e_per_unit": 8.0,
        "unit": "m3",
        "source": "Indicative Aggregate Extraction Reference",
        "publication_date": "2024-01",
        "geographic_scope": "General Indicative",
        "assumptions": "Cradle-to-gate indicative value.",
    },
    {
        "material_code": "coarse_aggregate",
        "material_name": "Coarse Aggregate",
        "factor_kgco2e_per_unit": 12.4,  # ~0.008 kgCO2e/kg × 1550 kg/m3
        "unit": "m3",
        "source": "Indicative Crushed Aggregate Reference",
        "publication_date": "2024-01",
        "geographic_scope": "General Indicative",
        "assumptions": "Crushing energy included; excludes haulage beyond local quarry.",
    },
    {
        "material_code": "tiles",
        "material_name": "Floor / Wall Tiles",
        "factor_kgco2e_per_unit": 4.8,  # per 600x600 tile (~7.2kg × ~0.67 kgCO2e/kg)
        "unit": "nos",
        "source": "Indicative Ceramic/Vitrified Tile Reference",
        "publication_date": "2024-01",
        "geographic_scope": "General Indicative",
        "assumptions": "Indicative 600×600 mm vitrified tile.",
    },
    {
        "material_code": "tile_adhesive",
        "material_name": "Tile Adhesive",
        "factor_kgco2e_per_unit": 0.45,
        "unit": "kg",
        "source": "Indicative Cementitious Adhesive Reference",
        "publication_date": "2024-01",
        "geographic_scope": "General Indicative",
        "assumptions": "Dry-mix polymer-modified mortar.",
    },
    {
        "material_code": "paint",
        "material_name": "Emulsion Paint",
        "factor_kgco2e_per_unit": 3.2,
        "unit": "L",
        "source": "Indicative Waterborne Emulsion Paint Reference",
        "publication_date": "2024-01",
        "geographic_scope": "General Indicative",
        "assumptions": "Water-based architectural coating.",
    },
    {
        "material_code": "primer",
        "material_name": "Wall Primer",
        "factor_kgco2e_per_unit": 2.6,
        "unit": "L",
        "source": "Indicative Architectural Primer Reference",
        "publication_date": "2024-01",
        "geographic_scope": "General Indicative",
        "assumptions": "Water-based primer.",
    },
    {
        "material_code": "waterproofing_compound",
        "material_name": "Waterproofing Compound",
        "factor_kgco2e_per_unit": 1.85,
        "unit": "kg",
        "source": "Indicative Polymer-Cement Waterproofing Reference",
        "publication_date": "2024-01",
        "geographic_scope": "General Indicative",
        "assumptions": "Preliminary cradle-to-gate estimate.",
    },
]


def ensure_default_carbon_factors(db: Session) -> None:
    for item in DEFAULT_CARBON_FACTORS:
        if not db.query(CarbonFactor).filter(CarbonFactor.material_code == item["material_code"]).first():
            db.add(CarbonFactor(**item))
    db.flush()


def calculate_carbon_from_material_summary(db: Session, mat_summary: list[dict[str, Any]]) -> dict[str, Any]:
    ensure_default_carbon_factors(db)
    factors = {f.material_code: f for f in db.query(CarbonFactor).all()}

    breakdown: list[dict[str, Any]] = []
    total_kgco2e = 0.0
    for m in mat_summary:
        code = m["material_code"]
        qty = float(m["final_quantity"])
        cf = factors.get(code)
        factor_val = float(cf.factor_kgco2e_per_unit) if cf else 0.0
        emissions = round(qty * factor_val, 2)
        total_kgco2e += emissions
        breakdown.append({
            "material_code": code,
            "material_name": m["material_name"],
            "quantity": qty,
            "unit": m["unit"],
            "emission_factor": factor_val,
            "emissions_kgco2e": emissions,
            "source": cf.source if cf else "No factor configured",
            "assumptions": cf.assumptions if cf else "",
        })

    for row in breakdown:
        row["share_pct"] = round((row["emissions_kgco2e"] / total_kgco2e * 100.0) if total_kgco2e > 0 else 0.0, 2)

    opportunities = []
    cem_em = sum(r["emissions_kgco2e"] for r in breakdown if r["material_code"] in ("cement", "plaster_cement"))
    if cem_em > 0:
        opportunities.append({
            "title": "Evaluate PPC / Fly-Ash / GGBS Blended Cement Substitution",
            "potential_reduction_kgco2e": round(cem_em * 0.25, 1),
            "notes": "Replacing OPC with blended cement (e.g. 25–30% SCM) can substantially cut binder carbon, subject to structural engineer & concrete mix approval.",
        })
    brk_em = sum(r["emissions_kgco2e"] for r in breakdown if r["material_code"] == "bricks")
    if brk_em > 0:
        opportunities.append({
            "title": "Compare Fly-Ash / AAC Blocks vs Fired Clay Bricks",
            "potential_reduction_kgco2e": round(brk_em * 0.30, 1),
            "notes": "Non-fired masonry units reduce kiln emissions and structural dead load; verify wall thermal/acoustic & structural specs.",
        })

    return {
        "disclaimer": "PRELIMINARY ESTIMATE ONLY — Not a verified lifecycle assessment (LCA) or EPD audit.",
        "total_kgco2e": round(total_kgco2e, 2),
        "total_tonnes_co2e": round(total_kgco2e / 1000.0, 3),
        "breakdown": sorted(breakdown, key=lambda x: x["emissions_kgco2e"], reverse=True),
        "reduction_opportunities": opportunities,
    }


def calculate_project_carbon(db: Session, project_id: int) -> dict[str, Any]:
    mat_summary = summarize_project_materials(db, project_id)
    res = calculate_carbon_from_material_summary(db, mat_summary)
    res["project_id"] = project_id
    return res
