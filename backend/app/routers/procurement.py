"""Procurement Planner and Site Stock Management router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ProcurementRecord, Project, StockRecord
from app.schemas import ProcurementUpdateIn, StockUpdateIn
from app.services.procurement_engine import adjust_stock, sync_project_procurement

router = APIRouter(tags=["Procurement Planner"])


def _serialize_proc(p: ProcurementRecord) -> dict:
    return {
        "id": p.id,
        "project_id": p.project_id,
        "material_code": p.material_code,
        "material_name": p.material_name,
        "base_requirement": p.base_requirement,
        "wastage_adjusted_qty": p.wastage_adjusted_qty,
        "available_stock": p.available_stock,
        "net_to_purchase": p.net_to_purchase,
        "unit": p.unit,
        "unit_price": p.unit_price,
        "estimated_cost": p.estimated_cost,
        "supplier_name": p.supplier_name,
        "supplier_contact": p.supplier_contact,
        "status": p.status,
        "expected_delivery_date": p.expected_delivery_date,
        "notes": p.notes,
    }


@router.get("/api/projects/{project_id}/procurement")
def get_procurement(project_id: int, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    rows = sync_project_procurement(db, project_id)
    db.commit()
    total_cost = round(sum(r.estimated_cost for r in rows), 2)
    return {"total_estimated_purchase_cost": total_cost, "items": [_serialize_proc(r) for r in rows]}


@router.post("/api/projects/{project_id}/procurement/sync")
def sync_procurement(project_id: int, db: Session = Depends(get_db)):
    return get_procurement(project_id, db)


@router.put("/api/procurement/{record_id}")
def update_procurement(record_id: int, payload: ProcurementUpdateIn, db: Session = Depends(get_db)):
    rec = db.query(ProcurementRecord).filter(ProcurementRecord.id == record_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Procurement record not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rec, k, v)
    rec.net_to_purchase = max(0.0, round(rec.wastage_adjusted_qty - rec.available_stock, 3))
    rec.estimated_cost = round(rec.net_to_purchase * float(rec.unit_price), 2)
    db.commit()
    return _serialize_proc(rec)


@router.get("/api/projects/{project_id}/stock")
def list_stock(project_id: int, db: Session = Depends(get_db)):
    rows = db.query(StockRecord).filter(StockRecord.project_id == project_id).all()
    return [
        {
            "id": s.id,
            "material_code": s.material_code,
            "material_name": s.material_name,
            "available_quantity": s.available_quantity,
            "unit": s.unit,
            "warehouse_location": s.warehouse_location,
        }
        for s in rows
    ]


@router.put("/api/projects/{project_id}/stock")
def update_stock(project_id: int, payload: StockUpdateIn, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        rec = adjust_stock(
            db,
            project_id=project_id,
            material_code=payload.material_code,
            material_name=payload.material_name,
            available_quantity=payload.available_quantity,
            unit=payload.unit,
            warehouse_location=payload.warehouse_location,
        )
        db.commit()
        return {
            "id": rec.id,
            "material_code": rec.material_code,
            "available_quantity": rec.available_quantity,
            "warehouse_location": rec.warehouse_location,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
