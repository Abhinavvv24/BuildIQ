"""Application-wide Professional PDF (ReportLab) and Excel (openpyxl) Reporting System."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    BOQItem,
    BuildingElement,
    CalculationTrace,
    MaterialAssumption,
    MaterialCalculation,
    OptimizationResult,
    ProcurementRecord,
    Project,
    QuantityCalculation,
    RateRecord,
    ReportRecord,
    Scenario,
    WastageAssumption,
)
from app.services.boq_engine import summarize_boq
from app.services.carbon_engine import calculate_project_carbon
from app.services.cost_engine import calculate_project_cost_summary
from app.services.material_engine import get_effective_assumptions, get_effective_wastage, summarize_project_materials
from app.services.procurement_engine import sync_project_procurement
from app.services.rate_engine import get_effective_rates
from app.services.validation_engine import run_project_validation


PDF_REPORT_TITLES: dict[str, str] = {
    "project_estimate": "Project Estimate Report",
    "detailed_boq": "Detailed Bill of Quantities (BOQ)",
    "rate_analysis": "Rate Database & Rate Analysis Report",
    "material_requirement": "Material Requirement & Wastage Report",
    "calculation_audit": "Calculation Audit & WHY? Trace Report",
    "validation_report": "Engineering Audit & Validation Report",
    "scenario_comparison": "Scenario Analysis & Comparison Report",
    "optimization_report": "Material Optimization Report",
    "procurement_report": "Procurement & Stock Planning Report",
    "carbon_summary": "Preliminary Embodied Carbon Summary",
    "complete_project_report": "Complete Project Estimation Dossier",
}

EXCEL_WORKBOOK_TITLES: dict[str, str] = {
    "boq_workbook": "BOQ Workbook",
    "material_summary": "Material Summary Workbook",
    "detailed_calculations": "Detailed Calculations Workbook",
    "rate_analysis": "Rate Analysis Workbook",
    "cost_estimation": "Cost Estimation Workbook",
    "procurement_plan": "Procurement Plan Workbook",
    "scenario_comparison": "Scenario Comparison Workbook",
}

ALL_SECTIONS = [
    "estimate_summary",
    "boq",
    "rate_analysis",
    "materials",
    "calculation_audit",
    "validation",
    "scenarios",
    "optimization",
    "procurement",
    "carbon",
]


def _fmt_num(val: float, decimals: int = 2) -> str:
    return f"{val:,.{decimals}f}"


def _build_pdf_table(data: list[list[Any]], col_widths: list[float] | None = None) -> Table:
    styles = getSampleStyleSheet()
    cell_style = ParagraphStyle("Cell", parent=styles["Normal"], fontSize=8, leading=10)
    head_style = ParagraphStyle("Head", parent=styles["Normal"], fontSize=8, leading=10, textColor=colors.white, fontName="Helvetica-Bold")

    formatted = []
    for r_idx, row in enumerate(data):
        st = head_style if r_idx == 0 else cell_style
        formatted.append([Paragraph(str(c).replace("\n", "<br/>"), st) for c in row])

    tbl = Table(formatted, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    return tbl


def generate_pdf_report(
    db: Session,
    project_id: int,
    report_type: str = "complete_project_report",
    sections: list[str] | None = None,
) -> ReportRecord:
    """Generate a multi-section branded PDF report with ReportLab and save metadata."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found.")
    if report_type not in PDF_REPORT_TITLES:
        raise ValueError(f"Unsupported PDF report_type '{report_type}'.")

    # Map single-purpose report types to section(s)
    type_to_sections = {
        "project_estimate": ["estimate_summary", "boq"],
        "detailed_boq": ["boq"],
        "rate_analysis": ["rate_analysis"],
        "material_requirement": ["materials"],
        "calculation_audit": ["calculation_audit"],
        "validation_report": ["validation"],
        "scenario_comparison": ["scenarios"],
        "optimization_report": ["optimization"],
        "procurement_report": ["procurement"],
        "carbon_summary": ["carbon"],
        "complete_project_report": sections if sections else ALL_SECTIONS,
    }
    active_sections = type_to_sections[report_type]

    filename = f"BuildIQ_{project.code}_{report_type}_{uuid.uuid4().hex[:8]}.pdf"
    out_path = (settings.report_dir / filename).resolve()
    title = PDF_REPORT_TITLES[report_type]
    gen_ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("H1", parent=styles["Heading1"], fontSize=16, textColor=colors.HexColor("#0F172A"), spaceAfter=4)
    h2 = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#1E3A8A"), spaceBefore=10, spaceAfter=4)
    sub = ParagraphStyle("Sub", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#475569"), spaceAfter=8)
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9, leading=12, spaceAfter=6)
    note = ParagraphStyle("Note", parent=styles["Normal"], fontSize=8, textColor=colors.HexColor("#64748B"), spaceAfter=6)

    story: list[Any] = [
        Paragraph("BuildIQ — Intelligent Construction Estimation & Decision Platform", ParagraphStyle("Brand", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#2563EB"), fontName="Helvetica-Bold")),
        Paragraph(title, h1),
        Paragraph(f"Project: <b>{project.name}</b> ({project.code}) | Location: {project.location or 'N/A'} | Type: {project.building_type} ({project.num_floors} Floors, {project.built_up_area_sqm:.1f} m²) | Generated: {gen_ts}", sub),
    ]

    cost_data = calculate_project_cost_summary(db, project_id)

    if "estimate_summary" in active_sections:
        story.append(Paragraph("1. Project Cost Estimation Summary", h2))
        curr = cost_data["currency_code"]
        summary_rows = [
            ["Cost Component", f"Amount ({curr})", "Notes / Basis"],
            ["Direct BOQ Subtotal", _fmt_num(cost_data["direct_subtotal"]), "Sum of BOQ quantity × effective composite rate"],
            [f"Overheads ({cost_data['config']['overhead_pct']}%)", _fmt_num(cost_data["overhead_amount"]), "Configurable project overhead"],
            [f"Contingency ({cost_data['config']['contingency_pct']}%)", _fmt_num(cost_data["contingency_amount"]), "Risk & variation reserve"],
            [f"Contractor Margin ({cost_data['config']['profit_margin_pct']}%)", _fmt_num(cost_data["profit_amount"]), "Configured margin"],
            [cost_data["config"]["other_charges_label"], _fmt_num(cost_data["other_charges_flat"]), "Flat charges"],
            ["Pre-Tax Project Total", _fmt_num(cost_data["pre_tax_total"]), "Subtotal before tax"],
            [f"Taxes / GST ({cost_data['config']['tax_pct']}%)", _fmt_num(cost_data["tax_amount"]), "Configurable tax rate"],
            ["FINAL ESTIMATED COST", _fmt_num(cost_data["grand_total"]), f"Cost per m²: {_fmt_num(cost_data['cost_per_sqm'])} {curr}/m²"],
        ]
        story.append(_build_pdf_table(summary_rows, [65 * mm, 40 * mm, 75 * mm]))
        story.append(Spacer(1, 4 * mm))

    if "boq" in active_sections:
        story.append(Paragraph("Bill of Quantities (BOQ)", h2))
        boq_sum = summarize_boq(db, project_id)
        rows = [["Item No", "Category", "Description", "Qty", "Unit", "Rate", "Amount", "Calc Ref"]]
        for b in boq_sum["items"]:
            rows.append([b.item_no, b.category, b.description, _fmt_num(b.quantity, 3), b.unit, _fmt_num(b.rate), _fmt_num(b.amount), b.calculation_reference or "-"])
        rows.append(["", "", "BOQ DIRECT GRAND TOTAL", "", "", "", _fmt_num(boq_sum["grand_total"]), ""])
        story.append(_build_pdf_table(rows, [16 * mm, 22 * mm, 52 * mm, 16 * mm, 12 * mm, 18 * mm, 22 * mm, 22 * mm]))
        story.append(Paragraph("Note: Composite BOQ rates include material, labour, and equipment per Rate Analysis; do not double-count materials.", note))

    if "rate_analysis" in active_sections:
        story.append(Paragraph("Rate Database & Composite Rate Analysis", h2))
        rates = get_effective_rates(db, project_id)
        r_rows = [["Code", "Item Name", "Unit", "Material", "Labour", "Equip.", "Other", "Total Rate", "Source"]]
        for r in sorted(rates.values(), key=lambda x: x.item_code):
            r_rows.append([
                r.item_code, r.item_name, r.unit,
                _fmt_num(r.material_cost), _fmt_num(r.labour_cost), _fmt_num(r.equipment_cost), _fmt_num(r.other_cost),
                _fmt_num(r.total_rate), r.rate_source,
            ])
        story.append(_build_pdf_table(r_rows, [17 * mm, 45 * mm, 12 * mm, 18 * mm, 18 * mm, 16 * mm, 15 * mm, 19 * mm, 20 * mm]))
        story.append(Paragraph("Disclaimer: Indicative sample rates are provided for demonstration and must be verified with current local market/DSR rates.", note))

    if "materials" in active_sections:
        story.append(Paragraph("Material Requirements & Wastage Assumptions", h2))
        mats = summarize_project_materials(db, project_id)
        m_rows = [["Code", "Material", "Base Qty", "Wastage %", "Wastage Qty", "Final Qty", "Unit"]]
        for m in mats:
            m_rows.append([
                m["material_code"], m["material_name"],
                _fmt_num(m["base_quantity"], 2), f"{m['effective_wastage_pct']}%",
                _fmt_num(m["wastage_quantity"], 2), _fmt_num(m["final_quantity"], 2), m["unit"],
            ])
        story.append(_build_pdf_table(m_rows, [26 * mm, 50 * mm, 24 * mm, 20 * mm, 24 * mm, 24 * mm, 12 * mm]))
        assumps = get_effective_assumptions(db, project_id)
        a_summary = "; ".join(f"{a.label}: {a.value} {a.unit}" for a in list(assumps.values())[:10])
        story.append(Paragraph(f"Key Indicative Assumptions: {a_summary}", note))

    if "calculation_audit" in active_sections:
        story.append(Paragraph("Calculation Audit & WHY? Traceability Ledger", h2))
        traces = (
            db.query(CalculationTrace)
            .filter(CalculationTrace.project_id == project_id)
            .order_by(CalculationTrace.id)
            .limit(45)
            .all()
        )
        t_rows = [["Type", "Calculation Title", "Method", "Formula", "Result", "Unit"]]
        for tr in traces:
            t_rows.append([tr.entity_type.upper(), tr.title, tr.calculation_method, tr.formula, _fmt_num(tr.final_result, 3), tr.unit])
        story.append(_build_pdf_table(t_rows, [18 * mm, 44 * mm, 40 * mm, 44 * mm, 20 * mm, 14 * mm]))

    if "validation" in active_sections:
        story.append(Paragraph("Audit & Engineering Validation Report", h2))
        val = run_project_validation(db, project_id)
        story.append(Paragraph(f"Data Quality Score: <b>{val['data_quality_score']}/100</b> (Errors: {val['summary']['errors']}, Warnings: {val['summary']['warnings']}, Info: {val['summary']['info']})", body))
        v_rows = [["Severity", "Issue", "Affected", "Explanation", "Suggested Action"]]
        for iss in val["issues"]:
            v_rows.append([iss.severity.upper(), iss.title, iss.affected_label, iss.explanation, iss.suggested_action])
        if len(v_rows) == 1:
            v_rows.append(["PASS", "No issues detected", project.name, "All checks passed.", "Proceed to review."])
        story.append(_build_pdf_table(v_rows, [18 * mm, 34 * mm, 28 * mm, 52 * mm, 48 * mm]))

    if "scenarios" in active_sections:
        story.append(Paragraph("Scenario Analysis & Comparison", h2))
        scens = db.query(Scenario).filter(Scenario.project_id == project_id).all()
        s_rows = [["Scenario Name", "Description", "Baseline Cost", "Scenario Cost", "Delta", "Delta %"]]
        for sc in scens:
            s_rows.append([sc.name, sc.description, _fmt_num(sc.baseline_cost), _fmt_num(sc.scenario_cost), _fmt_num(sc.cost_delta), f"{sc.cost_delta_pct:+.2f}%"])
        if len(s_rows) == 1:
            s_rows.append(["-", "No saved scenarios yet", "-", "-", "-", "-"])
        story.append(_build_pdf_table(s_rows, [36 * mm, 56 * mm, 24 * mm, 24 * mm, 22 * mm, 18 * mm]))

    if "optimization" in active_sections:
        story.append(Paragraph("Material Optimization Recommendations", h2))
        opts = db.query(OptimizationResult).filter(OptimizationResult.project_id == project_id).all()
        o_rows = [["Strategy", "Current", "Optimized", "Unit", "Est. Savings", "Improvement", "Trade-offs"]]
        for o in opts:
            o_rows.append([o.title, _fmt_num(o.current_requirement, 2), _fmt_num(o.optimized_requirement, 2), o.unit, _fmt_num(o.estimated_cost_savings), f"{o.improvement_pct:.1f}%", o.trade_offs])
        if len(o_rows) == 1:
            o_rows.append(["-", "Run optimization module to populate", "-", "-", "-", "-", "-"])
        story.append(_build_pdf_table(o_rows, [38 * mm, 18 * mm, 18 * mm, 12 * mm, 22 * mm, 18 * mm, 54 * mm]))
        story.append(Paragraph("Safety Notice: Optimizations are preliminary cost/waste suggestions and do not certify structural safety.", note))

    if "procurement" in active_sections:
        story.append(Paragraph("Procurement & Site Stock Plan", h2))
        procs = sync_project_procurement(db, project_id)
        p_rows = [["Material", "Required (incl. Wastage)", "Site Stock", "Net to Purchase", "Unit", "Unit Price", "Est. Cost", "Status"]]
        for p in procs:
            p_rows.append([p.material_name, _fmt_num(p.wastage_adjusted_qty, 2), _fmt_num(p.available_stock, 2), _fmt_num(p.net_to_purchase, 2), p.unit, _fmt_num(p.unit_price), _fmt_num(p.estimated_cost), p.status.upper()])
        story.append(_build_pdf_table(p_rows, [40 * mm, 24 * mm, 20 * mm, 24 * mm, 12 * mm, 20 * mm, 22 * mm, 18 * mm]))

    if "carbon" in active_sections:
        story.append(Paragraph("Preliminary Embodied Carbon Summary", h2))
        carb = calculate_project_carbon(db, project_id)
        story.append(Paragraph(f"<b>{carb['disclaimer']}</b> | Total Estimated Embodied Carbon: <b>{_fmt_num(carb['total_kgco2e'], 1)} kgCO2e ({carb['total_tonnes_co2e']:.2f} tCO2e)</b>", body))
        c_rows = [["Material", "Quantity", "Unit", "Factor (kgCO2e/unit)", "Emissions (kgCO2e)", "Share %", "Basis"]]
        for row in carb["breakdown"]:
            c_rows.append([row["material_name"], _fmt_num(row["quantity"], 2), row["unit"], str(row["emission_factor"]), _fmt_num(row["emissions_kgco2e"], 1), f"{row['share_pct']}%", row["source"]])
        story.append(_build_pdf_table(c_rows, [36 * mm, 20 * mm, 12 * mm, 22 * mm, 24 * mm, 16 * mm, 50 * mm]))

    def _draw_page_num(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawString(15 * mm, 10 * mm, f"BuildIQ | {project.name} ({project.code}) | Calculate. Verify. Optimize. Build.")
        canvas.drawRightString(A4[0] - 15 * mm, 10 * mm, f"Page {doc_obj.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=18 * mm,
        title=f"BuildIQ - {title}",
    )
    doc.build(story, onFirstPage=_draw_page_num, onLaterPages=_draw_page_num)

    rec = ReportRecord(
        project_id=project_id,
        report_type=report_type,
        format="pdf",
        filename=filename,
        sections_json=active_sections,
    )
    db.add(rec)
    db.flush()
    return rec


def _style_ws(ws, header_row: int = 1):
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=10)
    thin = Side(border_style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for cell in ws[header_row]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

    for row in ws.iter_rows(min_row=header_row + 1, max_row=ws.max_row):
        for cell in row:
            cell.border = border
            cell.alignment = Alignment(vertical="center", wrap_text=True)

    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = max((len(str(c.value or "")) for c in col), default=10)
        ws.column_dimensions[col_letter].width = min(max(max_len + 4, 12), 45)


def generate_excel_workbook(
    db: Session,
    project_id: int,
    workbook_type: str = "boq_workbook",
) -> ReportRecord:
    """Generate formatted openpyxl Excel workbooks with live Excel formulas, subtotals, and totals."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found.")
    if workbook_type not in EXCEL_WORKBOOK_TITLES:
        raise ValueError(f"Unsupported Excel workbook_type '{workbook_type}'.")

    filename = f"BuildIQ_{project.code}_{workbook_type}_{uuid.uuid4().hex[:8]}.xlsx"
    out_path = (settings.report_dir / filename).resolve()

    wb = Workbook()
    ws = wb.active
    bold = Font(bold=True)
    money_fmt = "#,##0.00"
    qty_fmt = "#,##0.000"

    if workbook_type == "boq_workbook":
        ws.title = "BOQ"
        ws.append(["Item No", "Category", "Description", "Quantity", "Unit", "Unit Rate", "Amount", "Material Details", "Calculation Reference"])
        items = db.query(BOQItem).filter(BOQItem.project_id == project_id).order_by(BOQItem.item_no).all()
        for idx, b in enumerate(items, start=2):
            ws.append([b.item_no, b.category, b.description, b.quantity, b.unit, b.rate, f"=D{idx}*F{idx}", b.material_details, b.calculation_reference])
            ws[f"D{idx}"].number_format = qty_fmt
            ws[f"F{idx}"].number_format = money_fmt
            ws[f"G{idx}"].number_format = money_fmt
        last_data = max(2, ws.max_row)
        total_row = last_data + 1
        ws.append(["", "", "GRAND TOTAL (DIRECT BOQ)", "", "", "", f"=SUM(G2:G{last_data})" if items else 0, "", ""])
        ws[f"C{total_row}"].font = bold
        ws[f"G{total_row}"].font = bold
        ws[f"G{total_row}"].number_format = money_fmt
        _style_ws(ws)

    elif workbook_type == "material_summary":
        ws.title = "Material Summary"
        ws.append(["Material Code", "Material Name", "Base Quantity", "Wastage %", "Wastage Quantity", "Final Requirement", "Unit"])
        mats = summarize_project_materials(db, project_id)
        for idx, m in enumerate(mats, start=2):
            ws.append([
                m["material_code"], m["material_name"], m["base_quantity"], m["effective_wastage_pct"] / 100.0,
                f"=C{idx}*D{idx}", f"=C{idx}+E{idx}", m["unit"],
            ])
            ws[f"C{idx}"].number_format = qty_fmt
            ws[f"D{idx}"].number_format = "0.00%"
            ws[f"E{idx}"].number_format = qty_fmt
            ws[f"F{idx}"].number_format = qty_fmt
        _style_ws(ws)

    elif workbook_type == "detailed_calculations":
        ws.title = "Quantity Calculations"
        ws.append(["Calc ID", "Element ID", "Activity", "Description", "Gross Qty", "Deductions", "Net Qty", "Unit", "Formula Used"])
        qcalcs = db.query(QuantityCalculation).filter(QuantityCalculation.project_id == project_id).order_by(QuantityCalculation.id).all()
        for idx, q in enumerate(qcalcs, start=2):
            ws.append([q.id, q.element_id, q.activity_type, q.description, q.gross_quantity, q.deduction_quantity, f"=E{idx}-F{idx}", q.unit, q.formula_used])
            ws[f"E{idx}"].number_format = qty_fmt
            ws[f"F{idx}"].number_format = qty_fmt
            ws[f"G{idx}"].number_format = qty_fmt
        _style_ws(ws)

        ws2 = wb.create_sheet("Material Calculations")
        ws2.append(["Mat Calc ID", "Material", "Source Activity", "Base Qty", "Wastage %", "Wastage Qty", "Final Qty", "Unit"])
        mcalcs = db.query(MaterialCalculation).filter(MaterialCalculation.project_id == project_id).order_by(MaterialCalculation.id).all()
        for idx, m in enumerate(mcalcs, start=2):
            ws2.append([m.id, m.material_name, m.source_activity, m.base_quantity, m.wastage_pct / 100.0, f"=D{idx}*E{idx}", f"=D{idx}+F{idx}", m.unit])
            ws2[f"D{idx}"].number_format = qty_fmt
            ws2[f"E{idx}"].number_format = "0.00%"
            ws2[f"F{idx}"].number_format = qty_fmt
            ws2[f"G{idx}"].number_format = qty_fmt
        _style_ws(ws2)

    elif workbook_type == "rate_analysis":
        ws.title = "Rate Summary"
        ws.append(["Item Code", "Item Name", "Category", "Unit", "Material Cost", "Labour Cost", "Equipment Cost", "Other Cost", "Total Rate", "Rate Source"])
        rates = get_effective_rates(db, project_id)
        for idx, r in enumerate(sorted(rates.values(), key=lambda x: x.item_code), start=2):
            ws.append([r.item_code, r.item_name, r.category, r.unit, r.material_cost, r.labour_cost, r.equipment_cost, r.other_cost, f"=SUM(E{idx}:H{idx})", r.rate_source])
            for col in ("E", "F", "G", "H", "I"):
                ws[f"{col}{idx}"].number_format = money_fmt
        _style_ws(ws)

    elif workbook_type == "cost_estimation":
        ws.title = "Cost Estimation"
        cost_data = calculate_project_cost_summary(db, project_id)
        ws.append(["Item No", "Category", "Description", "Quantity", "Unit", "Rate", "Amount", "Material", "Labour", "Equipment", "Other"])
        for idx, item in enumerate(cost_data["items"], start=2):
            ws.append([
                item["item_no"], item["category"], item["description"], item["quantity"], item["unit"],
                item["rate"], f"=D{idx}*F{idx}", item["material_cost"], item["labour_cost"], item["equipment_cost"], item["other_cost"],
            ])
            ws[f"D{idx}"].number_format = qty_fmt
            for col in ("F", "G", "H", "I", "J", "K"):
                ws[f"{col}{idx}"].number_format = money_fmt

        last_item = max(2, ws.max_row)
        sub_row = last_item + 1
        cfg = cost_data["config"]
        ws.append(["", "", "Direct BOQ Subtotal", "", "", "", f"=SUM(G2:G{last_item})" if cost_data["items"] else 0, "", "", "", ""])
        ws.append(["", "", "Overheads", cfg["overhead_pct"] / 100.0, "%", "", f"=G{sub_row}*D{sub_row+1}", "", "", "", ""])
        ws.append(["", "", "Contingency", cfg["contingency_pct"] / 100.0, "%", "", f"=G{sub_row}*D{sub_row+2}", "", "", "", ""])
        ws.append(["", "", "Contractor Margin", cfg["profit_margin_pct"] / 100.0, "%", "", f"=G{sub_row}*D{sub_row+3}", "", "", "", ""])
        ws.append(["", "", cfg["other_charges_label"], "", "flat", "", cfg["other_charges_flat"], "", "", "", ""])
        pre_row = sub_row + 5
        ws.append(["", "", "Pre-Tax Project Total", "", "", "", f"=SUM(G{sub_row}:G{sub_row+4})", "", "", "", ""])
        ws.append(["", "", "Taxes / GST", cfg["tax_pct"] / 100.0, "%", "", f"=G{pre_row}*D{pre_row+1}", "", "", "", ""])
        grand_row = pre_row + 2
        ws.append(["", "", "FINAL ESTIMATED COST", "", "", "", f"=G{pre_row}+G{pre_row+1}", "", "", "", ""])
        for r_i in range(sub_row, grand_row + 1):
            ws[f"G{r_i}"].number_format = money_fmt
            if ws[f"E{r_i}"].value == "%":
                ws[f"D{r_i}"].number_format = "0.00%"
        ws[f"C{grand_row}"].font = bold
        ws[f"G{grand_row}"].font = bold
        _style_ws(ws)

    elif workbook_type == "procurement_plan":
        ws.title = "Procurement Plan"
        ws.append(["Material Code", "Material Name", "Wastage-Adjusted Qty", "Available Stock", "Net to Purchase", "Unit", "Unit Price", "Estimated Cost", "Status", "Supplier"])
        procs = sync_project_procurement(db, project_id)
        for idx, p in enumerate(procs, start=2):
            ws.append([
                p.material_code, p.material_name, p.wastage_adjusted_qty, p.available_stock,
                f"=MAX(0, C{idx}-D{idx})", p.unit, p.unit_price, f"=E{idx}*G{idx}", p.status, p.supplier_name,
            ])
            ws[f"C{idx}"].number_format = qty_fmt
            ws[f"D{idx}"].number_format = qty_fmt
            ws[f"E{idx}"].number_format = qty_fmt
            ws[f"G{idx}"].number_format = money_fmt
            ws[f"H{idx}"].number_format = money_fmt
        last = max(2, ws.max_row)
        t_row = last + 1
        ws.append(["", "TOTAL ESTIMATED PURCHASE COST", "", "", "", "", "", f"=SUM(H2:H{last})" if procs else 0, "", ""])
        ws[f"B{t_row}"].font = bold
        ws[f"H{t_row}"].font = bold
        ws[f"H{t_row}"].number_format = money_fmt
        _style_ws(ws)

    elif workbook_type == "scenario_comparison":
        ws.title = "Scenario Comparison"
        ws.append(["Scenario Name", "Description", "Baseline Cost", "Scenario Cost", "Cost Delta", "Variation %"])
        scens = db.query(Scenario).filter(Scenario.project_id == project_id).all()
        for idx, s in enumerate(scens, start=2):
            ws.append([s.name, s.description, s.baseline_cost, s.scenario_cost, f"=D{idx}-C{idx}", f"=IF(C{idx}>0, E{idx}/C{idx}, 0)"])
            ws[f"C{idx}"].number_format = money_fmt
            ws[f"D{idx}"].number_format = money_fmt
            ws[f"E{idx}"].number_format = money_fmt
            ws[f"F{idx}"].number_format = "0.00%"
        _style_ws(ws)

    wb.save(str(out_path))

    rec = ReportRecord(
        project_id=project_id,
        report_type=workbook_type,
        format="xlsx",
        filename=filename,
        sections_json=[workbook_type],
    )
    db.add(rec)
    db.flush()
    return rec
