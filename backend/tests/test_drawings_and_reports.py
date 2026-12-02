"""Tests for Drawing Intelligence upload/verification and PDF + Excel Report generation."""

from __future__ import annotations

import io
import pymupdf
from openpyxl import load_workbook
from PIL import Image
import pytest

from app.config import settings
from app.services.drawing_engine import import_verified_drawing_elements, process_drawing_upload
from app.services.report_service import (
    EXCEL_WORKBOOK_TITLES,
    PDF_REPORT_TITLES,
    generate_excel_workbook,
    generate_pdf_report,
)
from app.services.seed_service import ensure_demo_project


def _make_sample_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "STRUCTURAL SLAB PLAN\nS1 Slab: 6.0m x 4.5m x 0.15m\nC1 Column: 0.30m x 0.45m x 3.1m")
    raw = doc.tobytes()
    doc.close()
    return raw


def _make_sample_png_bytes() -> bytes:
    img = Image.new("RGB", (200, 120), color=(240, 244, 248))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_drawing_upload_validation_and_human_verification(db_session):
    demo = ensure_demo_project(db_session, force=True)

    with pytest.raises(ValueError):
        process_drawing_upload(db_session, demo.id, "malware.exe", b"1234")

    pdf_drawing = process_drawing_upload(db_session, demo.id, "plan.pdf", _make_sample_pdf_bytes())
    assert pdf_drawing.page_count == 1
    assert len(pdf_drawing.detected_elements) >= 1
    # Never auto-verified!
    assert all(not d.is_verified for d in pdf_drawing.detected_elements)

    # Attempting import before verification fails
    with pytest.raises(ValueError):
        import_verified_drawing_elements(db_session, pdf_drawing.id)

    # Verify first detected element and import
    pdf_drawing.detected_elements[0].is_verified = True
    db_session.flush()
    imported = import_verified_drawing_elements(db_session, pdf_drawing.id)
    assert len(imported) == 1

    # PNG upload also succeeds
    png_drawing = process_drawing_upload(db_session, demo.id, "sketch.png", _make_sample_png_bytes())
    assert png_drawing.file_type == "png"


def test_all_pdf_and_excel_reports_generate_valid_files(db_session):
    demo = ensure_demo_project(db_session, force=True)

    for pdf_type in PDF_REPORT_TITLES:
        rec = generate_pdf_report(db_session, demo.id, report_type=pdf_type)
        fpath = settings.report_dir / rec.filename
        assert fpath.exists()
        raw = fpath.read_bytes()
        assert raw.startswith(b"%PDF-")
        assert len(raw) > 1000

    for xl_type in EXCEL_WORKBOOK_TITLES:
        rec = generate_excel_workbook(db_session, demo.id, workbook_type=xl_type)
        fpath = settings.report_dir / rec.filename
        assert fpath.exists()
        wb = load_workbook(str(fpath), data_only=False)
        assert len(wb.sheetnames) >= 1
        ws = wb.active
        assert ws.max_row >= 2
        if xl_type == "boq_workbook":
            assert str(ws["G2"].value).startswith("=D2*F2")
            assert str(ws[f"G{ws.max_row}"].value).startswith("=SUM(")
        elif xl_type == "procurement_plan":
            assert str(ws["E2"].value).startswith("=MAX(0")
