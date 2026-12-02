"""Drawing Intelligence Engine: Secure upload, PDF/Image inspection, heuristic dimension parsing,
and mandatory human-verification workflow before creating project BuildingElements.
"""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Any

import pymupdf as fitz  # PyMuPDF
from PIL import Image
from sqlalchemy.orm import Session

from app.config import settings
from app.models import BuildingElement, DetectedDrawingElement, DrawingUpload
from app.services.quantity_engine import ELEMENT_CATEGORY_MAP, recalculate_element_quantities


ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}


def _infer_element_type(label_text: str) -> str:
    t = label_text.lower()
    if "footing" in t or "ftg" in t:
        return "isolated_footing"
    if "col" in t or re.search(r"\bc\d+\b", t):
        return "column"
    if "beam" in t or re.search(r"\b[pgfb]b\d+\b", t):
        return "beam"
    if "stair" in t:
        return "staircase"
    if "wall" in t or "masonry" in t:
        return "external_wall" if "ext" in t else "internal_wall"
    if "plaster" in t:
        return "internal_plaster"
    if "tile" in t or "floor" in t:
        return "flooring"
    return "slab"


def _extract_candidates_from_text(text: str) -> list[dict[str, Any]]:
    """Parse common architectural/structural dimension patterns from extracted PDF text."""
    candidates: list[dict[str, Any]] = []
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    # Pattern 1: e.g. "S1 Slab 5.5m x 4.2m x 0.125m" or "Living Room 4.5 x 3.8"
    dim_pat = re.compile(
        r"(?P<label>[A-Za-z0-9\-\s_/]{2,40}?)\s*[:\-]?\s*"
        r"(?P<d1>\d+(?:\.\d+)?)\s*(?P<u1>mm|m|ft)?\s*[x×\*]\s*"
        r"(?P<d2>\d+(?:\.\d+)?)\s*(?P<u2>mm|m|ft)?"
        r"(?:\s*[x×\*]\s*(?P<d3>\d+(?:\.\d+)?)\s*(?P<u3>mm|m|ft)?)?",
        re.IGNORECASE,
    )

    seen = set()
    for ln in lines[:250]:
        for m in dim_pat.finditer(ln):
            label = re.sub(r"\s+", " ", m.group("label")).strip(" :-")
            if not label or len(label) < 2:
                label = "Detected Element"
            d1 = float(m.group("d1"))
            d2 = float(m.group("d2"))
            d3 = float(m.group("d3")) if m.group("d3") else 0.0
            u = (m.group("u1") or m.group("u2") or m.group("u3") or "").lower()

            def to_m(val: float, unit_str: str) -> float:
                if unit_str == "mm" or (not unit_str and val > 30):
                    return round(val / 1000.0, 3)
                if unit_str == "ft":
                    return round(val * 0.3048, 3)
                return round(val, 3)

            L = to_m(d1, m.group("u1") or u)
            W = to_m(d2, m.group("u2") or u)
            T_or_H = to_m(d3, m.group("u3") or u) if d3 > 0 else 0.0

            etype = _infer_element_type(label)
            if etype == "slab" and T_or_H == 0.0:
                T_or_H = 0.125
            elif etype == "column" and T_or_H == 0.0:
                T_or_H = 3.0

            sig = (label.lower(), L, W, T_or_H)
            if sig in seen or L <= 0 or W <= 0:
                continue
            seen.add(sig)

            candidates.append({
                "label": label[:80],
                "element_type": etype,
                "floor_level": "Ground Floor",
                "detected_text": m.group(0)[:180],
                "length_m": L,
                "width_m": W if etype not in ("internal_wall", "external_wall") else 0.0,
                "height_or_depth_m": T_or_H if etype in ("column", "beam", "internal_wall", "external_wall") else 0.0,
                "thickness_m": T_or_H if etype in ("slab", "isolated_footing", "foundation") else (0.23 if etype == "external_wall" else 0.0),
                "count": 1,
                "confidence": 0.72 if m.group("u1") or m.group("u2") else 0.55,
            })
            if len(candidates) >= 25:
                return candidates

    return candidates


