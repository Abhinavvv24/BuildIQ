"""Carbon Intelligence router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import CarbonFactor, Project
from app.schemas import CarbonFactorUpdateIn
from app.services.carbon_engine import calculate_project_carbon, ensure_default_carbon_factors

router = APIRouter(tags=["Carbon Intelligence"])


@router.get("/api/projects/{project_id}/carbon")
def get_project_carbon(project_id: int, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    res = calculate_project_carbon(db, project_id)
    db.commit()
    return res


@router.get("/api/carbon/factors")
def list_carbon_factors(db: Session = Depends(get_db)):
    ensure_default_carbon_factors(db)
    db.commit()
    rows = db.query(CarbonFactor).order_by(CarbonFactor.material_code).all()
    return [
        {
            "id": f.id,
            "material_code": f.material_code,
            "material_name": f.material_name,
            "factor_kgco2e_per_unit": f.factor_kgco2e_per_unit,
            "unit": f.unit,
            "source": f.source,
            "publication_date": f.publication_date,
            "geographic_scope": f.geographic_scope,
            "assumptions": f.assumptions,
        }
        for f in rows
    ]


@router.put("/api/carbon/factors/{factor_id}")
def update_carbon_factor(factor_id: int, payload: CarbonFactorUpdateIn, db: Session = Depends(get_db)):
    cf = db.query(CarbonFactor).filter(CarbonFactor.id == factor_id).first()
    if not cf:
        raise HTTPException(status_code=404, detail="Carbon factor not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(cf, k, v)
    db.commit()
    return {
        "id": cf.id,
        "material_code": cf.material_code,
        "factor_kgco2e_per_unit": cf.factor_kgco2e_per_unit,
        "source": cf.source,
    }
