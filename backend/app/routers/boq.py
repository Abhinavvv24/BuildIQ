"""BOQ Generator and Item Management API router."""

from __future__ import annotations

import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditLog, BOQItem, Project
from app.schemas import BOQItemCreate, BOQItemUpdate
from app.services.boq_engine import generate_project_boq, summarize_boq
from app.services.cost_engine import calculate_project_cost_summary
from app.services.trace_service import create_trace
from app.services.validation_engine import run_project_validation

router = APIRouter(tags=["BOQ Generator"])


def _serialize_boq_item(b: BOQItem) -> dict:
    return {
        "id": b.id,
        "project_id": b.project_id,
        "item_no": b.item_no,
        "source_key": b.source_key,
        "category": b.category,
        "description": b.description,
        "quantity": b.quantity,
        "unit": b.unit,
        "rate_record_id": b.rate_record_id,
        "rate": b.rate,
        "amount": b.amount,
        "material_details": b.material_details,
        "calculation_reference": b.calculation_reference,
        "source_calc_ids": b.source_calc_ids or [],
        "is_custom": b.is_custom,
        "is_quantity_overridden": b.is_quantity_overridden,
        "trace_id": b.trace_id,
    }


@router.get("/api/projects/{project_id}/boq")
def get_project_boq(project_id: int, category: str | None = None, search: str | None = None, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    summary = summarize_boq(db, project_id)
    items = summary["items"]
    if category and category != "All":
        items = [i for i in items if i.category.lower() == category.lower()]
    if search:
        q = search.lower()
        items = [i for i in items if q in i.description.lower() or q in i.item_no.lower() or q in i.category.lower()]

    return {
        "items": [_serialize_boq_item(i) for i in items],
        "category_subtotals": summary["category_subtotals"],
        "grand_total": summary["grand_total"],
        "item_count": summary["item_count"],
    }


@router.post("/api/projects/{project_id}/boq/generate")
def regenerate_boq(project_id: int, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    generate_project_boq(db, project_id)
    calculate_project_cost_summary(db, project_id, persist_trace=True)
    run_project_validation(db, project_id)
    db.commit()
    return get_project_boq(project_id, db=db)


@router.post("/api/projects/{project_id}/boq/items", status_code=201)
def add_custom_boq_item(project_id: int, payload: BOQItemCreate, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")

    # Prevent duplicate description
    dup = (
        db.query(BOQItem)
        .filter(BOQItem.project_id == project_id, BOQItem.description.ilike(payload.description.strip()))
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail="A BOQ item with this description already exists.")

    cnt = db.query(BOQItem).filter(BOQItem.project_id == project_id).count()
    amt = round(payload.quantity * payload.rate, 2)
    item = BOQItem(
        project_id=project_id,
        item_no=f"BOQ-{cnt + 1:03d}",
        source_key=f"custom:{uuid.uuid4().hex[:8]}",
        category=payload.category,
        description=payload.description.strip(),
        quantity=payload.quantity,
        unit=payload.unit,
        rate=payload.rate,
        amount=amt,
        material_details=payload.material_details,
        calculation_reference=payload.calculation_reference,
        is_custom=True,
    )
    db.add(item)
    db.flush()

    trace = create_trace(
        db,
        project_id=project_id,
        entity_type="boq",
        entity_id=item.id,
        title=f"{item.item_no}: {item.description}",
        inputs={"quantity": item.quantity, "unit": item.unit, "rate": item.rate},
        formula=f"{item.quantity} × {item.rate}",
        calculation_method="Custom BOQ Line Item (Quantity × Rate)",
        steps=[{"label": "Item Amount", "expression": f"{item.quantity} × {item.rate}", "value": amt, "unit": "INR"}],
        final_result=amt,
        unit="INR",
        reference_basis=payload.calculation_reference,
    )
    item.trace_id = trace.id
    db.add(AuditLog(project_id=project_id, action="boq_custom_added", entity_type="boq_item", entity_id=item.id, summary=f"Added custom BOQ item '{item.description}'."))
    calculate_project_cost_summary(db, project_id, persist_trace=True)
    db.commit()
    return _serialize_boq_item(item)


@router.put("/api/boq/items/{item_id}")
def update_boq_item(item_id: int, payload: BOQItemUpdate, db: Session = Depends(get_db)):
    item = db.query(BOQItem).filter(BOQItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="BOQ item not found")
    before = {"quantity": item.quantity, "rate": item.rate, "description": item.description}
    data = payload.model_dump(exclude_unset=True)
    reason = data.pop("reason", "Manual BOQ edit")

    if "quantity" in data and abs(data["quantity"] - item.quantity) > 1e-6:
        item.is_quantity_overridden = True
    for k, v in data.items():
        setattr(item, k, v)
    item.amount = round(float(item.quantity) * float(item.rate), 2)

    trace = create_trace(
        db,
        project_id=item.project_id,
        entity_type="boq",
        entity_id=item.id,
        title=f"{item.item_no}: {item.description}",
        inputs={"quantity": item.quantity, "rate": item.rate, "override_reason": reason},
        formula=f"{item.quantity} × {item.rate}",
        calculation_method="BOQ Line Calculation (Edited)",
        steps=[{"label": "BOQ Amount", "expression": f"{item.quantity} × {item.rate}", "value": item.amount, "unit": "INR"}],
        final_result=item.amount,
        unit="INR",
        reference_basis=f"Edited BOQ line ({reason}).",
    )
    item.trace_id = trace.id

    db.add(
        AuditLog(
            project_id=item.project_id,
            action="boq_item_edited",
            entity_type="boq_item",
            entity_id=item.id,
            summary=f"Edited {item.item_no} ({reason}).",
            before_json=before,
            after_json={"quantity": item.quantity, "rate": item.rate, "description": item.description},
        )
    )
    calculate_project_cost_summary(db, item.project_id, persist_trace=True)
    run_project_validation(db, item.project_id)
    db.commit()
    return _serialize_boq_item(item)


@router.delete("/api/boq/items/{item_id}")
def delete_boq_item(item_id: int, db: Session = Depends(get_db)):
    item = db.query(BOQItem).filter(BOQItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="BOQ item not found")
    pid = item.project_id
    desc = item.description
    db.delete(item)
    db.flush()
    db.add(AuditLog(project_id=pid, action="boq_item_deleted", entity_type="boq_item", entity_id=item_id, summary=f"Deleted BOQ item '{desc}'."))
    calculate_project_cost_summary(db, pid, persist_trace=True)
    db.commit()
    return {"deleted": True, "item_id": item_id}
