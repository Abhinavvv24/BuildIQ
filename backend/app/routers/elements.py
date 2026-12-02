"""Building Elements CRUD with automatic quantity, material, BOQ, and validation refresh."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditLog, BuildingElement, Project
from app.schemas import BuildingElementCreate, BuildingElementUpdate
from app.services.boq_engine import generate_project_boq
from app.services.material_engine import recalculate_project_materials
from app.services.procurement_engine import sync_project_procurement
from app.services.quantity_engine import ELEMENT_CATEGORY_MAP, recalculate_element_quantities
from app.services.validation_engine import run_project_validation

router = APIRouter(tags=["Building Elements"])


def _serialize_element(el: BuildingElement) -> dict:
    return {
        "id": el.id,
        "project_id": el.project_id,
        "name": el.name,
        "element_type": el.element_type,
        "category": el.category,
        "floor_level": el.floor_level,
        "unit": el.unit,
        "count": el.count,
        "length_m": el.length_m,
        "width_m": el.width_m,
        "height_or_depth_m": el.height_or_depth_m,
        "thickness_m": el.thickness_m,
        "openings_area_sqm": el.openings_area_sqm,
        "extra_params": el.extra_params or {},
        "concrete_grade": el.concrete_grade,
        "mortar_ratio": el.mortar_ratio,
        "include_formwork": el.include_formwork,
        "notes": el.notes,
        "quantities": [
            {
                "id": q.id,
                "activity_type": q.activity_type,
                "description": q.description,
                "net_quantity": q.net_quantity,
                "unit": q.unit,
                "trace_id": q.trace_id,
            }
            for q in el.quantity_calculations
        ],
    }


def _cascade_project_refresh(db: Session, project_id: int) -> None:
    recalculate_project_materials(db, project_id)
    generate_project_boq(db, project_id)
    sync_project_procurement(db, project_id)
    run_project_validation(db, project_id)


@router.get("/api/projects/{project_id}/elements")
def list_elements(project_id: int, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    rows = db.query(BuildingElement).filter(BuildingElement.project_id == project_id).order_by(BuildingElement.id).all()
    return [_serialize_element(r) for r in rows]


@router.post("/api/projects/{project_id}/elements", status_code=201)
def create_element(project_id: int, payload: BuildingElementCreate, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    if payload.element_type not in ELEMENT_CATEGORY_MAP:
        raise HTTPException(status_code=400, detail=f"Unsupported element_type '{payload.element_type}'")

    cat = ELEMENT_CATEGORY_MAP[payload.element_type]
    unit = "kg" if cat == "reinforcement" else ("m2" if cat == "finishing" else "m3")

    el = BuildingElement(
        project_id=project_id,
        name=payload.name.strip(),
        element_type=payload.element_type,
        category=cat,
        floor_level=payload.floor_level,
        unit=unit,
        count=payload.count,
        length_m=payload.length_m,
        width_m=payload.width_m,
        height_or_depth_m=payload.height_or_depth_m,
        thickness_m=payload.thickness_m,
        openings_area_sqm=payload.openings_area_sqm,
        extra_params=payload.extra_params,
        concrete_grade=payload.concrete_grade,
        mortar_ratio=payload.mortar_ratio,
        include_formwork=payload.include_formwork,
        notes=payload.notes,
    )
    db.add(el)
    db.flush()
    try:
        recalculate_element_quantities(db, el)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))

    _cascade_project_refresh(db, project_id)
    db.add(AuditLog(project_id=project_id, action="element_created", entity_type="building_element", entity_id=el.id, summary=f"Added {el.element_type} '{el.name}'."))
    db.commit()
    db.refresh(el)
    return _serialize_element(el)


@router.put("/api/elements/{element_id}")
def update_element(element_id: int, payload: BuildingElementUpdate, db: Session = Depends(get_db)):
    el = db.query(BuildingElement).filter(BuildingElement.id == element_id).first()
    if not el:
        raise HTTPException(status_code=404, detail="Building element not found")
    data = payload.model_dump(exclude_unset=True)
    if "element_type" in data and data["element_type"] not in ELEMENT_CATEGORY_MAP:
        raise HTTPException(status_code=400, detail=f"Unsupported element_type '{data['element_type']}'")
    for k, v in data.items():
        setattr(el, k, v)
    el.category = ELEMENT_CATEGORY_MAP[el.element_type]
    try:
        recalculate_element_quantities(db, el)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))

    _cascade_project_refresh(db, el.project_id)
    db.add(AuditLog(project_id=el.project_id, action="element_updated", entity_type="building_element", entity_id=el.id, summary=f"Updated '{el.name}' and recalculated quantities/materials/BOQ."))
    db.commit()
    db.refresh(el)
    return _serialize_element(el)


@router.delete("/api/elements/{element_id}")
def delete_element(element_id: int, db: Session = Depends(get_db)):
    el = db.query(BuildingElement).filter(BuildingElement.id == element_id).first()
    if not el:
        raise HTTPException(status_code=404, detail="Building element not found")
    pid = el.project_id
    name = el.name
    db.delete(el)
    db.flush()
    _cascade_project_refresh(db, pid)
    db.add(AuditLog(project_id=pid, action="element_deleted", entity_type="building_element", entity_id=element_id, summary=f"Deleted '{name}' and refreshed project estimates."))
    db.commit()
    return {"deleted": True, "element_id": element_id}
