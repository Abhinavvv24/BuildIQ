"""Relational database models for BuildIQ."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    location: Mapped[str] = mapped_column(String(200), default="")
    building_type: Mapped[str] = mapped_column(String(100), default="Residential")
    construction_type: Mapped[str] = mapped_column(String(100), default="RCC Framed Structure")
    num_floors: Mapped[int] = mapped_column(Integer, default=1)
    built_up_area_sqm: Mapped[float] = mapped_column(Float, default=0.0)
    plot_length_m: Mapped[float] = mapped_column(Float, default=0.0)
    plot_width_m: Mapped[float] = mapped_column(Float, default=0.0)
    typical_floor_height_m: Mapped[float] = mapped_column(Float, default=3.0)
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), default="active", index=True)  # active, archived, draft
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    assumptions_notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    elements: Mapped[list["BuildingElement"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    boq_items: Mapped[list["BOQItem"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    cost_config: Mapped["CostConfig | None"] = relationship(back_populates="project", uselist=False, cascade="all, delete-orphan")


class BuildingElement(Base):
    __tablename__ = "building_elements"
    __table_args__ = (
        Index("ix_elements_project_cat", "project_id", "category"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    element_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)  # concrete, masonry, finishing, earthwork, formwork, reinforcement
    floor_level: Mapped[str] = mapped_column(String(64), default="Ground Floor")
    unit: Mapped[str] = mapped_column(String(32), default="m3")
    count: Mapped[int] = mapped_column(Integer, default=1)
    # Flexible engineering dimensions stored as validated floats + type-specific JSON parameters
    length_m: Mapped[float] = mapped_column(Float, default=0.0)
    width_m: Mapped[float] = mapped_column(Float, default=0.0)
    height_or_depth_m: Mapped[float] = mapped_column(Float, default=0.0)
    thickness_m: Mapped[float] = mapped_column(Float, default=0.0)
    openings_area_sqm: Mapped[float] = mapped_column(Float, default=0.0)
    extra_params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    concrete_grade: Mapped[str] = mapped_column(String(32), default="M20")
    mortar_ratio: Mapped[str] = mapped_column(String(32), default="1:6")
    include_formwork: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    source_drawing_element_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    project: Mapped["Project"] = relationship(back_populates="elements")
    quantity_calculations: Mapped[list["QuantityCalculation"]] = relationship(
        back_populates="element", cascade="all, delete-orphan"
    )


class CalculationTrace(Base):
    __tablename__ = "calculation_traces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # quantity, material, boq, cost, carbon, scenario
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    inputs_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    formula: Mapped[str] = mapped_column(Text, nullable=False)
    calculation_method: Mapped[str] = mapped_column(String(255), nullable=False)
    final_result: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    assumptions_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    reference_basis: Mapped[str] = mapped_column(Text, default="Indicative engineering calculation basis; verify per project specifications.")
    wastage_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    steps: Mapped[list["CalculationStep"]] = relationship(
        back_populates="trace", cascade="all, delete-orphan", order_by="CalculationStep.step_order"
    )


class CalculationStep(Base):
    __tablename__ = "calculation_steps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trace_id: Mapped[int] = mapped_column(ForeignKey("calculation_traces.id", ondelete="CASCADE"), nullable=False, index=True)
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    expression: Mapped[str] = mapped_column(Text, nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), default="")

    trace: Mapped["CalculationTrace"] = relationship(back_populates="steps")


class QuantityCalculation(Base):
    __tablename__ = "quantity_calculations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    element_id: Mapped[int] = mapped_column(ForeignKey("building_elements.id", ondelete="CASCADE"), nullable=False, index=True)
    activity_type: Mapped[str] = mapped_column(String(64), nullable=False)  # rcc, pcc, excavation, masonry, plaster, flooring, tiling, painting, waterproofing, formwork, reinforcement
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    gross_quantity: Mapped[float] = mapped_column(Float, nullable=False)
    deduction_quantity: Mapped[float] = mapped_column(Float, default=0.0)
    net_quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    formula_used: Mapped[str] = mapped_column(Text, nullable=False)
    trace_id: Mapped[int | None] = mapped_column(ForeignKey("calculation_traces.id", ondelete="SET NULL"), nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    element: Mapped["BuildingElement"] = relationship(back_populates="quantity_calculations")


class Material(Base):
    __tablename__ = "materials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)  # binder, aggregate, masonry_unit, finishing, reinforcement, chemical
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    default_wastage_pct: Mapped[float] = mapped_column(Float, default=0.0)
    density_kg_per_m3: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit_weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")


class MaterialAssumption(Base):
    __tablename__ = "material_assumptions"
    __table_args__ = (
        UniqueConstraint("project_id", "key", name="uq_assumption_project_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)  # NULL = global default
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    key: Mapped[str] = mapped_column(String(100), nullable=False)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    value: Mapped[str] = mapped_column(String(120), nullable=False)
    numeric_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str] = mapped_column(String(32), default="")
    is_indicative: Mapped[bool] = mapped_column(Boolean, default=True)
    description: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class WastageAssumption(Base):
    __tablename__ = "wastage_assumptions"
    __table_args__ = (
        UniqueConstraint("project_id", "material_code", name="uq_wastage_project_material"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)
    material_code: Mapped[str] = mapped_column(String(64), nullable=False)
    material_name: Mapped[str] = mapped_column(String(150), nullable=False)
    wastage_pct: Mapped[float] = mapped_column(Float, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, default="Indicative site wastage allowance")
    is_indicative: Mapped[bool] = mapped_column(Boolean, default=True)


class MaterialCalculation(Base):
    __tablename__ = "material_calculations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    quantity_calc_id: Mapped[int | None] = mapped_column(ForeignKey("quantity_calculations.id", ondelete="CASCADE"), nullable=True)
    element_id: Mapped[int | None] = mapped_column(ForeignKey("building_elements.id", ondelete="CASCADE"), nullable=True)
    material_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    material_name: Mapped[str] = mapped_column(String(150), nullable=False)
    source_activity: Mapped[str] = mapped_column(String(120), nullable=False)
    base_quantity: Mapped[float] = mapped_column(Float, nullable=False)
    base_unit: Mapped[str] = mapped_column(String(32), nullable=False)
    wastage_pct: Mapped[float] = mapped_column(Float, default=0.0)
    wastage_quantity: Mapped[float] = mapped_column(Float, default=0.0)
    final_quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    trace_id: Mapped[int | None] = mapped_column(ForeignKey("calculation_traces.id", ondelete="SET NULL"), nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RateRecord(Base):
    __tablename__ = "rate_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)  # NULL = global rate
    item_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    item_name: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    material_cost: Mapped[float] = mapped_column(Float, default=0.0)
    labour_cost: Mapped[float] = mapped_column(Float, default=0.0)
    equipment_cost: Mapped[float] = mapped_column(Float, default=0.0)
    other_cost: Mapped[float] = mapped_column(Float, default=0.0)
    total_rate: Mapped[float] = mapped_column(Float, default=0.0)
    rate_source: Mapped[str] = mapped_column(String(64), default="indicative_sample")  # indicative_sample, user_entered, verified_external
    location: Mapped[str] = mapped_column(String(150), default="Indicative Baseline")
    effective_date: Mapped[str] = mapped_column(String(32), default="2026-12-01")
    is_composite: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    parent_rate_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    analysis_lines: Mapped[list["RateAnalysisLine"]] = relationship(back_populates="rate_record", cascade="all, delete-orphan")


class RateAnalysisLine(Base):
    __tablename__ = "rate_analysis_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rate_record_id: Mapped[int] = mapped_column(ForeignKey("rate_records.id", ondelete="CASCADE"), nullable=False, index=True)
    component_type: Mapped[str] = mapped_column(String(32), nullable=False)  # material, labour, equipment, other
    component_name: Mapped[str] = mapped_column(String(200), nullable=False)
    coefficient: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    unit_rate: Mapped[float] = mapped_column(Float, nullable=False)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    notes: Mapped[str] = mapped_column(String(255), default="")

    rate_record: Mapped["RateRecord"] = relationship(back_populates="analysis_lines")


class RateHistory(Base):
    __tablename__ = "rate_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    rate_record_id: Mapped[int] = mapped_column(ForeignKey("rate_records.id", ondelete="CASCADE"), nullable=False, index=True)
    previous_total_rate: Mapped[float] = mapped_column(Float, nullable=False)
    new_total_rate: Mapped[float] = mapped_column(Float, nullable=False)
    changed_by: Mapped[str] = mapped_column(String(100), default="user")
    reason: Mapped[str] = mapped_column(Text, default="")
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class BOQItem(Base):
    __tablename__ = "boq_items"
    __table_args__ = (
        UniqueConstraint("project_id", "source_key", name="uq_boq_project_source_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    item_no: Mapped[str] = mapped_column(String(32), nullable=False)
    source_key: Mapped[str] = mapped_column(String(150), nullable=False)  # Prevents duplicate auto-generation
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    rate_record_id: Mapped[int | None] = mapped_column(ForeignKey("rate_records.id", ondelete="SET NULL"), nullable=True)
    rate: Mapped[float] = mapped_column(Float, default=0.0)
    amount: Mapped[float] = mapped_column(Float, default=0.0)
    material_details: Mapped[str] = mapped_column(Text, default="")
    calculation_reference: Mapped[str] = mapped_column(String(255), default="")
    source_calc_ids: Mapped[list[int]] = mapped_column(JSON, default=list)
    is_custom: Mapped[bool] = mapped_column(Boolean, default=False)
    is_quantity_overridden: Mapped[bool] = mapped_column(Boolean, default=False)
    trace_id: Mapped[int | None] = mapped_column(ForeignKey("calculation_traces.id", ondelete="SET NULL"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    project: Mapped["Project"] = relationship(back_populates="boq_items")


class CostConfig(Base):
    __tablename__ = "cost_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), unique=True, nullable=False)
    overhead_pct: Mapped[float] = mapped_column(Float, default=10.0)
    contingency_pct: Mapped[float] = mapped_column(Float, default=5.0)
    tax_pct: Mapped[float] = mapped_column(Float, default=18.0)
    profit_margin_pct: Mapped[float] = mapped_column(Float, default=0.0)
    other_charges_flat: Mapped[float] = mapped_column(Float, default=0.0)
    other_charges_label: Mapped[str] = mapped_column(String(120), default="Site Mobilization & Testing")
    currency_code: Mapped[str] = mapped_column(String(16), default="INR")
    currency_symbol: Mapped[str] = mapped_column(String(8), default="₹")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    project: Mapped["Project"] = relationship(back_populates="cost_config")


class CostComponent(Base):
    __tablename__ = "cost_components"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    boq_item_id: Mapped[int | None] = mapped_column(ForeignKey("boq_items.id", ondelete="CASCADE"), nullable=True)
    component_type: Mapped[str] = mapped_column(String(32), nullable=False)  # material, labour, equipment, other, overhead, contingency, tax
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    trace_id: Mapped[int | None] = mapped_column(ForeignKey("calculation_traces.id", ondelete="SET NULL"), nullable=True)


class ValidationIssue(Base):
    __tablename__ = "validation_issues"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)  # error, warning, info
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_action: Mapped[str] = mapped_column(Text, nullable=False)
    affected_entity_type: Mapped[str] = mapped_column(String(64), default="project")
    affected_entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    affected_label: Mapped[str] = mapped_column(String(200), default="")
    is_resolved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int | None] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    before_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    after_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Scenario(Base):
    __tablename__ = "scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    baseline_cost: Mapped[float] = mapped_column(Float, default=0.0)
    scenario_cost: Mapped[float] = mapped_column(Float, default=0.0)
    cost_delta: Mapped[float] = mapped_column(Float, default=0.0)
    cost_delta_pct: Mapped[float] = mapped_column(Float, default=0.0)
    results_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    changes: Mapped[list["ScenarioChange"]] = relationship(back_populates="scenario", cascade="all, delete-orphan")


class ScenarioChange(Base):
    __tablename__ = "scenario_changes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scenario_id: Mapped[int] = mapped_column(ForeignKey("scenarios.id", ondelete="CASCADE"), nullable=False, index=True)
    parameter_type: Mapped[str] = mapped_column(String(64), nullable=False)  # slab_thickness_mm, concrete_grade, masonry_thickness_mm, tile_size, wastage_pct, rate_multiplier_pct, floor_area_pct
    target_scope: Mapped[str] = mapped_column(String(120), default="all")
    original_value: Mapped[str] = mapped_column(String(120), default="")
    new_value: Mapped[str] = mapped_column(String(120), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="")

    scenario: Mapped["Scenario"] = relationship(back_populates="changes")


class OptimizationResult(Base):
    __tablename__ = "optimization_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    strategy_code: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    material_code: Mapped[str] = mapped_column(String(64), default="")
    current_requirement: Mapped[float] = mapped_column(Float, default=0.0)
    optimized_requirement: Mapped[float] = mapped_column(Float, default=0.0)
    unit: Mapped[str] = mapped_column(String(32), default="")
    estimated_cost_savings: Mapped[float] = mapped_column(Float, default=0.0)
    improvement_pct: Mapped[float] = mapped_column(Float, default=0.0)
    trade_offs: Mapped[str] = mapped_column(Text, default="")
    assumptions: Mapped[str] = mapped_column(Text, default="")
    safety_notice: Mapped[str] = mapped_column(
        Text,
        default="Preliminary estimation optimization only. Does not verify structural adequacy; obtain licensed structural engineer approval before modifying structural specifications.",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class StockRecord(Base):
    __tablename__ = "stock_records"
    __table_args__ = (
        UniqueConstraint("project_id", "material_code", name="uq_stock_project_material"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    material_code: Mapped[str] = mapped_column(String(64), nullable=False)
    material_name: Mapped[str] = mapped_column(String(150), nullable=False)
    available_quantity: Mapped[float] = mapped_column(Float, default=0.0)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    warehouse_location: Mapped[str] = mapped_column(String(150), default="Site Store")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ProcurementRecord(Base):
    __tablename__ = "procurement_records"
    __table_args__ = (
        UniqueConstraint("project_id", "material_code", name="uq_proc_project_material"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    material_code: Mapped[str] = mapped_column(String(64), nullable=False)
    material_name: Mapped[str] = mapped_column(String(150), nullable=False)
    base_requirement: Mapped[float] = mapped_column(Float, default=0.0)
    wastage_adjusted_qty: Mapped[float] = mapped_column(Float, default=0.0)
    available_stock: Mapped[float] = mapped_column(Float, default=0.0)
    net_to_purchase: Mapped[float] = mapped_column(Float, default=0.0)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, default=0.0)
    estimated_cost: Mapped[float] = mapped_column(Float, default=0.0)
    supplier_name: Mapped[str] = mapped_column(String(150), default="")
    supplier_contact: Mapped[str] = mapped_column(String(150), default="")
    status: Mapped[str] = mapped_column(String(32), default="planned")  # planned, ordered, partial, delivered
    expected_delivery_date: Mapped[str] = mapped_column(String(32), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class CarbonFactor(Base):
    __tablename__ = "carbon_factors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    material_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    material_name: Mapped[str] = mapped_column(String(150), nullable=False)
    factor_kgco2e_per_unit: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    source: Mapped[str] = mapped_column(String(200), default="Indicative Embodied Carbon Reference (Preliminary)")
    publication_date: Mapped[str] = mapped_column(String(32), default="2024-01")
    geographic_scope: Mapped[str] = mapped_column(String(100), default="India / General Indicative")
    assumptions: Mapped[str] = mapped_column(Text, default="Cradle-to-gate indicative factor; not a project-specific EPD or verified LCA.")


class DrawingUpload(Base):
    __tablename__ = "drawing_uploads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(32), nullable=False)  # pdf, png, jpg
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, default=1)
    preview_image_path: Mapped[str] = mapped_column(String(500), default="")
    extracted_text: Mapped[str] = mapped_column(Text, default="")
    analysis_notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), default="pending_review")  # pending_review, verified, imported
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    detected_elements: Mapped[list["DetectedDrawingElement"]] = relationship(
        back_populates="drawing", cascade="all, delete-orphan"
    )


class DetectedDrawingElement(Base):
    __tablename__ = "detected_drawing_elements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    drawing_id: Mapped[int] = mapped_column(ForeignKey("drawing_uploads.id", ondelete="CASCADE"), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    element_type: Mapped[str] = mapped_column(String(64), default="slab")
    floor_level: Mapped[str] = mapped_column(String(64), default="Ground Floor")
    detected_text: Mapped[str] = mapped_column(String(255), default="")
    length_m: Mapped[float] = mapped_column(Float, default=0.0)
    width_m: Mapped[float] = mapped_column(Float, default=0.0)
    height_or_depth_m: Mapped[float] = mapped_column(Float, default=0.0)
    thickness_m: Mapped[float] = mapped_column(Float, default=0.0)
    count: Mapped[int] = mapped_column(Integer, default=1)
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    imported_element_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    drawing: Mapped["DrawingUpload"] = relationship(back_populates="detected_elements")


class ReportRecord(Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    report_type: Mapped[str] = mapped_column(String(64), nullable=False)
    format: Mapped[str] = mapped_column(String(16), nullable=False)  # pdf, xlsx
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    sections_json: Mapped[list[str]] = mapped_column(JSON, default=list)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
