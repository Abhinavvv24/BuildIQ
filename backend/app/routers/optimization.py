"""Material Optimization router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import OptimizationResult, Project
from app.schemas import OptimizationRunIn
from app.services.optimization_engine import run_material_optimization

router = APIRouter(tags=["Material Optimization"])


def _serialize_opt(o: OptimizationResult) -> dict:
    return {
        "id": o.id,
        "project_id": o.project_id,
        "strategy_code": o.strategy_code,
        "title": o.title,
        "material_code": o.material_code,
        "current_requirement": o.current_requirement,
        "optimized_requirement": o.optimized_requirement,
        "unit": o.unit,
        "estimated_cost_savings": o.estimated_cost_savings,
        "improvement_pct": o.improvement_pct,
        "trade_offs": o.trade_offs,
        "assumptions": o.assumptions,
        "safety_notice": o.safety_notice,
    }


@router.get("/api/projects/{project_id}/optimizations")
def list_optimizations(project_id: int, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    rows = db.query(OptimizationResult).filter(OptimizationResult.project_id == project_id).all()
    if not rows:
        rows = run_material_optimization(db, project_id)
        db.commit()
    total_savings = round(sum(r.estimated_cost_savings for r in rows), 2)
    return {"total_estimated_savings": total_savings, "items": [_serialize_opt(r) for r in rows]}


@router.post("/api/projects/{project_id}/optimizations/run")
def run_optimizations(project_id: int, payload: OptimizationRunIn, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    rows = run_material_optimization(
        db,
        project_id=project_id,
        target_wastage_reduction_pct=payload.target_wastage_reduction_pct,
        include_tile_layout_opt=payload.include_tile_layout_opt,
        include_stock_netting=payload.include_stock_netting,
        include_rmc_batching=payload.include_rmc_batching,
    )
    db.commit()
    total_savings = round(sum(r.estimated_cost_savings for r in rows), 2)
    return {"total_estimated_savings": total_savings, "items": [_serialize_opt(r) for r in rows]}
