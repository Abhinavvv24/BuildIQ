"""Cost Estimation and Cross-Project Cost Comparison router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Project
from app.schemas import CostConfigUpdate
from app.services.cost_engine import calculate_project_cost_summary, get_or_create_cost_config

router = APIRouter(tags=["Cost Estimation"])


@router.get("/api/projects/{project_id}/cost")
def get_project_cost(project_id: int, db: Session = Depends(get_db)):
    try:
        res = calculate_project_cost_summary(db, project_id, persist_trace=True)
        db.commit()
        return res
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.put("/api/projects/{project_id}/cost/config")
def update_cost_config(project_id: int, payload: CostConfigUpdate, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    cfg = get_or_create_cost_config(db, project_id)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(cfg, k, v)
    db.flush()
    res = calculate_project_cost_summary(db, project_id, persist_trace=True)
    db.commit()
    return res


@router.get("/api/costs/compare")
def compare_project_costs(db: Session = Depends(get_db)):
    projects = db.query(Project).filter(Project.status != "archived").order_by(Project.id).all()
    rows = []
    for p in projects:
        c = calculate_project_cost_summary(db, p.id)
        rows.append({
            "project_id": p.id,
            "project_name": p.name,
            "code": p.code,
            "built_up_area_sqm": p.built_up_area_sqm,
            "direct_subtotal": c["direct_subtotal"],
            "grand_total": c["grand_total"],
            "cost_per_sqm": c["cost_per_sqm"],
            "material": c["components"]["material"],
            "labour": c["components"]["labour"],
            "equipment": c["components"]["equipment"],
        })
    return rows
