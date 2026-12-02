"""Rate Database and Composite Rate Analysis Engine.

Prevents double-counting by computing item rates either from explicit RateAnalysisLines
(Material + Labour + Equipment + Other) or direct component inputs, clearly distinguishing
indicative sample rates, user-entered rates, and verified external rates.
"""

from __future__ import annotations

from typing import Any
from sqlalchemy.orm import Session

from app.models import RateAnalysisLine, RateHistory, RateRecord


INDICATIVE_GLOBAL_RATES: list[dict[str, Any]] = [
    {
        "item_code": "EXC-01",
        "item_name": "Earthwork in Excavation (Ordinary Soil)",
        "category": "Excavation",
        "description": "Mechanical/manual excavation for foundation trenches and pits up to 2.0m depth including dressing of sides and ramming bottom.",
        "unit": "m3",
        "rate_source": "indicative_sample",
        "notes": "Indicative sample rate for demonstration only; replace with local DSR/contractor quotation.",
        "lines": [
            {"component_type": "labour", "component_name": "Excavation & Dressing Gang", "coefficient": 0.45, "unit": "manday", "unit_rate": 520.0},
            {"component_type": "equipment", "component_name": "Backhoe / Dewatering Allowance", "coefficient": 0.12, "unit": "hr", "unit_rate": 1100.0},
            {"component_type": "other", "component_name": "Shoring & Safety Sundries", "coefficient": 1.0, "unit": "ls", "unit_rate": 24.0},
        ],
    },
    {
        "item_code": "PCC-10",
        "item_name": "Plain Cement Concrete (M10 / 1:3:6)",
        "category": "PCC",
        "description": "Providing and laying PCC M10 levelling course under foundations including compaction and curing.",
        "unit": "m3",
        "rate_source": "indicative_sample",
        "notes": "Indicative composite rate (material + labour + mixer); do not double-count materials separately.",
        "lines": [
            {"component_type": "material", "component_name": "Cement (4.4 bags)", "coefficient": 4.4, "unit": "bags", "unit_rate": 410.0},
            {"component_type": "material", "component_name": "Fine Aggregate / Sand", "coefficient": 0.46, "unit": "m3", "unit_rate": 1650.0},
            {"component_type": "material", "component_name": "Coarse Aggregate (40mm/20mm)", "coefficient": 0.92, "unit": "m3", "unit_rate": 1350.0},
            {"component_type": "labour", "component_name": "Mason & Beldar Mixing/Laying", "coefficient": 1.4, "unit": "manday", "unit_rate": 650.0},
            {"component_type": "equipment", "component_name": "Concrete Mixer & Vibrator", "coefficient": 0.5, "unit": "hr", "unit_rate": 420.0},
        ],
    },
    {
        "item_code": "RCC-M20",
        "item_name": "Reinforced Cement Concrete (M20)",
        "category": "RCC",
        "description": "Providing and laying M20 grade RCC in slabs, beams, columns, footings and staircases (excluding formwork and steel).",
        "unit": "m3",
        "rate_source": "indicative_sample",
        "notes": "Indicative composite RCC placement rate excluding shuttering and reinforcement steel.",
        "lines": [
            {"component_type": "material", "component_name": "Cement (8.0 bags)", "coefficient": 8.0, "unit": "bags", "unit_rate": 410.0},
            {"component_type": "material", "component_name": "River / Manufactured Sand", "coefficient": 0.44, "unit": "m3", "unit_rate": 1750.0},
            {"component_type": "material", "component_name": "Crushed Aggregate (20mm/10mm)", "coefficient": 0.88, "unit": "m3", "unit_rate": 1450.0},
            {"component_type": "labour", "component_name": "Concreting & Curing Crew", "coefficient": 1.8, "unit": "manday", "unit_rate": 680.0},
            {"component_type": "equipment", "component_name": "Mixer, Needle Vibrator & Hoist", "coefficient": 0.8, "unit": "hr", "unit_rate": 550.0},
            {"component_type": "other", "component_name": "Water & Cube Testing Sundries", "coefficient": 1.0, "unit": "ls", "unit_rate": 120.0},
        ],
    },
    {
        "item_code": "RCC-M25",
        "item_name": "Reinforced Cement Concrete (M25)",
        "category": "RCC",
        "description": "Providing and laying M25 grade RCC in structural columns, beams and foundations (excluding formwork and steel).",
        "unit": "m3",
        "rate_source": "indicative_sample",
        "notes": "Indicative composite RCC placement rate excluding shuttering and reinforcement steel.",
        "lines": [
            {"component_type": "material", "component_name": "Cement (11.0 bags)", "coefficient": 11.0, "unit": "bags", "unit_rate": 410.0},
            {"component_type": "material", "component_name": "Fine Aggregate / Sand", "coefficient": 0.39, "unit": "m3", "unit_rate": 1750.0},
            {"component_type": "material", "component_name": "Coarse Aggregate (20mm)", "coefficient": 0.78, "unit": "m3", "unit_rate": 1450.0},
            {"component_type": "labour", "component_name": "Concreting & Curing Crew", "coefficient": 1.9, "unit": "manday", "unit_rate": 680.0},
            {"component_type": "equipment", "component_name": "Mixer, Vibrator & Pump", "coefficient": 0.9, "unit": "hr", "unit_rate": 620.0},
            {"component_type": "other", "component_name": "Admixture & Cube Testing", "coefficient": 1.0, "unit": "ls", "unit_rate": 210.0},
        ],
    },
    {
        "item_code": "STL-FE500",
        "item_name": "Reinforcement Steel (Fe500 TMT)",
        "category": "Reinforcement",
        "description": "Supplying, cutting, bending, binding and placing Fe500 TMT bars as per Bar Bending Schedule.",
        "unit": "kg",
        "rate_source": "indicative_sample",
        "notes": "Measured per kg from explicit BBS input only.",
        "lines": [
            {"component_type": "material", "component_name": "Fe500 TMT Bars (incl. 3% rolling/cutting)", "coefficient": 1.03, "unit": "kg", "unit_rate": 68.0},
            {"component_type": "material", "component_name": "Binding Wire & Cover Blocks", "coefficient": 1.0, "unit": "ls", "unit_rate": 2.2},
            {"component_type": "labour", "component_name": "Bar Bender & Fitter", "coefficient": 0.015, "unit": "manday", "unit_rate": 750.0},
            {"component_type": "equipment", "component_name": "Bar Cutter & Bender", "coefficient": 1.0, "unit": "ls", "unit_rate": 1.5},
        ],
    },
    {
        "item_code": "FWK-01",
        "item_name": "Centering & Shuttering Formwork",
        "category": "Formwork",
        "description": "Steel/plywood shuttering with props, staging and deshuttering for RCC elements.",
        "unit": "m2",
        "rate_source": "indicative_sample",
        "notes": "Indicative composite shuttering hire + erection rate.",
        "lines": [
            {"component_type": "material", "component_name": "Ply/Steel Plate Amortized Hire & Release Oil", "coefficient": 1.0, "unit": "m2", "unit_rate": 185.0},
            {"component_type": "labour", "component_name": "Carpenter & Helper", "coefficient": 0.35, "unit": "manday", "unit_rate": 720.0},
            {"component_type": "equipment", "component_name": "Props & Acrow Spans Hire", "coefficient": 1.0, "unit": "ls", "unit_rate": 45.0},
        ],
    },
    {
        "item_code": "MAS-BRK",
        "item_name": "Brick Masonry in Cement Mortar (1:6)",
        "category": "Masonry",
        "description": "Modular brick masonry in CM 1:6 including scaffolding and curing.",
        "unit": "m3",
        "rate_source": "indicative_sample",
        "notes": "Indicative composite masonry rate.",
        "lines": [
            {"component_type": "material", "component_name": "Modular Clay Bricks", "coefficient": 525.0, "unit": "nos", "unit_rate": 8.0},
            {"component_type": "material", "component_name": "Cement (1.28 bags)", "coefficient": 1.28, "unit": "bags", "unit_rate": 410.0},
            {"component_type": "material", "component_name": "Masonry Sand", "coefficient": 0.27, "unit": "m3", "unit_rate": 1650.0},
            {"component_type": "labour", "component_name": "Mason & Helper", "coefficient": 2.1, "unit": "manday", "unit_rate": 700.0},
            {"component_type": "other", "component_name": "Scaffolding & Curing", "coefficient": 1.0, "unit": "ls", "unit_rate": 180.0},
        ],
    },
    {
        "item_code": "MAS-BLK",
        "item_name": "AAC / Concrete Block Masonry (1:6)",
        "category": "Masonry",
        "description": "Block masonry in CM 1:6 including scaffolding and curing.",
        "unit": "m3",
        "rate_source": "indicative_sample",
        "notes": "Indicative composite block masonry rate.",
        "lines": [
            {"component_type": "material", "component_name": "AAC / Concrete Blocks", "coefficient": 58.0, "unit": "nos", "unit_rate": 62.0},
            {"component_type": "material", "component_name": "Cement (0.85 bags)", "coefficient": 0.85, "unit": "bags", "unit_rate": 410.0},
            {"component_type": "material", "component_name": "Fine Sand", "coefficient": 0.18, "unit": "m3", "unit_rate": 1650.0},
            {"component_type": "labour", "component_name": "Mason & Helper", "coefficient": 1.5, "unit": "manday", "unit_rate": 700.0},
            {"component_type": "other", "component_name": "Scaffolding & Curing", "coefficient": 1.0, "unit": "ls", "unit_rate": 150.0},
        ],
    },
    {
        "item_code": "PLS-01",
        "item_name": "Cement Plastering (12-18 mm, CM 1:4)",
        "category": "Plastering",
        "description": "Cement plastering on masonry/RCC walls including hacking, scaffolding and curing.",
        "unit": "m2",
        "rate_source": "indicative_sample",
        "notes": "Indicative composite plastering rate.",
        "lines": [
            {"component_type": "material", "component_name": "Plaster Cement", "coefficient": 0.12, "unit": "bags", "unit_rate": 410.0},
            {"component_type": "material", "component_name": "Plaster Sand", "coefficient": 0.022, "unit": "m3", "unit_rate": 1750.0},
            {"component_type": "labour", "component_name": "Plaster Mason & Helper", "coefficient": 0.25, "unit": "manday", "unit_rate": 700.0},
            {"component_type": "other", "component_name": "Scaffolding & Curing", "coefficient": 1.0, "unit": "ls", "unit_rate": 22.0},
        ],
    },
    {
        "item_code": "FLR-01",
        "item_name": "Vitrified / Ceramic Flooring & Tiling",
        "category": "Flooring",
        "description": "Supplying and fixing 600x600 mm vitrified tiles with polymer adhesive/mortar and grouting.",
        "unit": "m2",
        "rate_source": "indicative_sample",
        "notes": "Indicative composite flooring rate.",
        "lines": [
            {"component_type": "material", "component_name": "Vitrified Tiles (incl. 7% cutting)", "coefficient": 1.07, "unit": "m2", "unit_rate": 720.0},
            {"component_type": "material", "component_name": "Tile Adhesive & Grout", "coefficient": 4.7, "unit": "kg", "unit_rate": 28.0},
            {"component_type": "labour", "component_name": "Tile Layer & Helper", "coefficient": 0.35, "unit": "manday", "unit_rate": 760.0},
            {"component_type": "equipment", "component_name": "Tile Cutter & Levelling Spacers", "coefficient": 1.0, "unit": "ls", "unit_rate": 25.0},
        ],
    },
    {
        "item_code": "PNT-01",
        "item_name": "Wall Painting (1 Primer + 2 Coats Emulsion)",
        "category": "Painting",
        "description": "Surface preparation, 1 coat primer and 2 coats emulsion paint.",
        "unit": "m2",
        "rate_source": "indicative_sample",
        "notes": "Indicative composite painting rate.",
        "lines": [
            {"component_type": "material", "component_name": "Primer + Emulsion Paint", "coefficient": 0.25, "unit": "L", "unit_rate": 380.0},
            {"component_type": "labour", "component_name": "Painter & Helper", "coefficient": 0.16, "unit": "manday", "unit_rate": 680.0},
            {"component_type": "other", "component_name": "Putty Touchup & Brushes", "coefficient": 1.0, "unit": "ls", "unit_rate": 24.0},
        ],
    },
    {
        "item_code": "WPF-01",
        "item_name": "Polymer Cementitious Waterproofing",
        "category": "Waterproofing",
        "description": "2-coat flexible waterproofing treatment on wet areas and terrace slabs.",
        "unit": "m2",
        "rate_source": "indicative_sample",
        "notes": "Indicative composite waterproofing rate.",
        "lines": [
            {"component_type": "material", "component_name": "Waterproofing Compound", "coefficient": 1.9, "unit": "kg", "unit_rate": 210.0},
            {"component_type": "labour", "component_name": "Applicator Crew", "coefficient": 0.18, "unit": "manday", "unit_rate": 700.0},
            {"component_type": "other", "component_name": "Ponding Test & Protection Screed Prep", "coefficient": 1.0, "unit": "ls", "unit_rate": 45.0},
        ],
    },
]

