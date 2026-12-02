"""PDF & Excel Reporting router."""

from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Project, ReportRecord
from app.schemas import ExcelReportRequest, PdfReportRequest
from app.services.report_service import (
    ALL_SECTIONS,
    EXCEL_WORKBOOK_TITLES,
    PDF_REPORT_TITLES,
    generate_excel_workbook,
    generate_pdf_report,
)

router = APIRouter(tags=["Reports"])


@router.get("/api/reports/catalog")
def get_report_catalog():
    return {
        "pdf_types": [{"id": k, "title": v} for k, v in PDF_REPORT_TITLES.items()],
        "excel_types": [{"id": k, "title": v} for k, v in EXCEL_WORKBOOK_TITLES.items()],
        "sections": ALL_SECTIONS,
    }


@router.get("/api/projects/{project_id}/reports")
def list_project_reports(project_id: int, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    rows = db.query(ReportRecord).filter(ReportRecord.project_id == project_id).order_by(ReportRecord.id.desc()).all()
    return [
        {
            "id": r.id,
            "project_id": r.project_id,
            "report_type": r.report_type,
            "format": r.format,
            "filename": r.filename,
            "sections": r.sections_json,
            "download_url": f"/api/reports/{r.id}/download",
            "generated_at": r.generated_at.isoformat() if r.generated_at else None,
        }
        for r in rows
    ]


@router.post("/api/projects/{project_id}/reports/pdf", status_code=201)
def create_pdf_report(project_id: int, payload: PdfReportRequest, db: Session = Depends(get_db)):
    try:
        rec = generate_pdf_report(db, project_id, report_type=payload.report_type, sections=payload.sections)
        db.commit()
        return {
            "id": rec.id,
            "report_type": rec.report_type,
            "format": rec.format,
            "filename": rec.filename,
            "download_url": f"/api/reports/{rec.id}/download",
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/api/projects/{project_id}/reports/excel", status_code=201)
def create_excel_report(project_id: int, payload: ExcelReportRequest, db: Session = Depends(get_db)):
    try:
        rec = generate_excel_workbook(db, project_id, workbook_type=payload.workbook_type)
        db.commit()
        return {
            "id": rec.id,
            "report_type": rec.report_type,
            "format": rec.format,
            "filename": rec.filename,
            "download_url": f"/api/reports/{rec.id}/download",
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/reports/{report_id}/download")
def download_report(report_id: int, db: Session = Depends(get_db)):
    rec = db.query(ReportRecord).filter(ReportRecord.id == report_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Report not found")
    path = (settings.report_dir / Path(rec.filename).name).resolve()
    if not path.exists() or path.parent != settings.report_dir.resolve():
        raise HTTPException(status_code=404, detail="Report file missing on disk")
    media = "application/pdf" if rec.format == "pdf" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return FileResponse(str(path), media_type=media, filename=rec.filename)