def process_drawing_upload(
    db: Session,
    project_id: int,
    original_filename: str,
    raw_bytes: bytes,
) -> DrawingUpload:
    """Validate, securely store, preview, and parse an uploaded PDF/PNG/JPG drawing."""
    if not raw_bytes:
        raise ValueError("Uploaded file is empty.")
    if len(raw_bytes) > settings.max_upload_bytes:
        raise ValueError(f"File exceeds maximum allowed size of {settings.max_upload_mb} MB.")

    safe_name = Path(original_filename).name
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file type '{ext}'. Allowed: PDF, PNG, JPG, JPEG.")

    stored_name = f"{uuid.uuid4().hex}{ext}"
    stored_path = (settings.upload_dir / stored_name).resolve()
    stored_path.write_bytes(raw_bytes)

    preview_name = f"{stored_path.stem}_preview.png"
    preview_path = (settings.upload_dir / preview_name).resolve()

    page_count = 1
    extracted_text = ""
    analysis_notes = ""
    candidates: list[dict[str, Any]] = []

    if ext == ".pdf":
        doc = fitz.open(str(stored_path))
        try:
            page_count = len(doc)
            if page_count == 0:
                raise ValueError("PDF contains 0 pages.")
            texts = []
            for pno in range(min(page_count, 5)):
                texts.append(f"--- Page {pno + 1} ---\n" + doc[pno].get_text("text"))
            extracted_text = "\n".join(texts).strip()
            pix = doc[0].get_pixmap(dpi=150)
            pix.save(str(preview_path))
        finally:
            doc.close()

        candidates = _extract_candidates_from_text(extracted_text)
        if candidates:
            analysis_notes = (
                f"Extracted text from {page_count} PDF page(s) and identified {len(candidates)} candidate dimension string(s). "
                "Human verification is mandatory before importing into project quantities."
            )
        else:
            analysis_notes = (
                f"Rendered {page_count} PDF page(s). No vector dimension strings matched automatically (drawing may be scanned/raster). "
                "Add or verify measurements manually below."
            )
    else:
        with Image.open(stored_path) as img:
            img.verify()
        with Image.open(stored_path) as img:
            w_px, h_px = img.size
            rgb = img.convert("RGB")
            rgb.save(str(preview_path), format="PNG")
        extracted_text = f"Raster Image Drawing: {w_px} × {h_px} px"
        analysis_notes = (
            f"Raster image ({w_px}×{h_px} px) loaded for visual review. OCR is not enabled for raster images; "
            "add or mark building element dimensions manually and verify before importing."
        )

    drawing = DrawingUpload(
        project_id=project_id,
        original_filename=safe_name,
        stored_filename=stored_name,
        file_type=ext.lstrip("."),
        file_size_bytes=len(raw_bytes),
        page_count=page_count,
        preview_image_path=preview_name,
        extracted_text=extracted_text,
        analysis_notes=analysis_notes,
        status="pending_review",
    )
    db.add(drawing)
    db.flush()

    for c in candidates:
        db.add(DetectedDrawingElement(drawing_id=drawing.id, **c, is_verified=False))

    db.flush()
    db.refresh(drawing)
    return drawing


def import_verified_drawing_elements(db: Session, drawing_id: int) -> list[BuildingElement]:
    """Convert ONLY user-verified DetectedDrawingElements into BuildingElements and recalculate."""
    drawing = db.query(DrawingUpload).filter(DrawingUpload.id == drawing_id).first()
    if not drawing:
        raise ValueError(f"Drawing {drawing_id} not found.")

    verified_rows = (
        db.query(DetectedDrawingElement)
        .filter(
            DetectedDrawingElement.drawing_id == drawing_id,
            DetectedDrawingElement.is_verified.is_(True),
            DetectedDrawingElement.imported_element_id.is_(None),
        )
        .all()
    )
    if not verified_rows:
        raise ValueError("No unimported verified drawing elements found. Please verify at least one row first.")

    created_elements: list[BuildingElement] = []
    for row in verified_rows:
        cat = ELEMENT_CATEGORY_MAP.get(row.element_type, "concrete")
        el = BuildingElement(
            project_id=drawing.project_id,
            name=f"{row.label} (from {drawing.original_filename})",
            element_type=row.element_type,
            category=cat,
            floor_level=row.floor_level,
            count=max(1, int(row.count)),
            length_m=float(row.length_m or 0.0),
            width_m=float(row.width_m or 0.0),
            height_or_depth_m=float(row.height_or_depth_m or 0.0),
            thickness_m=float(row.thickness_m or 0.0),
            concrete_grade="M20",
            mortar_ratio="1:6",
            include_formwork=cat == "concrete",
            notes=f"Verified from Drawing #{drawing.id}: {row.detected_text}",
            source_drawing_element_id=row.id,
        )
        db.add(el)
        db.flush()
        recalculate_element_quantities(db, el)
        row.imported_element_id = el.id
        created_elements.append(el)

    drawing.status = "imported"
    db.flush()
    return created_elements