# Indicative material unit prices for Procurement Planner (distinct from composite BOQ work rates)
INDICATIVE_MATERIAL_PRICES: dict[str, tuple[float, str]] = {
    "cement": (410.0, "bags"),
    "sand": (1750.0, "m3"),
    "coarse_aggregate": (1450.0, "m3"),
    "bricks": (8.0, "nos"),
    "blocks": (62.0, "nos"),
    "plaster_cement": (410.0, "bags"),
    "plaster_sand": (1750.0, "m3"),
    "tiles": (260.0, "nos"),
    "tile_adhesive": (28.0, "kg"),
    "paint": (380.0, "L"),
    "primer": (240.0, "L"),
    "waterproofing_compound": (210.0, "kg"),
    "reinforcement_steel": (68.0, "kg"),
}


def compute_rate_totals(rate: RateRecord) -> None:
    """Recompute component sums and total_rate from analysis_lines if present, preventing duplicate inclusion."""
    if rate.analysis_lines:
        mat = lab = eq = oth = 0.0
        for line in rate.analysis_lines:
            line.amount = round(float(line.coefficient) * float(line.unit_rate), 2)
            ct = line.component_type.lower()
            if ct == "material":
                mat += line.amount
            elif ct == "labour":
                lab += line.amount
            elif ct == "equipment":
                eq += line.amount
            else:
                oth += line.amount
        rate.material_cost = round(mat, 2)
        rate.labour_cost = round(lab, 2)
        rate.equipment_cost = round(eq, 2)
        rate.other_cost = round(oth, 2)
    rate.total_rate = round(
        float(rate.material_cost) + float(rate.labour_cost) + float(rate.equipment_cost) + float(rate.other_cost),
        2,
    )


