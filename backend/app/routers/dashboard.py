"""Dashboard API router aggregating portfolio-wide engineering and cost KPIs."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import BOQItem, MaterialCalculation, Project, QuantityCalculation, ValidationIssue
from app.services.cost_engine import calculate_project_cost_summary

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("")
def get_dashboard(db: Session = Depends(get_db)):
    projects = db.query(Project).order_by(Project.updated_at.desc()).all()
    active_projects = [p for p in projects if p.status == "active"]

    total_value = 0.0
    cost_distribution = []
    boq_completed_projects = 0

    for p in projects:
        if p.status == "archived":
            continue
        cost = calculate_project_cost_summary(db, p.id)
        total_value += cost["grand_total"]
        cost_distribution.append({
            "project_id": p.id,
            "project_name": p.name,
            "code": p.code,
            "estimated_cost": cost["grand_total"],
            "direct_subtotal": cost["direct_subtotal"],
        })
        boq_cnt = db.query(BOQItem).filter(BOQItem.project_id == p.id).count()
        if boq_cnt > 0:
            boq_completed_projects += 1

    active_ids = [p.id for p in active_projects]
    qcalcs = (
        db.query(QuantityCalculation)
        .filter(QuantityCalculation.project_id.in_(active_ids))
        .order_by(QuantityCalculation.calculated_at.desc())
        .all()
        if active_ids
        else []
    )
    total_concrete = round(sum(q.net_quantity for q in qcalcs if q.activity_type in ("rcc", "pcc")), 2)

    mcalcs = (
        db.query(MaterialCalculation)
        .filter(MaterialCalculation.project_id.in_(active_ids))
        .all()
        if active_ids
        else []
    )
    mat_totals: dict[str, dict] = {}
    for m in mcalcs:
        b = mat_totals.setdefault(m.material_code, {"material_code": m.material_code, "material_name": m.material_name, "unit": m.unit, "final_quantity": 0.0})
        b["final_quantity"] += m.final_quantity
    material_chart = [
        {**v, "final_quantity": round(v["final_quantity"], 2)}
        for v in sorted(mat_totals.values(), key=lambda x: x["final_quantity"], reverse=True)
    ]

    pending_issues = (
        db.query(ValidationIssue)
        .filter(ValidationIssue.project_id.in_(active_ids), ValidationIssue.is_resolved.is_(False))
        .count()
        if active_ids
        else 0
    )

    recent_calcs = [
        {
            "id": q.id,
            "project_id": q.project_id,
            "activity_type": q.activity_type,
            "description": q.description,
            "net_quantity": q.net_quantity,
            "unit": q.unit,
            "trace_id": q.trace_id,
            "calculated_at": q.calculated_at.isoformat() if q.calculated_at else None,
        }
        for q in qcalcs[:10]
    ]

    return {
        "kpis": {
            "total_projects": len(projects),
            "active_projects": len(active_projects),
            "total_estimated_value": round(total_value, 2),
            "total_concrete_m3": total_concrete,
            "total_material_lines": len(mcalcs),
            "boq_completion_pct": round((boq_completed_projects / len(active_projects) * 100.0) if active_projects else 0.0, 1),
            "pending_validation_issues": pending_issues,
        },
        "recent_projects": [
            {
                "id": p.id,
                "name": p.name,
                "code": p.code,
                "location": p.location,
                "building_type": p.building_type,
                "num_floors": p.num_floors,
                "built_up_area_sqm": p.built_up_area_sqm,
                "status": p.status,
                "is_demo": p.is_demo,
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in projects[:6]
        ],
        "recent_calculations": recent_calcs,
        "project_cost_distribution": cost_distribution,
        "material_consumption": material_chart,
    }
