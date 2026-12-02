"""Cost Estimation Engine: Item-wise, Category-wise, Component-wise costs + Overheads, Contingency & Taxes.

Avoids double-counting by decomposing composite BOQ rates using their RateAnalysis component ratios
rather than adding raw material prices on top of composite BOQ amounts.
"""

from __future__ import annotations

from typing import Any
from sqlalchemy.orm import Session

from app.models import BOQItem, CostComponent, CostConfig, Project, RateRecord
from app.services.trace_service import create_trace


def get_or_create_cost_config(db: Session, project_id: int) -> CostConfig:
    cfg = db.query(CostConfig).filter(CostConfig.project_id == project_id).first()
    if not cfg:
        cfg = CostConfig(project_id=project_id)
        db.add(cfg)
        db.flush()
    return cfg


def calculate_project_cost_summary(db: Session, project_id: int, persist_trace: bool = False) -> dict[str, Any]:
    """Compute complete cost breakdown for a project without double-counting."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    cfg = get_or_create_cost_config(db, project_id)
    boq_items = db.query(BOQItem).filter(BOQItem.project_id == project_id).order_by(BOQItem.item_no).all()
    rate_ids = [b.rate_record_id for b in boq_items if b.rate_record_id]
    rates_by_id = {
        r.id: r
        for r in (db.query(RateRecord).filter(RateRecord.id.in_(rate_ids)).all() if rate_ids else [])
    }

    mat_total = lab_total = eq_total = oth_total = 0.0
    category_map: dict[str, dict[str, float]] = {}
    item_rows: list[dict[str, Any]] = []

    for item in boq_items:
        qty = float(item.quantity)
        rate = float(item.rate)
        amt = round(qty * rate, 2)
        if abs(amt - float(item.amount)) > 0.01:
            item.amount = amt

        rec = rates_by_id.get(item.rate_record_id) if item.rate_record_id else None
        if rec and rec.total_rate > 0:
            # Proportional decomposition ensures component sums equal item amount exactly (zero double-counting)
            scale = rate / rec.total_rate
            m_amt = round(qty * rec.material_cost * scale, 2)
            l_amt = round(qty * rec.labour_cost * scale, 2)
            e_amt = round(qty * rec.equipment_cost * scale, 2)
            o_amt = round(amt - (m_amt + l_amt + e_amt), 2)
        else:
            m_amt = amt
            l_amt = 0.0
            e_amt = 0.0
            o_amt = 0.0

        mat_total += m_amt
        lab_total += l_amt
        eq_total += e_amt
        oth_total += o_amt

        cb = category_map.setdefault(
            item.category,
            {"material": 0.0, "labour": 0.0, "equipment": 0.0, "other": 0.0, "total": 0.0},
        )
        cb["material"] += m_amt
        cb["labour"] += l_amt
        cb["equipment"] += e_amt
        cb["other"] += o_amt
        cb["total"] += amt

        item_rows.append({
            "id": item.id,
            "item_no": item.item_no,
            "category": item.category,
            "description": item.description,
            "quantity": qty,
            "unit": item.unit,
            "rate": rate,
            "amount": amt,
            "material_cost": m_amt,
            "labour_cost": l_amt,
            "equipment_cost": e_amt,
            "other_cost": o_amt,
            "trace_id": item.trace_id,
        })

    direct_subtotal = round(sum(r["amount"] for r in item_rows), 2)
    overhead_amt = round(direct_subtotal * (float(cfg.overhead_pct) / 100.0), 2)
    contingency_amt = round(direct_subtotal * (float(cfg.contingency_pct) / 100.0), 2)
    profit_amt = round(direct_subtotal * (float(cfg.profit_margin_pct) / 100.0), 2)
    other_flat = round(float(cfg.other_charges_flat), 2)
    pre_tax_total = round(direct_subtotal + overhead_amt + contingency_amt + profit_amt + other_flat, 2)
    tax_amt = round(pre_tax_total * (float(cfg.tax_pct) / 100.0), 2)
    grand_total = round(pre_tax_total + tax_amt, 2)

    area = float(project.built_up_area_sqm or 0.0)
    cost_per_sqm = round(grand_total / area, 2) if area > 0 else 0.0

    trace_id = None
    if persist_trace:
        # Refresh CostComponent table rows
        db.query(CostComponent).filter(CostComponent.project_id == project_id).delete()
        for ctype, cname, camt in [
            ("material", "Total Material Component (from BOQ)", mat_total),
            ("labour", "Total Labour Component (from BOQ)", lab_total),
            ("equipment", "Total Equipment Component (from BOQ)", eq_total),
            ("other", "Other Direct Work Charges", oth_total),
            ("overhead", f"Overheads ({cfg.overhead_pct}%)", overhead_amt),
            ("contingency", f"Contingency ({cfg.contingency_pct}%)", contingency_amt),
            ("profit", f"Contractor Margin ({cfg.profit_margin_pct}%)", profit_amt),
            ("other_flat", cfg.other_charges_label, other_flat),
            ("tax", f"Applicable Taxes / GST ({cfg.tax_pct}%)", tax_amt),
        ]:
            db.add(CostComponent(project_id=project_id, component_type=ctype, name=cname, amount=round(camt, 2)))

        trace = create_trace(
            db,
            project_id=project_id,
            entity_type="cost",
            entity_id=project_id,
            title=f"Total Project Cost Estimate - {project.name}",
            inputs={
                "direct_boq_subtotal": direct_subtotal,
                "overhead_pct": cfg.overhead_pct,
                "contingency_pct": cfg.contingency_pct,
                "profit_margin_pct": cfg.profit_margin_pct,
                "other_charges_flat": other_flat,
                "tax_pct": cfg.tax_pct,
                "built_up_area_sqm": area,
            },
            formula="(Direct Subtotal + Overheads + Contingency + Margin + Flat Charges) × (1 + Tax%)",
            calculation_method="Direct BOQ Sum + Configurable Markups + Pre-Tax Base × Tax%",
            steps=[
                {"label": "Direct BOQ Subtotal", "expression": "Sum(BOQ Item Amounts)", "value": direct_subtotal, "unit": cfg.currency_code},
                {"label": f"Overheads ({cfg.overhead_pct}%)", "expression": f"{direct_subtotal:.2f} × {cfg.overhead_pct}/100", "value": overhead_amt, "unit": cfg.currency_code},
                {"label": f"Contingency ({cfg.contingency_pct}%)", "expression": f"{direct_subtotal:.2f} × {cfg.contingency_pct}/100", "value": contingency_amt, "unit": cfg.currency_code},
                {"label": f"Margin ({cfg.profit_margin_pct}%)", "expression": f"{direct_subtotal:.2f} × {cfg.profit_margin_pct}/100", "value": profit_amt, "unit": cfg.currency_code},
                {"label": cfg.other_charges_label, "expression": f"{other_flat:.2f}", "value": other_flat, "unit": cfg.currency_code},
                {"label": "Pre-tax Project Total", "expression": f"{direct_subtotal:.2f} + {overhead_amt:.2f} + {contingency_amt:.2f} + {profit_amt:.2f} + {other_flat:.2f}", "value": pre_tax_total, "unit": cfg.currency_code},
                {"label": f"Tax ({cfg.tax_pct}%)", "expression": f"{pre_tax_total:.2f} × {cfg.tax_pct}/100", "value": tax_amt, "unit": cfg.currency_code},
                {"label": "Final Estimated Project Cost", "expression": f"{pre_tax_total:.2f} + {tax_amt:.2f}", "value": grand_total, "unit": cfg.currency_code},
            ],
            final_result=grand_total,
            unit=cfg.currency_code,
            assumptions={
                "no_double_counting": "Material/Labour/Equipment breakdown is decomposed from composite BOQ rates.",
                "rates_disclaimer": "Indicative sample rates require market verification.",
            },
            reference_basis="Project Cost Estimation summary with configurable overheads, contingency, and tax.",
        )
        trace_id = trace.id
        db.flush()

    return {
        "project_id": project_id,
        "project_name": project.name,
        "built_up_area_sqm": area,
        "currency_code": cfg.currency_code,
        "currency_symbol": cfg.currency_symbol,
        "config": {
            "overhead_pct": cfg.overhead_pct,
            "contingency_pct": cfg.contingency_pct,
            "tax_pct": cfg.tax_pct,
            "profit_margin_pct": cfg.profit_margin_pct,
            "other_charges_flat": cfg.other_charges_flat,
            "other_charges_label": cfg.other_charges_label,
        },
        "components": {
            "material": round(mat_total, 2),
            "labour": round(lab_total, 2),
            "equipment": round(eq_total, 2),
            "other": round(oth_total, 2),
        },
        "category_breakdown": [
            {"category": k, **{ck: round(cv, 2) for ck, cv in v.items()}}
            for k, v in category_map.items()
        ],
        "items": item_rows,
        "direct_subtotal": direct_subtotal,
        "overhead_amount": overhead_amt,
        "contingency_amount": contingency_amt,
        "profit_amount": profit_amt,
        "other_charges_flat": other_flat,
        "pre_tax_total": pre_tax_total,
        "tax_amount": tax_amt,
        "grand_total": grand_total,
        "cost_per_sqm": cost_per_sqm,
        "trace_id": trace_id,
    }
