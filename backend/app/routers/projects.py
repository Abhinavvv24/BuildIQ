"""Projects CRUD, Duplicate, Archive, Recalculate, and Demo Reset router."""

from __future__ import annotations

import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditLog, BuildingElement, CostConfig, Project
from app.schemas import ProjectCreate, ProjectUpdate
from app.services.boq_engine import generate_project_boq
from app.services.cost_engine import calculate_project_cost_summary
from app.services.material_engine import recalculate_project_materials
from app.services.procurement_engine import sync_project_procurement
from app.services.quantity_engine import recalculate_project_quantities
from app.services.seed_service import ensure_demo_project
from app.services.validation_engine import run_project_validation

router = APIRouter(prefix="/api/projects", tags=["Projects"])


def _serialize_project(db: Session, p: Project) -> dict:
    cost = calculate_project_cost_summary(db, p.id)
    el_count = db.query(BuildingElement).filter(BuildingElement.project_id == p.id).count()
    return {
        "id": p.id,
        "name": p.name,
        "code": p.code,
        "location": p.location,
        "building_type": p.building_type,
        "construction_type": p.construction_type,
        "num_floors": p.num_floors,
        "built_up_area_sqm": p.built_up_area_sqm,
        "plot_length_m": p.plot_length_m,
        "plot_width_m": p.plot_width_m,
        "typical_floor_height_m": p.typical_floor_height_m,
        "description": p.description,
        "status": p.status,
        "is_demo": p.is_demo,
        "assumptions_notes": p.assumptions_notes,
        "element_count": el_count,
        "estimated_cost": cost["grand_total"],
        "cost_per_sqm": cost["cost_per_sqm"],
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }


@router.get("")
def list_projects(include_archived: bool = True, db: Session = Depends(get_db)):
    q = db.query(Project)
    if not include_archived:
        q = q.filter(Project.status != "archived")
    projects = q.order_by(Project.id.desc()).all()
    return [_serialize_project(db, p) for p in projects]


@router.post("", status_code=201)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)):
    code = (payload.code or f"PRJ-{uuid.uuid4().hex[:6].upper()}").strip()
    if db.query(Project).filter(Project.code == code).first():
        code = f"{code}-{uuid.uuid4().hex[:4].upper()}"

    project = Project(
        name=payload.name.strip(),
        code=code,
        location=payload.location,
        building_type=payload.building_type,
        construction_type=payload.construction_type,
        num_floors=payload.num_floors,
        built_up_area_sqm=payload.built_up_area_sqm,
        plot_length_m=payload.plot_length_m,
        plot_width_m=payload.plot_width_m,
        typical_floor_height_m=payload.typical_floor_height_m,
        description=payload.description,
        assumptions_notes=payload.assumptions_notes,
        status="active",
    )
    db.add(project)
    db.flush()
    db.add(CostConfig(project_id=project.id))
    db.add(AuditLog(project_id=project.id, action="project_created", entity_type="project", entity_id=project.id, summary=f"Created project '{project.name}' ({project.code})."))
    db.commit()
    db.refresh(project)
    return _serialize_project(db, project)


@router.get("/{project_id}")
def get_project(project_id: int, db: Session = Depends(get_db)):
    p = db.query(Project).filter(Project.id == project_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    return _serialize_project(db, p)


@router.put("/{project_id}")
def update_project(project_id: int, payload: ProjectUpdate, db: Session = Depends(get_db)):
    p = db.query(Project).filter(Project.id == project_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(p, k, v)
    db.add(AuditLog(project_id=p.id, action="project_updated", entity_type="project", entity_id=p.id, summary=f"Updated project '{p.name}'."))
    db.commit()
    db.refresh(p)
    return _serialize_project(db, p)


@router.delete("/{project_id}")
def delete_project(project_id: int, db: Session = Depends(get_db)):
    p = db.query(Project).filter(Project.id == project_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    db.delete(p)
    db.commit()
    return {"deleted": True, "project_id": project_id}


@router.post("/{project_id}/duplicate", status_code=201)
def duplicate_project(project_id: int, db: Session = Depends(get_db)):
    src = db.query(Project).filter(Project.id == project_id).first()
    if not src:
        raise HTTPException(status_code=404, detail="Project not found")
    dup = Project(
        name=f"{src.name} (Copy)",
        code=f"{src.code}-COPY-{uuid.uuid4().hex[:4].upper()}",
        location=src.location,
        building_type=src.building_type,
        construction_type=src.construction_type,
        num_floors=src.num_floors,
        built_up_area_sqm=src.built_up_area_sqm,
        plot_length_m=src.plot_length_m,
        plot_width_m=src.plot_width_m,
        typical_floor_height_m=src.typical_floor_height_m,
        description=src.description,
        assumptions_notes=src.assumptions_notes,
        status="active",
        is_demo=False,
    )
    db.add(dup)
    db.flush()

    if src.cost_config:
        c = src.cost_config
        db.add(CostConfig(
            project_id=dup.id, overhead_pct=c.overhead_pct, contingency_pct=c.contingency_pct,
            tax_pct=c.tax_pct, profit_margin_pct=c.profit_margin_pct, other_charges_flat=c.other_charges_flat,
            other_charges_label=c.other_charges_label, currency_code=c.currency_code, currency_symbol=c.currency_symbol,
        ))
    else:
        db.add(CostConfig(project_id=dup.id))

    for el in src.elements:
        db.add(BuildingElement(
            project_id=dup.id, name=el.name, element_type=el.element_type, category=el.category,
            floor_level=el.floor_level, unit=el.unit, count=el.count, length_m=el.length_m,
            width_m=el.width_m, height_or_depth_m=el.height_or_depth_m, thickness_m=el.thickness_m,
            openings_area_sqm=el.openings_area_sqm, extra_params=dict(el.extra_params or {}),
            concrete_grade=el.concrete_grade, mortar_ratio=el.mortar_ratio,
            include_formwork=el.include_formwork, notes=el.notes,
        ))
    db.flush()
    recalculate_project_quantities(db, dup.id)
    recalculate_project_materials(db, dup.id)
    generate_project_boq(db, dup.id)
    calculate_project_cost_summary(db, dup.id, persist_trace=True)
    run_project_validation(db, dup.id)
    sync_project_procurement(db, dup.id)
    db.commit()
    db.refresh(dup)
    return _serialize_project(db, dup)


@router.post("/{project_id}/archive")
def archive_project(project_id: int, db: Session = Depends(get_db)):
    p = db.query(Project).filter(Project.id == project_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    p.status = "active" if p.status == "archived" else "archived"
    db.commit()
    return _serialize_project(db, p)


@router.post("/{project_id}/recalculate")
def recalculate_all(project_id: int, db: Session = Depends(get_db)):
    p = db.query(Project).filter(Project.id == project_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Project not found")
    q = recalculate_project_quantities(db, project_id)
    m = recalculate_project_materials(db, project_id)
    b = generate_project_boq(db, project_id)
    c = calculate_project_cost_summary(db, project_id, persist_trace=True)
    v = run_project_validation(db, project_id)
    pr = sync_project_procurement(db, project_id)
    db.commit()
    return {
        "project_id": project_id,
        "quantities_count": len(q),
        "materials_count": len(m),
        "boq_items_count": len(b),
        "grand_total": c["grand_total"],
        "data_quality_score": v["data_quality_score"],
        "procurement_items": len(pr),
    }


@router.post("/demo/reset")
def reset_demo_project(db: Session = Depends(get_db)):
    p = ensure_demo_project(db, force=True)
    return _serialize_project(db, p)
