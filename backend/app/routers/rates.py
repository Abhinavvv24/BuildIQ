"""Rate Database, Composite Rate Analysis, Overrides, and Rate History router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import BOQItem, RateAnalysisLine, RateHistory, RateRecord
from app.schemas import RateCreate, RateUpdate
from app.services.boq_engine import generate_project_boq
from app.services.cost_engine import calculate_project_cost_summary
from app.services.rate_engine import compute_rate_totals, get_effective_rates, record_rate_change

router = APIRouter(prefix="/api/rates", tags=["Rate Analysis"])


def _serialize_rate(r: RateRecord) -> dict:
    return {
        "id": r.id,
        "project_id": r.project_id,
        "is_project_override": r.project_id is not None,
        "item_code": r.item_code,
        "item_name": r.item_name,
        "category": r.category,
        "description": r.description,
        "unit": r.unit,
        "material_cost": r.material_cost,
        "labour_cost": r.labour_cost,
        "equipment_cost": r.equipment_cost,
        "other_cost": r.other_cost,
        "total_rate": r.total_rate,
        "rate_source": r.rate_source,
        "location": r.location,
        "effective_date": r.effective_date,
        "is_composite": r.is_composite,
        "notes": r.notes,
        "analysis_lines": [
            {
                "id": ln.id,
                "component_type": ln.component_type,
                "component_name": ln.component_name,
                "coefficient": ln.coefficient,
                "unit": ln.unit,
                "unit_rate": ln.unit_rate,
                "amount": ln.amount,
                "notes": ln.notes,
            }
            for ln in r.analysis_lines
        ],
    }


@router.get("")
def list_rates(project_id: int | None = None, db: Session = Depends(get_db)):
    merged = get_effective_rates(db, project_id)
    return [_serialize_rate(r) for r in sorted(merged.values(), key=lambda x: (x.category, x.item_code))]


@router.post("", status_code=201)
def create_rate(payload: RateCreate, db: Session = Depends(get_db)):
    rec = RateRecord(
        project_id=payload.project_id,
        item_code=payload.item_code.strip().upper(),
        item_name=payload.item_name.strip(),
        category=payload.category,
        description=payload.description,
        unit=payload.unit,
        material_cost=payload.material_cost,
        labour_cost=payload.labour_cost,
        equipment_cost=payload.equipment_cost,
        other_cost=payload.other_cost,
        rate_source=payload.rate_source,
        location=payload.location,
        notes=payload.notes,
        is_composite=True,
    )
    db.add(rec)
    db.flush()
    for ln in payload.analysis_lines:
        db.add(
            RateAnalysisLine(
                rate_record_id=rec.id,
                component_type=ln.component_type,
                component_name=ln.component_name,
                coefficient=ln.coefficient,
                unit=ln.unit,
                unit_rate=ln.unit_rate,
                amount=round(ln.coefficient * ln.unit_rate, 2),
                notes=ln.notes,
            )
        )
    db.flush()
    db.refresh(rec)
    compute_rate_totals(rec)
    db.commit()
    db.refresh(rec)
    return _serialize_rate(rec)


@router.put("/{rate_id}")
def update_rate(rate_id: int, payload: RateUpdate, db: Session = Depends(get_db)):
    rec = db.query(RateRecord).filter(RateRecord.id == rate_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Rate record not found")
    prev_total = float(rec.total_rate)

    data = payload.model_dump(exclude_unset=True)
    reason = data.pop("reason", "Rate updated")
    lines_in = data.pop("analysis_lines", None)

    for k, v in data.items():
        setattr(rec, k, v)

    if lines_in is not None:
        db.query(RateAnalysisLine).filter(RateAnalysisLine.rate_record_id == rec.id).delete()
        db.flush()
        for ln in lines_in:
            db.add(
                RateAnalysisLine(
                    rate_record_id=rec.id,
                    component_type=ln["component_type"],
                    component_name=ln["component_name"],
                    coefficient=ln["coefficient"],
                    unit=ln["unit"],
                    unit_rate=ln["unit_rate"],
                    amount=round(ln["coefficient"] * ln["unit_rate"], 2),
                    notes=ln.get("notes", ""),
                )
            )
        db.flush()
        db.refresh(rec)

    compute_rate_totals(rec)
    record_rate_change(db, rec, prev_total, reason=reason)

    # Refresh linked BOQ items & project costs
    if rec.project_id is not None:
        generate_project_boq(db, rec.project_id)
        calculate_project_cost_summary(db, rec.project_id, persist_trace=True)
    else:
        linked_pids = {
            b.project_id
            for b in db.query(BOQItem).filter(BOQItem.rate_record_id == rec.id).all()
        }
        for pid in linked_pids:
            generate_project_boq(db, pid)
            calculate_project_cost_summary(db, pid, persist_trace=True)

    db.commit()
    db.refresh(rec)
    return _serialize_rate(rec)


@router.post("/{rate_id}/override")
def create_project_override(rate_id: int, project_id: int, db: Session = Depends(get_db)):
    base = db.query(RateRecord).filter(RateRecord.id == rate_id).first()
    if not base:
        raise HTTPException(status_code=404, detail="Rate record not found")
    existing = db.query(RateRecord).filter(RateRecord.project_id == project_id, RateRecord.item_code == base.item_code).first()
    if existing:
        return _serialize_rate(existing)

    ov = RateRecord(
        project_id=project_id,
        item_code=base.item_code,
        item_name=base.item_name,
        category=base.category,
        description=base.description,
        unit=base.unit,
        material_cost=base.material_cost,
        labour_cost=base.labour_cost,
        equipment_cost=base.equipment_cost,
        other_cost=base.other_cost,
        total_rate=base.total_rate,
        rate_source="user_entered",
        location=base.location,
        notes=f"Project override cloned from global rate #{base.id}",
        parent_rate_id=base.id,
        is_composite=base.is_composite,
    )
    db.add(ov)
    db.flush()
    for ln in base.analysis_lines:
        db.add(
            RateAnalysisLine(
                rate_record_id=ov.id,
                component_type=ln.component_type,
                component_name=ln.component_name,
                coefficient=ln.coefficient,
                unit=ln.unit,
                unit_rate=ln.unit_rate,
                amount=ln.amount,
                notes=ln.notes,
            )
        )
    db.flush()
    generate_project_boq(db, project_id)
    calculate_project_cost_summary(db, project_id, persist_trace=True)
    db.commit()
    db.refresh(ov)
    return _serialize_rate(ov)


@router.get("/{rate_id}/history")
def get_rate_history(rate_id: int, db: Session = Depends(get_db)):
    rows = db.query(RateHistory).filter(RateHistory.rate_record_id == rate_id).order_by(RateHistory.changed_at.desc()).all()
    return [
        {
            "id": h.id,
            "previous_total_rate": h.previous_total_rate,
            "new_total_rate": h.new_total_rate,
            "changed_by": h.changed_by,
            "reason": h.reason,
            "changed_at": h.changed_at.isoformat() if h.changed_at else None,
        }
        for h in rows
    ]
