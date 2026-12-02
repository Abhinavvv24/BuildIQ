"""Quantities, Materials, Assumptions, Wastage, and WHY? Calculation Trace router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    CalculationTrace,
    MaterialAssumption,
    MaterialCalculation,
    Project,
    QuantityCalculation,
    WastageAssumption,
)
from app.schemas import AssumptionUpsert, WastageUpsert
from app.services.material_engine import (
    get_effective_assumptions,
    get_effective_wastage,
    recalculate_project_materials,
    summarize_project_materials,
)
from app.services.procurement_engine import sync_project_procurement
from app.services.quantity_engine import recalculate_project_quantities
from app.services.trace_service import serialize_trace

router = APIRouter(tags=["Calculations & WHY Traces"])


@router.get("/api/projects/{project_id}/quantities")
def get_project_quantities(project_id: int, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    rows = db.query(QuantityCalculation).filter(QuantityCalculation.project_id == project_id).order_by(QuantityCalculation.id).all()
    by_activity: dict[str, dict] = {}
    for r in rows:
        b = by_activity.setdefault(r.activity_type, {"activity_type": r.activity_type, "unit": r.unit, "total_net_quantity": 0.0, "count": 0})
        b["total_net_quantity"] = round(b["total_net_quantity"] + r.net_quantity, 3)
        b["count"] += 1

    return {
        "summary": list(by_activity.values()),
        "items": [
            {
                "id": r.id,
                "element_id": r.element_id,
                "activity_type": r.activity_type,
                "description": r.description,
                "gross_quantity": r.gross_quantity,
                "deduction_quantity": r.deduction_quantity,
                "net_quantity": r.net_quantity,
                "unit": r.unit,
                "formula_used": r.formula_used,
                "trace_id": r.trace_id,
                "calculated_at": r.calculated_at.isoformat() if r.calculated_at else None,
            }
            for r in rows
        ],
    }


@router.post("/api/projects/{project_id}/quantities/recalculate")
def recalc_quantities(project_id: int, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    rows = recalculate_project_quantities(db, project_id)
    recalculate_project_materials(db, project_id)
    db.commit()
    return {"recalculated": len(rows)}


@router.get("/api/projects/{project_id}/materials")
def get_project_materials(project_id: int, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    lines = db.query(MaterialCalculation).filter(MaterialCalculation.project_id == project_id).order_by(MaterialCalculation.id).all()
    summary = summarize_project_materials(db, project_id)
    return {
        "summary": summary,
        "lines": [
            {
                "id": m.id,
                "quantity_calc_id": m.quantity_calc_id,
                "element_id": m.element_id,
                "material_code": m.material_code,
                "material_name": m.material_name,
                "source_activity": m.source_activity,
                "base_quantity": m.base_quantity,
                "base_unit": m.base_unit,
                "wastage_pct": m.wastage_pct,
                "wastage_quantity": m.wastage_quantity,
                "final_quantity": m.final_quantity,
                "unit": m.unit,
                "trace_id": m.trace_id,
            }
            for m in lines
        ],
    }


@router.post("/api/projects/{project_id}/materials/recalculate")
def recalc_materials(project_id: int, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    rows = recalculate_project_materials(db, project_id)
    sync_project_procurement(db, project_id)
    db.commit()
    return {"recalculated": len(rows)}


@router.get("/api/traces/{trace_id}")
def get_trace(trace_id: int, db: Session = Depends(get_db)):
    trace = db.query(CalculationTrace).filter(CalculationTrace.id == trace_id).first()
    if not trace:
        raise HTTPException(status_code=404, detail="Calculation trace not found")
    return serialize_trace(trace)


@router.get("/api/projects/{project_id}/traces")
def list_project_traces(project_id: int, db: Session = Depends(get_db)):
    rows = db.query(CalculationTrace).filter(CalculationTrace.project_id == project_id).order_by(CalculationTrace.id.desc()).limit(100).all()
    return [serialize_trace(r) for r in rows]


@router.get("/api/assumptions")
def list_assumptions(project_id: int | None = None, db: Session = Depends(get_db)):
    merged = get_effective_assumptions(db, project_id)
    return [
        {
            "id": a.id,
            "project_id": a.project_id,
            "is_project_override": a.project_id is not None,
            "category": a.category,
            "key": a.key,
            "label": a.label,
            "value": a.value,
            "numeric_value": a.numeric_value,
            "unit": a.unit,
            "is_indicative": a.is_indicative,
            "description": a.description,
        }
        for a in sorted(merged.values(), key=lambda x: (x.category, x.key))
    ]


@router.put("/api/assumptions")
def upsert_assumption(payload: AssumptionUpsert, db: Session = Depends(get_db)):
    q = db.query(MaterialAssumption).filter(MaterialAssumption.key == payload.key)
    if payload.project_id is None:
        rec = q.filter(MaterialAssumption.project_id.is_(None)).first()
    else:
        rec = q.filter(MaterialAssumption.project_id == payload.project_id).first()

    global_ref = db.query(MaterialAssumption).filter(MaterialAssumption.project_id.is_(None), MaterialAssumption.key == payload.key).first()
    if not rec:
        if not global_ref:
            raise HTTPException(status_code=404, detail=f"Unknown assumption key '{payload.key}'")
        rec = MaterialAssumption(
            project_id=payload.project_id,
            category=global_ref.category,
            key=payload.key,
            label=global_ref.label,
            value=payload.value,
            numeric_value=payload.numeric_value,
            unit=global_ref.unit,
            is_indicative=False,
            description=global_ref.description,
        )
        db.add(rec)
    else:
        rec.value = payload.value
        if payload.numeric_value is not None:
            rec.numeric_value = payload.numeric_value
        else:
            try:
                rec.numeric_value = float(payload.value)
            except ValueError:
                rec.numeric_value = None
        rec.is_indicative = False

    db.flush()
    if payload.project_id is not None:
        recalculate_project_materials(db, payload.project_id)
        sync_project_procurement(db, payload.project_id)
    db.commit()
    return {"updated": True, "key": rec.key, "value": rec.value, "project_id": rec.project_id}


@router.get("/api/wastage")
def list_wastage(project_id: int | None = None, db: Session = Depends(get_db)):
    merged = get_effective_wastage(db, project_id)
    return [
        {
            "id": w.id,
            "project_id": w.project_id,
            "is_project_override": w.project_id is not None,
            "material_code": w.material_code,
            "material_name": w.material_name,
            "wastage_pct": w.wastage_pct,
            "rationale": w.rationale,
            "is_indicative": w.is_indicative,
        }
        for w in sorted(merged.values(), key=lambda x: x.material_code)
    ]


@router.put("/api/wastage")
def upsert_wastage(payload: WastageUpsert, db: Session = Depends(get_db)):
    q = db.query(WastageAssumption).filter(WastageAssumption.material_code == payload.material_code)
    rec = q.filter(WastageAssumption.project_id == payload.project_id).first() if payload.project_id is not None else q.filter(WastageAssumption.project_id.is_(None)).first()
    global_ref = db.query(WastageAssumption).filter(WastageAssumption.project_id.is_(None), WastageAssumption.material_code == payload.material_code).first()

    if not rec:
        rec = WastageAssumption(
            project_id=payload.project_id,
            material_code=payload.material_code,
            material_name=payload.material_name or (global_ref.material_name if global_ref else payload.material_code),
            wastage_pct=payload.wastage_pct,
            rationale=payload.rationale or (global_ref.rationale if global_ref else "User-configured wastage"),
            is_indicative=False,
        )
        db.add(rec)
    else:
        rec.wastage_pct = payload.wastage_pct
        if payload.rationale is not None:
            rec.rationale = payload.rationale
        rec.is_indicative = False

    db.flush()
    if payload.project_id is not None:
        recalculate_project_materials(db, payload.project_id)
        sync_project_procurement(db, payload.project_id)
    db.commit()
    return {"updated": True, "material_code": rec.material_code, "wastage_pct": rec.wastage_pct}