def ensure_default_rates(db: Session) -> None:
    """Seed global indicative sample rates and rate-analysis breakdowns idempotently."""
    for rdata in INDICATIVE_GLOBAL_RATES:
        existing = (
            db.query(RateRecord)
            .filter(RateRecord.project_id.is_(None), RateRecord.item_code == rdata["item_code"])
            .first()
        )
        if existing:
            continue
        rec = RateRecord(
            project_id=None,
            item_code=rdata["item_code"],
            item_name=rdata["item_name"],
            category=rdata["category"],
            description=rdata["description"],
            unit=rdata["unit"],
            rate_source=rdata["rate_source"],
            notes=rdata["notes"],
            is_composite=True,
        )
        db.add(rec)
        db.flush()
        for ldata in rdata["lines"]:
            db.add(
                RateAnalysisLine(
                    rate_record_id=rec.id,
                    component_type=ldata["component_type"],
                    component_name=ldata["component_name"],
                    coefficient=ldata["coefficient"],
                    unit=ldata["unit"],
                    unit_rate=ldata["unit_rate"],
                    amount=round(ldata["coefficient"] * ldata["unit_rate"], 2),
                )
            )
        db.flush()
        db.refresh(rec)
        compute_rate_totals(rec)
    db.flush()


def get_effective_rates(db: Session, project_id: int | None) -> dict[str, RateRecord]:
    """Return effective rate records by item_code (project-specific overrides take priority over global rates)."""
    ensure_default_rates(db)
    global_rates = db.query(RateRecord).filter(RateRecord.project_id.is_(None)).all()
    merged: dict[str, RateRecord] = {r.item_code: r for r in global_rates}
    if project_id is not None:
        proj_rates = db.query(RateRecord).filter(RateRecord.project_id == project_id).all()
        for pr in proj_rates:
            merged[pr.item_code] = pr
    return merged


def record_rate_change(
    db: Session,
    rate: RateRecord,
    previous_total: float,
    reason: str = "Rate updated",
    changed_by: str = "user",
) -> None:
    if abs(previous_total - rate.total_rate) > 1e-6:
        db.add(
            RateHistory(
                rate_record_id=rate.id,
                previous_total_rate=round(previous_total, 2),
                new_total_rate=round(rate.total_rate, 2),
                changed_by=changed_by,
                reason=reason,
            )
        )
        db.flush()
