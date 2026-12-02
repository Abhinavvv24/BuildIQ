"""Drawing Intelligence router: secure upload, preview rendering, verification, and import."""

from __future__ import annotations

from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import DetectedDrawingElement, DrawingUpload, Project
from app.schemas import DrawingElementIn, DrawingElementUpdateIn
from app.services.boq_engine import generate_project_boq
from app.services.drawing_engine import import_verified_drawing_elements, process_drawing_upload
from app.services.material_engine import recalculate_project_materials
from app.services.procurement_engine import sync_project_procurement
from app.services.validation_engine import run_project_validation

router = APIRouter(tags=["Drawing Intelligence"])


def _serialize_drawing(d: DrawingUpload) -> dict:
    return {
        "id": d.id,
        "project_id": d.project_id,
        "original_filename": d.original_filename,
        "file_type": d.file_type,
        "file_size_bytes": d.file_size_bytes,
        "page_count": d.page_count,
        "preview_url": f"/api/drawings/{d.id}/preview" if d.preview_image_path else None,
        "extracted_text": d.extracted_text,
        "analysis_notes": d.analysis_notes,
        "status": d.status,
        "uploaded_at": d.uploaded_at.isoformat() if d.uploaded_at else None,
        "detected_elements": [
            {
                "id": el.id,
                "drawing_id": el.drawing_id,
                "label": el.label,
                "element_type": el.element_type,
                "floor_level": el.floor_level,
                "detected_text": el.detected_text,
                "length_m": el.length_m,
                "width_m": el.width_m,
                "height_or_depth_m": el.height_or_depth_m,
                "thickness_m": el.thickness_m,
                "count": el.count,
                "confidence": el.confidence,
                "is_verified": el.is_verified,
                "imported_element_id": el.imported_element_id,
            }
            for el in d.detected_elements
        ],
    }


@router.get("/api/projects/{project_id}/drawings")
def list_drawings(project_id: int, db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    rows = db.query(DrawingUpload).filter(DrawingUpload.project_id == project_id).order_by(DrawingUpload.id.desc()).all()
    return [_serialize_drawing(r) for r in rows]


@router.post("/api/projects/{project_id}/drawings/upload", status_code=201)
async def upload_drawing(project_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not db.query(Project).filter(Project.id == project_id).first():
        raise HTTPException(status_code=404, detail="Project not found")
    raw = await file.read()
    try:
        drawing = process_drawing_upload(db, project_id, file.filename or "drawing.pdf", raw)
        db.commit()
        return _serialize_drawing(drawing)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/drawings/{drawing_id}/preview")
def get_drawing_preview(drawing_id: int, db: Session = Depends(get_db)):
    d = db.query(DrawingUpload).filter(DrawingUpload.id == drawing_id).first()
    if not d or not d.preview_image_path:
        raise HTTPException(status_code=404, detail="Preview not found")
    path = (settings.upload_dir / Path(d.preview_image_path).name).resolve()
    if not path.exists() or path.parent != settings.upload_dir.resolve():
        raise HTTPException(status_code=404, detail="Preview image missing")
    return FileResponse(str(path), media_type="image/png")


@router.post("/api/drawings/{drawing_id}/elements", status_code=201)
def add_manual_drawing_element(drawing_id: int, payload: DrawingElementIn, db: Session = Depends(get_db)):
    d = db.query(DrawingUpload).filter(DrawingUpload.id == drawing_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Drawing not found")
    det = DetectedDrawingElement(
        drawing_id=drawing_id,
        label=payload.label,
        element_type=payload.element_type,
        floor_level=payload.floor_level,
        detected_text=payload.detected_text,
        length_m=payload.length_m,
        width_m=payload.width_m,
        height_or_depth_m=payload.height_or_depth_m,
        thickness_m=payload.thickness_m,
        count=payload.count,
        confidence=1.0,
        is_verified=payload.is_verified,
    )
    db.add(det)
    db.commit()
    db.refresh(d)
    return _serialize_drawing(d)


@router.put("/api/drawing-elements/{det_id}")
def update_drawing_element(det_id: int, payload: DrawingElementUpdateIn, db: Session = Depends(get_db)):
    det = db.query(DetectedDrawingElement).filter(DetectedDrawingElement.id == det_id).first()
    if not det:
        raise HTTPException(status_code=404, detail="Detected drawing element not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(det, k, v)
    db.commit()
    return {
        "id": det.id,
        "label": det.label,
        "element_type": det.element_type,
        "length_m": det.length_m,
        "width_m": det.width_m,
        "height_or_depth_m": det.height_or_depth_m,
        "thickness_m": det.thickness_m,
        "count": det.count,
        "is_verified": det.is_verified,
        "imported_element_id": det.imported_element_id,
    }


@router.post("/api/drawings/{drawing_id}/import-verified")
def import_verified(drawing_id: int, db: Session = Depends(get_db)):
    d = db.query(DrawingUpload).filter(DrawingUpload.id == drawing_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Drawing not found")
    try:
        created = import_verified_drawing_elements(db, drawing_id)
        recalculate_project_materials(db, d.project_id)
        generate_project_boq(db, d.project_id)
        sync_project_procurement(db, d.project_id)
        run_project_validation(db, d.project_id)
        db.commit()
        return {"imported_count": len(created), "element_ids": [e.id for e in created]}
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc))
