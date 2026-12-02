"""Pydantic v2 request and response schemas for BuildIQ API."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    code: str | None = Field(default=None, max_length=50)
    location: str = ""
    building_type: str = "Residential"
    construction_type: str = "RCC Framed Structure"
    num_floors: int = Field(default=1, ge=1, le=200)
    built_up_area_sqm: float = Field(default=100.0, ge=0.0)
    plot_length_m: float = Field(default=0.0, ge=0.0)
    plot_width_m: float = Field(default=0.0, ge=0.0)
    typical_floor_height_m: float = Field(default=3.0, gt=0.0)
    description: str = ""
    assumptions_notes: str = ""


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    location: str | None = None
    building_type: str | None = None
    construction_type: str | None = None
    num_floors: int | None = Field(default=None, ge=1, le=200)
    built_up_area_sqm: float | None = Field(default=None, ge=0.0)
    plot_length_m: float | None = Field(default=None, ge=0.0)
    plot_width_m: float | None = Field(default=None, ge=0.0)
    typical_floor_height_m: float | None = Field(default=None, gt=0.0)
    description: str | None = None
    status: str | None = None
    assumptions_notes: str | None = None


class BuildingElementCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    element_type: str
    floor_level: str = "Ground Floor"
    count: int = Field(default=1, ge=1)
    length_m: float = Field(default=0.0, ge=0.0)
    width_m: float = Field(default=0.0, ge=0.0)
    height_or_depth_m: float = Field(default=0.0, ge=0.0)
    thickness_m: float = Field(default=0.0, ge=0.0)
    openings_area_sqm: float = Field(default=0.0, ge=0.0)
    extra_params: dict[str, Any] = Field(default_factory=dict)
    concrete_grade: str = "M20"
    mortar_ratio: str = "1:6"
    include_formwork: bool = True
    notes: str = ""


class BuildingElementUpdate(BaseModel):
    name: str | None = None
    element_type: str | None = None
    floor_level: str | None = None
    count: int | None = Field(default=None, ge=1)
    length_m: float | None = Field(default=None, ge=0.0)
    width_m: float | None = Field(default=None, ge=0.0)
    height_or_depth_m: float | None = Field(default=None, ge=0.0)
    thickness_m: float | None = Field(default=None, ge=0.0)
    openings_area_sqm: float | None = Field(default=None, ge=0.0)
    extra_params: dict[str, Any] | None = None
    concrete_grade: str | None = None
    mortar_ratio: str | None = None
    include_formwork: bool | None = None
    notes: str | None = None


class AssumptionUpsert(BaseModel):
    project_id: int | None = None
    key: str
    value: str
    numeric_value: float | None = None


class WastageUpsert(BaseModel):
    project_id: int | None = None
    material_code: str
    material_name: str | None = None
    wastage_pct: float = Field(..., ge=0.0, le=50.0)
    rationale: str | None = None


class BOQItemCreate(BaseModel):
    category: str = "Other"
    description: str = Field(..., min_length=2)
    quantity: float = Field(..., ge=0.0)
    unit: str = Field(..., min_length=1, max_length=32)
    rate: float = Field(default=0.0, ge=0.0)
    material_details: str = ""
    calculation_reference: str = "Custom User Entry"


class BOQItemUpdate(BaseModel):
    category: str | None = None
    description: str | None = None
    quantity: float | None = Field(default=None, ge=0.0)
    unit: str | None = None
    rate: float | None = Field(default=None, ge=0.0)
    material_details: str | None = None
    reason: str = "Manual BOQ edit"


class RateLineIn(BaseModel):
    component_type: str
    component_name: str
    coefficient: float = Field(..., ge=0.0)
    unit: str
    unit_rate: float = Field(..., ge=0.0)
    notes: str = ""


class RateCreate(BaseModel):
    project_id: int | None = None
    item_code: str
    item_name: str
    category: str
    description: str = ""
    unit: str
    material_cost: float = Field(default=0.0, ge=0.0)
    labour_cost: float = Field(default=0.0, ge=0.0)
    equipment_cost: float = Field(default=0.0, ge=0.0)
    other_cost: float = Field(default=0.0, ge=0.0)
    rate_source: str = "user_entered"
    location: str = "User Specified"
    notes: str = ""
    analysis_lines: list[RateLineIn] = Field(default_factory=list)


class RateUpdate(BaseModel):
    item_name: str | None = None
    description: str | None = None
    material_cost: float | None = Field(default=None, ge=0.0)
    labour_cost: float | None = Field(default=None, ge=0.0)
    equipment_cost: float | None = Field(default=None, ge=0.0)
    other_cost: float | None = Field(default=None, ge=0.0)
    rate_source: str | None = None
    location: str | None = None
    notes: str | None = None
    reason: str = "User rate update"
    analysis_lines: list[RateLineIn] | None = None


class CostConfigUpdate(BaseModel):
    overhead_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    contingency_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    tax_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    profit_margin_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    other_charges_flat: float | None = Field(default=None, ge=0.0)
    other_charges_label: str | None = None
    currency_code: str | None = None
    currency_symbol: str | None = None


class ScenarioChangeIn(BaseModel):
    parameter_type: str
    target_scope: str = "all"
    original_value: str = ""
    new_value: str
    notes: str = ""


class ScenarioCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    description: str = ""
    changes: list[ScenarioChangeIn]


class OptimizationRunIn(BaseModel):
    target_wastage_reduction_pct: float = Field(default=1.5, ge=0.0, le=5.0)
    include_tile_layout_opt: bool = True
    include_stock_netting: bool = True
    include_rmc_batching: bool = True


class StockUpdateIn(BaseModel):
    material_code: str
    material_name: str
    available_quantity: float = Field(..., ge=0.0)
    unit: str
    warehouse_location: str = "Site Store"


class ProcurementUpdateIn(BaseModel):
    unit_price: float | None = Field(default=None, ge=0.0)
    supplier_name: str | None = None
    supplier_contact: str | None = None
    status: str | None = None
    expected_delivery_date: str | None = None
    notes: str | None = None


class CarbonFactorUpdateIn(BaseModel):
    factor_kgco2e_per_unit: float = Field(..., ge=0.0)
    source: str | None = None
    publication_date: str | None = None
    geographic_scope: str | None = None
    assumptions: str | None = None


class DrawingElementIn(BaseModel):
    label: str
    element_type: str = "slab"
    floor_level: str = "Ground Floor"
    detected_text: str = "Manual takeoff mark"
    length_m: float = Field(default=0.0, ge=0.0)
    width_m: float = Field(default=0.0, ge=0.0)
    height_or_depth_m: float = Field(default=0.0, ge=0.0)
    thickness_m: float = Field(default=0.0, ge=0.0)
    count: int = Field(default=1, ge=1)
    is_verified: bool = True


class DrawingElementUpdateIn(BaseModel):
    label: str | None = None
    element_type: str | None = None
    floor_level: str | None = None
    length_m: float | None = Field(default=None, ge=0.0)
    width_m: float | None = Field(default=None, ge=0.0)
    height_or_depth_m: float | None = Field(default=None, ge=0.0)
    thickness_m: float | None = Field(default=None, ge=0.0)
    count: int | None = Field(default=None, ge=1)
    is_verified: bool | None = None


class PdfReportRequest(BaseModel):
    report_type: str = "complete_project_report"
    sections: list[str] | None = None


class ExcelReportRequest(BaseModel):
    workbook_type: str = "boq_workbook"


class SettingsUpdateIn(BaseModel):
    settings: dict[str, str]
