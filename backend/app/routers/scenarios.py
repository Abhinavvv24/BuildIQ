"""Scenario Lab router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Project, Scenario
from app.schemas import ScenarioCreate
from app.services.scenario_engine import create_and_run_scenario

router = APIRouter(tags=["Scenario Lab"])


def _serialize_scenario(s: Scenario) -> dict:
    return {
        "id": s.id,
        "project_id": s.project_id,
        "name": s.name,
        "description": s.description,
        "baseline_cost": s.baseline_cost,
        "scenario_cost": s.scenario_cost,
        "cost_delta": s.cost_delta,
        "cost_delta_pct": s.cost_delta_pct,
        "results": s.results_json,
        "changes": [
            {
                "id": c.id,
                "parameter_type": c.parameter_type,
                "target_scope": c.target_scope,
                "original_value": c.original_value,
                "new_value": c.new_value,
                "notes": c.notes,
            }
            for c in s.changes
        ],
        "created_at": s.created_at.isoformat() if s.created_at else None,
    }


@router.get("/api/projects/{project_id}/scenarios")
def list_scenarios(project_id: int, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    rows = db.query(Scenario).filter(Scenario.project_id == project_id).order_by(Scenario.id.desc()).all()
    return [_serialize_scenario(r) for r in rows]


@router.post("/api/projects/{project_id}/scenarios", status_code=201)
def create_scenario(project_id: int, payload: ScenarioCreate, db: Session = Depends(get_db)):
    try:
        scen = create_and_run_scenario(
            db,
            project_id=project_id,
            name=payload.name,
            description=payload.description,
            changes=[c.model_dump() for c in payload.changes],
        )
        db.commit()
        return _serialize_scenario(scen)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/api/scenarios/{scenario_id}")
def delete_scenario(scenario_id: int, db: Session = Depends(get_db)):
    s = db.query(Scenario).filter(Scenario.id == scenario_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Scenario not found")
    db.delete(s)
    db.commit()
    return {"deleted": True, "scenario_id": scenario_id}
