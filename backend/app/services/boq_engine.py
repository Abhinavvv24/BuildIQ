"""Automated BOQ Generator with duplicate prevention, audit logging, and WHY? traces."""

from __future__ import annotations

from typing import Any
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    BOQItem,
    BuildingElement,
    CalculationTrace,
    QuantityCalculation,
)
from app.services.rate_engine import get_effective_rates
from app.services.trace_service import create_trace


CATEGORY_ORDER = [
    "Excavation",
    "PCC",
    "RCC",
    "Reinforcement",
    "Formwork",
    "Masonry",
    "Plastering",
    "Flooring",
    "Tiling",
    "Painting",
    "Waterproofing",
    "Other",
]


def _resolve_boq_group(qc: QuantityCalculation, el: BuildingElement | None) -> tuple[str, str, str, str, str]:
    """Map QuantityCalculation + BuildingElement into (source_key, category, description, rate_code, material_details)."""
    act = qc.activity_type
    grade = (el.concrete_grade if el else "M20") or "M20"
    extra = (el.extra_params or {}) if el else {}

    if act == "excavation":
        return ("auto:excavation", "Excavation", "Earthwork in excavation for foundations and trenches", "EXC-01", "Bank measure excavation")
    if act == "pcc":
        pcc_g = str(extra.get("pcc_grade", "M10"))
        return (f"auto:pcc:{pcc_g}", "PCC", f"Plain Cement Concrete ({pcc_g}) levelling course under foundations", "PCC-10", f"PCC Grade {pcc_g}")
    if act == "rcc":
        rate_code = "RCC-M25" if grade in ("M25", "M30") else "RCC-M20"
        return (
            f"auto:rcc:{grade}",
            "RCC",
            f"Reinforced Cement Concrete ({grade}) in structural elements (slabs, columns, beams, footings, staircases)",
            rate_code,
            f"Concrete Grade {grade} (excluding formwork & reinforcement)",
        )
    if act == "reinforcement":
        steel_g = str(extra.get("steel_grade", "Fe500"))
        return (
            f"auto:reinforcement:{steel_g}",
            "Reinforcement",
            f"Supply, cutting, bending & placing {steel_g} TMT reinforcement steel (explicit BBS)",
            "STL-FE500",
            f"Explicit BBS steel ({steel_g})",
        )
    if act == "formwork":
        return ("auto:formwork", "Formwork", "Centering, shuttering & staging formwork for RCC elements", "FWK-01", "Soffit, sides & props")
    if act == "masonry":
        unit_kind = str(extra.get("masonry_unit", "block" if (el and el.element_type == "block_masonry") else "brick")).lower()
        mortar = (el.mortar_ratio if el else "1:6") or "1:6"
        if unit_kind == "block":
            return (f"auto:masonry:block:{mortar}", "Masonry", f"Concrete / AAC Block Masonry in CM {mortar}", "MAS-BLK", f"Blocks + CM {mortar}")
        return (f"auto:masonry:brick:{mortar}", "Masonry", f"Modular Brick Masonry in CM {mortar}", "MAS-BRK", f"Bricks + CM {mortar}")
    if act == "plaster":
        mortar = (el.mortar_ratio if el else "1:4") or "1:4"
        return (f"auto:plaster:{mortar}", "Plastering", f"Cement Plastering on internal & external walls in CM {mortar}", "PLS-01", f"CM {mortar} plaster")
    if act == "flooring":
        return ("auto:flooring", "Flooring", "Vitrified / Ceramic Flooring with adhesive/mortar bed", "FLR-01", "Tiles + adhesive/bedding")
    if act == "tiling":
        return ("auto:tiling", "Tiling", "Ceramic Wall / Wet-area Tiling with adhesive & grouting", "FLR-01", "Tiles + adhesive")
    if act == "painting":
        return ("auto:painting", "Painting", "Interior/Exterior Wall Painting (1 coat primer + 2 coats emulsion)", "PNT-01", "Primer + Emulsion")
    if act == "waterproofing":
        return ("auto:waterproofing", "Waterproofing", "Polymer cementitious waterproofing treatment", "WPF-01", "2-coat waterproofing")
    return (f"auto:other:{act}", "Other", qc.description, "", "")


