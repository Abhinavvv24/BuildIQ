"""WHY? Calculation Trace service for transparent, auditable engineering computations."""

from __future__ import annotations

from typing import Any
from sqlalchemy.orm import Session

from app.models import CalculationStep, CalculationTrace


def create_trace(
    db: Session,
    *,
    project_id: int | None,
    entity_type: str,
    entity_id: int | None,
    title: str,
    inputs: dict[str, Any],
    formula: str,
    calculation_method: str,
    steps: list[dict[str, Any]],
    final_result: float,
    unit: str,
    assumptions: dict[str, Any] | None = None,
    reference_basis: str = "Indicative engineering calculation basis; verify per project specifications.",
    wastage_pct: float | None = None,
) -> CalculationTrace:
    """Persist a full WHY? calculation trace and its ordered intermediate steps."""
    trace = CalculationTrace(
        project_id=project_id,
        entity_type=entity_type,
        entity_id=entity_id,
        title=title,
        inputs_json=inputs,
        formula=formula,
        calculation_method=calculation_method,
        final_result=round(float(final_result), 4),
        unit=unit,
        assumptions_json=assumptions or {},
        reference_basis=reference_basis,
        wastage_pct=wastage_pct,
    )
    db.add(trace)
    db.flush()

    for idx, step in enumerate(steps, start=1):
        db.add(
            CalculationStep(
                trace_id=trace.id,
                step_order=idx,
                label=str(step.get("label", f"Step {idx}")),
                expression=str(step.get("expression", "")),
                value=round(float(step.get("value", 0.0)), 4),
                unit=str(step.get("unit", unit)),
            )
        )
    db.flush()
    return trace


def serialize_trace(trace: CalculationTrace) -> dict[str, Any]:
    """Return a clean JSON-ready representation of a CalculationTrace."""
    return {
        "id": trace.id,
        "project_id": trace.project_id,
        "entity_type": trace.entity_type,
        "entity_id": trace.entity_id,
        "title": trace.title,
        "inputs": trace.inputs_json,
        "formula": trace.formula,
        "calculation_method": trace.calculation_method,
        "steps": [
            {
                "order": s.step_order,
                "label": s.label,
                "expression": s.expression,
                "value": s.value,
                "unit": s.unit,
            }
            for s in trace.steps
        ],
        "final_result": trace.final_result,
        "unit": trace.unit,
        "assumptions": trace.assumptions_json,
        "reference_basis": trace.reference_basis,
        "wastage_pct": trace.wastage_pct,
        "calculated_at": trace.calculated_at.isoformat() if trace.calculated_at else None,
    }
