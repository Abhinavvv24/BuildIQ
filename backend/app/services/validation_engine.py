"""Audit and Validation Engine for Civil Engineering Estimation Quality.

Detects geometry issues, duplicates, missing rates, unusual material consumption,
wastage anomalies, and BOQ inconsistencies without modifying user calculations automatically.
"""

from __future__ import annotations

from collections import Counter
from typing import Any
from sqlalchemy.orm import Session

from app.models import (
    BOQItem,
    BuildingElement,
    MaterialCalculation,
    Project,
    QuantityCalculation,
    ValidationIssue,
    WastageAssumption,
)
from app.services.material_engine import get_effective_assumptions, get_effective_wastage


def run_project_validation(db: Session, project_id: int) -> dict[str, Any]:
    """Run all engineering and data-quality validation rules on a project and persist issues."""
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ValueError(f"Project {project_id} not found.")

    # Clear previous unresolved auto-audit issues
    db.query(ValidationIssue).filter(ValidationIssue.project_id == project_id).delete()
    db.flush()

    issues: list[ValidationIssue] = []

    def add_issue(
        severity: str,
        code: str,
        title: str,
        explanation: str,
        suggested_action: str,
        entity_type: str = "project",
        entity_id: int | None = None,
        affected_label: str = "",
    ):
        issue = ValidationIssue(
            project_id=project_id,
            severity=severity,
            code=code,
            title=title,
            explanation=explanation,
            suggested_action=suggested_action,
            affected_entity_type=entity_type,
            affected_entity_id=entity_id,
            affected_label=affected_label or project.name,
        )
        db.add(issue)
        issues.append(issue)

    # 1. Project metadata checks
    if (project.built_up_area_sqm or 0.0) <= 0:
        add_issue(
            "warning",
            "MISSING_BUILT_UP_AREA",
            "Built-up area is zero or missing",
            "Built-up area is required to compute reliable cost per m² benchmarks.",
            "Edit project details and enter the verified built-up area in m².",
            "project",
            project.id,
            project.name,
        )

    elements = db.query(BuildingElement).filter(BuildingElement.project_id == project_id).all()
    if not elements:
        add_issue(
            "error",
            "NO_BUILDING_ELEMENTS",
            "No building elements defined",
            "Project has no structural, masonry, or finishing elements to calculate quantities from.",
            "Add building elements manually or import verified elements from Drawing Intelligence.",
            "project",
            project.id,
            project.name,
        )

    # 2. Duplicate element detection
    seen_elements: dict[tuple[str, str, str], int] = {}
    for el in elements:
        sig = (el.name.strip().lower(), el.element_type, (el.floor_level or "").strip().lower())
        if sig in seen_elements:
            add_issue(
                "warning",
                "DUPLICATE_ELEMENT",
                f"Potential duplicate element: {el.name}",
                f"Another '{el.element_type}' element named '{el.name}' already exists on '{el.floor_level}'.",
                "Verify whether this is an intentional separate element or remove the duplicate.",
                "building_element",
                el.id,
                el.name,
            )
        else:
            seen_elements[sig] = el.id

        # Dimension sanity checks
        if el.count <= 0:
            add_issue(
                "error", "INVALID_COUNT", f"Invalid count on {el.name}",
                f"Element count is {el.count}; must be >= 1.",
                "Set a positive integer count.", "building_element", el.id, el.name,
            )
        if any((getattr(el, f) or 0.0) < 0 for f in ("length_m", "width_m", "height_or_depth_m", "thickness_m", "openings_area_sqm")):
            add_issue(
                "error", "NEGATIVE_DIMENSION", f"Negative dimension on {el.name}",
                "One or more geometric dimensions are negative.",
                "Correct the dimension to a non-negative value.", "building_element", el.id, el.name,
            )
        if el.element_type == "slab" and el.thickness_m > 0:
            if el.thickness_m < 0.075 or el.thickness_m > 0.50:
                add_issue(
                    "warning", "UNUSUAL_SLAB_THICKNESS", f"Unusual slab thickness on {el.name}",
                    f"Slab thickness is {el.thickness_m*1000:.0f} mm (typical building slabs are 100–250 mm).",
                    "Verify slab thickness against structural drawings.", "building_element", el.id, el.name,
                )
        if el.element_type in ("brick_masonry", "block_masonry", "internal_wall", "external_wall"):
            wall_area = (el.length_m or 0.0) * (el.height_or_depth_m or 0.0)
            if (el.openings_area_sqm or 0.0) > wall_area and wall_area > 0:
                add_issue(
                    "error", "OPENINGS_EXCEED_WALL", f"Openings exceed gross wall area on {el.name}",
                    f"Openings ({el.openings_area_sqm:.2f} m²) exceed gross elevation area ({wall_area:.2f} m²).",
                    "Reduce opening deductions or verify wall length and height.", "building_element", el.id, el.name,
                )

    # 3. Quantity calculations vs Elements & Material consistency
    qcalcs = db.query(QuantityCalculation).filter(QuantityCalculation.project_id == project_id).all()
    mcalcs = db.query(MaterialCalculation).filter(MaterialCalculation.project_id == project_id).all()

    if elements and not qcalcs:
        add_issue(
            "error", "MISSING_QUANTITY_CALCS", "Quantity calculations have not been run",
            "Building elements exist, but no quantity calculations are stored.",
            "Trigger Recalculate Project Quantities.", "project", project.id, project.name,
        )

    for qc in qcalcs:
        if qc.net_quantity <= 0:
            add_issue(
                "warning", "ZERO_NET_QUANTITY", f"Zero or negative net quantity: {qc.description}",
                f"Computed net quantity is {qc.net_quantity} {qc.unit}.",
                "Inspect element dimensions and opening deductions.", "quantity_calculation", qc.id, qc.description,
            )

    # Check if concrete exists without reinforcement entry (reminder, never auto-generates steel!)
    has_rcc = any(q.activity_type == "rcc" and q.net_quantity > 0 for q in qcalcs)
    has_rebar = any(q.activity_type == "reinforcement" and q.net_quantity > 0 for q in qcalcs)
    if has_rcc and not has_rebar:
        add_issue(
            "info", "NO_EXPLICIT_REINFORCEMENT", "RCC elements present without explicit reinforcement BBS",
            "RCC concrete volumes are quantified, but no Bar Bending Schedule (reinforcement) elements have been supplied. BuildIQ never invents steel weight from concrete volume.",
            "Add explicit reinforcement elements using Bar Bending Schedule weights or bar lengths.", "project", project.id, project.name,
        )

    # Unusual cement consumption vs total concrete volume
    total_conc_vol = sum(q.net_quantity for q in qcalcs if q.activity_type in ("rcc", "pcc"))
    concrete_cement_bags = sum(
        m.base_quantity for m in mcalcs if m.material_code == "cement" and ("RCC" in m.source_activity or "PCC" in m.source_activity or "Slab" in m.source_activity or "Column" in m.source_activity or "Beam" in m.source_activity or "Footing" in m.source_activity or "Foundation" in m.source_activity or "Staircase" in m.source_activity)
    )
    if total_conc_vol > 0 and concrete_cement_bags > 0:
        bags_per_m3 = concrete_cement_bags / total_conc_vol
        if bags_per_m3 < 3.5 or bags_per_m3 > 14.0:
            add_issue(
                "warning", "UNUSUAL_CEMENT_RATIO", "Unusual cement consumption per m³ of concrete",
                f"Average concrete cement intensity is {bags_per_m3:.2f} bags/m³ (typical range ~4.0–12.0 bags/m³).",
                "Review concrete mix ratios and dry volume assumptions.", "project", project.id, project.name,
            )

    # 4. Wastage & Assumptions checks
    wastage_map = get_effective_wastage(db, project_id)
    for w in wastage_map.values():
        if w.wastage_pct < 0 or w.wastage_pct > 20.0:
            add_issue(
                "warning", "ANOMALOUS_WASTAGE", f"Wastage outside typical bounds for {w.material_name}",
                f"Configured wastage is {w.wastage_pct}% (typical site allowances are 2%–10%).",
                "Verify wastage assumption in Material Calculator / Settings.", "wastage", w.id, w.material_name,
            )

    assump_map = get_effective_assumptions(db, project_id)
    if not assump_map:
        add_issue(
            "error", "MISSING_ASSUMPTIONS", "Material assumptions missing",
            "No conversion assumptions were found for material estimation.",
            "Restore default engineering assumptions.", "project", project.id, project.name,
        )

    # 5. BOQ & Rate Checks
    boq_items = db.query(BOQItem).filter(BOQItem.project_id == project_id).all()
    if qcalcs and not boq_items:
        add_issue(
            "warning", "BOQ_NOT_GENERATED", "BOQ has not been generated",
            "Quantity calculations exist, but the Bill of Quantities is empty.",
            "Open BOQ Generator and click Generate BOQ.", "project", project.id, project.name,
        )

    desc_counts = Counter(b.description.strip().lower() for b in boq_items)
    for b in boq_items:
        if desc_counts[b.description.strip().lower()] > 1:
            add_issue(
                "warning", "DUPLICATE_BOQ_ITEM", f"Duplicate BOQ description: {b.item_no}",
                f"Multiple BOQ rows share description '{b.description}'.",
                "Merge or delete duplicate BOQ items.", "boq_item", b.id, b.item_no,
            )
        if (b.rate or 0.0) <= 0:
            add_issue(
                "error", "MISSING_RATE", f"Missing unit rate on {b.item_no}",
                f"BOQ item '{b.description}' has a unit rate of {b.rate}; its cost contribution is zero.",
                "Assign or update the item rate in Rate Analysis.", "boq_item", b.id, b.item_no,
            )
        if b.quantity < 0:
            add_issue(
                "error", "NEGATIVE_BOQ_QTY", f"Negative BOQ quantity on {b.item_no}",
                f"BOQ item '{b.item_no}' has negative quantity {b.quantity}.",
                "Correct the source element dimensions or BOQ quantity.", "boq_item", b.id, b.item_no,
            )

    # Check missing material calculations when quantities exist
    if qcalcs and not mcalcs:
        add_issue(
            "warning", "MISSING_MATERIAL_CALCS", "Material calculation not run",
            "Quantities exist, but material requirements have not been computed.",
            "Run Recalculate Materials in Material Calculator.", "project", project.id, project.name,
        )

    db.flush()

    errors = sum(1 for i in issues if i.severity == "error")
    warnings = sum(1 for i in issues if i.severity == "warning")
    infos = sum(1 for i in issues if i.severity == "info")
    score = max(0, min(100, 100 - (errors * 18) - (warnings * 6) - (infos * 1)))

    return {
        "project_id": project_id,
        "data_quality_score": score,
        "summary": {"errors": errors, "warnings": warnings, "info": infos, "total": len(issues)},
        "issues": issues,
    }