def generate_project_boq(db: Session, project_id: int, preserve_custom: bool = True) -> list[BOQItem]:
    """Generate or regenerate BOQ items cleanly from QuantityCalculation records without duplicates."""
    # Delete existing auto-generated BOQ items & their traces
    existing_auto = (
        db.query(BOQItem)
        .filter(BOQItem.project_id == project_id, BOQItem.is_custom.is_(False))
        .all()
    )
    old_trace_ids = [b.trace_id for b in existing_auto if b.trace_id]
    for item in existing_auto:
        db.delete(item)
    if old_trace_ids:
        db.query(CalculationTrace).filter(CalculationTrace.id.in_(old_trace_ids)).delete(synchronize_session=False)
    db.flush()

    qcalcs = db.query(QuantityCalculation).filter(QuantityCalculation.project_id == project_id).order_by(QuantityCalculation.id).all()
    elements_by_id = {
        e.id: e
        for e in db.query(BuildingElement).filter(BuildingElement.project_id == project_id).all()
    }
    rates_map = get_effective_rates(db, project_id)

    grouped: dict[str, dict[str, Any]] = {}
    for qc in qcalcs:
        el = elements_by_id.get(qc.element_id)
        skey, cat, desc, rate_code, mat_details = _resolve_boq_group(qc, el)
        bucket = grouped.setdefault(
            skey,
            {
                "source_key": skey,
                "category": cat,
                "description": desc,
                "rate_code": rate_code,
                "material_details": mat_details,
                "unit": qc.unit,
                "quantity": 0.0,
                "calc_ids": [],
                "calc_parts": [],
            },
        )
        bucket["quantity"] += float(qc.net_quantity)
        bucket["calc_ids"].append(qc.id)
        bucket["calc_parts"].append(f"{qc.description}: {qc.net_quantity:.3f} {qc.unit}")

    # Sort groups by canonical civil BOQ order
    order_index = {c: idx for idx, c in enumerate(CATEGORY_ORDER)}
    sorted_groups = sorted(grouped.values(), key=lambda g: (order_index.get(g["category"], 99), g["source_key"]))

    created_items: list[BOQItem] = []
    for idx, g in enumerate(sorted_groups, start=1):
        qty = round(g["quantity"], 3)
        rate_rec = rates_map.get(g["rate_code"])
        unit_rate = float(rate_rec.total_rate) if rate_rec else 0.0
        amount = round(qty * unit_rate, 2)
        item_no = f"BOQ-{idx:03d}"

        boq = BOQItem(
            project_id=project_id,
            item_no=item_no,
            source_key=g["source_key"],
            category=g["category"],
            description=g["description"],
            quantity=qty,
            unit=g["unit"],
            rate_record_id=rate_rec.id if rate_rec else None,
            rate=unit_rate,
            amount=amount,
            material_details=g["material_details"],
            calculation_reference=f"{len(g['calc_ids'])} element calc(s): IDs {g['calc_ids']}",
            source_calc_ids=g["calc_ids"],
            is_custom=False,
            is_quantity_overridden=False,
        )
        db.add(boq)
        db.flush()

        steps = [
            {
                "label": p.split(":")[0],
                "expression": p,
                "value": float(p.split(":")[-1].strip().split()[0]),
                "unit": g["unit"],
            }
            for p in g["calc_parts"]
        ]
        steps.append({
            "label": "Aggregated BOQ Quantity",
            "expression": " + ".join(f"{s['value']:.3f}" for s in steps),
            "value": qty,
            "unit": g["unit"],
        })
        steps.append({
            "label": f"BOQ Line Amount (Rate = {unit_rate:.2f}/{g['unit']})",
            "expression": f"{qty:.3f} × {unit_rate:.2f}",
            "value": amount,
            "unit": "INR",
        })

        trace = create_trace(
            db,
            project_id=project_id,
            entity_type="boq",
            entity_id=boq.id,
            title=f"{item_no}: {g['description']}",
            inputs={"source_calculation_ids": g["calc_ids"], "aggregated_quantity": qty, "unit_rate": unit_rate, "rate_code": g["rate_code"]},
            formula=f"Sum(Source Quantities) × Unit Rate ({qty:.3f} × {unit_rate:.2f})",
            calculation_method="Aggregated Quantity Takeoff × Effective Composite Rate",
            steps=steps,
            final_result=amount,
            unit="INR",
            assumptions={
                "rate_source": rate_rec.rate_source if rate_rec else "missing_rate",
                "rate_code": g["rate_code"],
                "composite_rate_prevents_double_counting": True,
            },
            reference_basis="Quantity linked directly to element quantity calculations; rate sourced from Rate Database.",
        )
        boq.trace_id = trace.id
        db.flush()
        created_items.append(boq)

    # Refresh amounts on any preserved custom BOQ items
    if preserve_custom:
        customs = db.query(BOQItem).filter(BOQItem.project_id == project_id, BOQItem.is_custom.is_(True)).all()
        for idx, c in enumerate(customs, start=len(created_items) + 1):
            c.item_no = f"BOQ-{idx:03d}"
            c.amount = round(float(c.quantity) * float(c.rate), 2)
            created_items.append(c)

    db.add(
        AuditLog(
            project_id=project_id,
            action="boq_generated",
            entity_type="boq",
            summary=f"Generated/refreshed {len(created_items)} BOQ items from project quantity calculations.",
            after_json={"item_count": len(created_items)},
        )
    )
    db.flush()
    return created_items


def summarize_boq(db: Session, project_id: int) -> dict[str, Any]:
    """Return BOQ items grouped with category subtotals and grand total."""
    items = db.query(BOQItem).filter(BOQItem.project_id == project_id).order_by(BOQItem.item_no).all()
    cat_totals: dict[str, float] = {}
    grand = 0.0
    for item in items:
        cat_totals[item.category] = round(cat_totals.get(item.category, 0.0) + float(item.amount), 2)
        grand += float(item.amount)
    return {
        "items": items,
        "category_subtotals": [{"category": k, "subtotal": v} for k, v in cat_totals.items()],
        "grand_total": round(grand, 2),
        "item_count": len(items),
    }
