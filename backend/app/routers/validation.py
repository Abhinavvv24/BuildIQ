"""Audit, Validation Engine, and Audit Log router."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditLog, Project, ValidationIssue
from app.services.validation_engine import run_project_validation

router = APIRouter(tags=["Audit & Validation"])


def _serialize_issue(iss: ValidationIssue) -> dict:
    return {
        "id": iss.id,
        "project_id": iss.project_id,
        "severity": iss.severity,
        "code": iss.code,
        "title": iss.title,
        "explanation": iss.explanation,
        "suggested_action": iss.suggested_action,
        "affected_entity_type": iss.affected_entity_type,
        "affected_entity_id": iss.affected_entity_id,
        "affected_label": iss.affected_label,
        "is_resolved": iss.is_resolved,
        "created_at": iss.created_at.isoformat() if iss.created_at else None,
    }


@router.get("/api/projects/{project_id}/validation")
def get_validation(project_id: int, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    issues = db.query(ValidationIssue).filter(ValidationIssue.project_id == project_id).order_by(ValidationIssue.id).all()
    if not issues:
        res = run_project_validation(db, project_id)
        db.commit()
        return {**res, "issues": [_serialize_issue(i) for i in res["issues"]]}

    active = [i for i in issues if not i.is_resolved]
    errors = sum(1 for i in active if i.severity == "error")
    warnings = sum(1 for i in active if i.severity == "warning")
    infos = sum(1 for i in active if i.severity == "info")
    score = max(0, min(100, 100 - (errors * 18) - (warnings * 6) - (infos * 1)))
    return {
        "project_id": project_id,
        "data_quality_score": score,
        "summary": {"errors": errors, "warnings": warnings, "info": infos, "total": len(active)},
        "issues": [_serialize_issue(i) for i in issues],
    }


@router.post("/api/projects/{project_id}/validation/run")
def run_validation(project_id: int, db: Session = Depends(get_db)):
    try:
        res = run_project_validation(db, project_id)
        db.commit()
        return {**res, "issues": [_serialize_issue(i) for i in res["issues"]]}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/api/validation/issues/{issue_id}/resolve")
def resolve_issue(issue_id: int, db: Session = Depends(get_db)):
    iss = db.query(ValidationIssue).filter(ValidationIssue.id == issue_id).first()
    if not iss:
        raise HTTPException(status_code=404, detail="Validation issue not found")
    iss.is_resolved = not iss.is_resolved
    db.commit()
    return _serialize_issue(iss)


@router.get("/api/projects/{project_id}/audit-logs")
def get_audit_logs(project_id: int, db: Session = Depends(get_db)):
    rows = db.query(AuditLog).filter(AuditLog.project_id == project_id).order_by(AuditLog.id.desc()).limit(100).all()
    return [
        {
            "id": r.id,
            "action": r.action,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "summary": r.summary,
            "before_json": r.before_json,
            "after_json": r.after_json,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
