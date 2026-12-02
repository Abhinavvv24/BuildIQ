export type NavPageId =
  | 'dashboard'
  | 'projects'
  | 'elements'
  | 'quantities'
  | 'materials'
  | 'boq'
  | 'rates'
  | 'costs'
  | 'validation'
  | 'scenarios'
  | 'optimization'
  | 'procurement'
  | 'carbon'
  | 'drawings'
  | 'reports'
  | 'settings';

export interface Project {
  id: number;
  name: string;
  code: string;
  location: string;
  building_type: string;
  construction_type: string;
  num_floors: number;
  built_up_area_sqm: number;
  plot_length_m: number;
  plot_width_m: number;
  typical_floor_height_m: number;
  description: string;
  status: string;
  is_demo: boolean;
  assumptions_notes: string;
  element_count: number;
  estimated_cost: number;
  cost_per_sqm: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface TraceStep {
  order: number;
  label: string;
  expression: string;
  value: number;
  unit: string;
}

export interface CalculationTrace {
  id: number;
  project_id: number | null;
  entity_type: string;
  entity_id: number | null;
  title: string;
  inputs: Record<string, unknown>;
  formula: string;
  calculation_method: string;
  steps: TraceStep[];
  final_result: number;
  unit: string;
  assumptions: Record<string, unknown>;
  reference_basis: string;
  wastage_pct: number | null;
  calculated_at: string | null;
}

export interface ElementQuantityBrief {
  id: number;
  activity_type: string;
  description: string;
  net_quantity: number;
  unit: string;
  trace_id: number | null;
}

export interface BuildingElement {
  id: number;
  project_id: number;
  name: string;
  element_type: string;
  category: string;
  floor_level: string;
  unit: string;
  count: number;
  length_m: number;
  width_m: number;
  height_or_depth_m: number;
  thickness_m: number;
  openings_area_sqm: number;
  extra_params: Record<string, unknown>;
  concrete_grade: string;
  mortar_ratio: string;
  include_formwork: boolean;
  notes: string;
  quantities: ElementQuantityBrief[];
}

export interface QuantityItem {
  id: number;
  element_id: number;
  activity_type: string;
  description: string;
  gross_quantity: number;
  deduction_quantity: number;
  net_quantity: number;
  unit: string;
  formula_used: string;
  trace_id: number | null;
  calculated_at: string | null;
}

export interface MaterialSummaryItem {
  material_code: string;
  material_name: string;
  unit: string;
  base_quantity: number;
  wastage_quantity: number;
  final_quantity: number;
  effective_wastage_pct: number;
  line_count: number;
}

export interface MaterialLine {
  id: number;
  quantity_calc_id: number | null;
  element_id: number | null;
  material_code: string;
  material_name: string;
  source_activity: string;
  base_quantity: number;
  base_unit: string;
  wastage_pct: number;
  wastage_quantity: number;
  final_quantity: number;
  unit: string;
  trace_id: number | null;
}

export interface AssumptionItem {
  id: number;
  project_id: number | null;
  is_project_override: boolean;
  category: string;
  key: string;
  label: string;
  value: string;
  numeric_value: number | null;
  unit: string;
  is_indicative: boolean;
  description: string;
}

export interface WastageItem {
  id: number;
  project_id: number | null;
  is_project_override: boolean;
  material_code: string;
  material_name: string;
  wastage_pct: number;
  rationale: string;
  is_indicative: boolean;
}

export interface BOQItem {
  id: number;
  project_id: number;
  item_no: string;
  source_key: string;
  category: string;
  description: string;
  quantity: number;
  unit: string;
  rate_record_id: number | null;
  rate: number;
  amount: number;
  material_details: string;
  calculation_reference: string;
  source_calc_ids: number[];
  is_custom: boolean;
  is_quantity_overridden: boolean;
  trace_id: number | null;
}

export interface RateAnalysisLine {
  id: number;
  component_type: string;
  component_name: string;
  coefficient: number;
  unit: string;
  unit_rate: number;
  amount: number;
  notes: string;
}

export interface RateRecord {
  id: number;
  project_id: number | null;
  is_project_override: boolean;
  item_code: string;
  item_name: string;
  category: string;
  description: string;
  unit: string;
  material_cost: number;
  labour_cost: number;
  equipment_cost: number;
  other_cost: number;
  total_rate: number;
  rate_source: string;
  location: string;
  effective_date: string;
  is_composite: boolean;
  notes: string;
  analysis_lines: RateAnalysisLine[];
}

export interface CostSummary {
  project_id: number;
  project_name: string;
  built_up_area_sqm: number;
  currency_code: string;
  currency_symbol: string;
  config: {
    overhead_pct: number;
    contingency_pct: number;
    tax_pct: number;
    profit_margin_pct: number;
    other_charges_flat: number;
    other_charges_label: string;
  };
  components: {
    material: number;
    labour: number;
    equipment: number;
    other: number;
  };
  category_breakdown: Array<{
    category: string;
    material: number;
    labour: number;
    equipment: number;
    other: number;
    total: number;
  }>;
  items: Array<{
    id: number;
    item_no: string;
    category: string;
    description: string;
    quantity: number;
    unit: string;
    rate: number;
    amount: number;
    material_cost: number;
    labour_cost: number;
    equipment_cost: number;
    other_cost: number;
    trace_id: number | null;
  }>;
  direct_subtotal: number;
  overhead_amount: number;
  contingency_amount: number;
  profit_amount: number;
  other_charges_flat: number;
  pre_tax_total: number;
  tax_amount: number;
  grand_total: number;
  cost_per_sqm: number;
  trace_id: number | null;
}

export interface ValidationIssue {
  id: number;
  project_id: number;
  severity: 'error' | 'warning' | 'info';
  code: string;
  title: string;
  explanation: string;
  suggested_action: string;
  affected_entity_type: string;
  affected_entity_id: number | null;
  affected_label: string;
  is_resolved: boolean;
  created_at: string | null;
}

export interface ScenarioItem {
  id: number;
  project_id: number;
  name: string;
  description: string;
  baseline_cost: number;
  scenario_cost: number;
  cost_delta: number;
  cost_delta_pct: number;
  results: {
    baseline: { quantities: Record<string, number>; grand_total: number; total_carbon_kgco2e: number };
    scenario: { quantities: Record<string, number>; grand_total: number; total_carbon_kgco2e: number };
    quantity_deltas: Record<string, number>;
    material_comparisons: Array<{
      material_code: string;
      material_name: string;
      unit: string;
      baseline_qty: number;
      scenario_qty: number;
      delta_qty: number;
      delta_pct: number;
    }>;
    carbon_delta_kgco2e: number;
  };
  changes: Array<{
    id: number;
    parameter_type: string;
    target_scope: string;
    original_value: string;
    new_value: string;
    notes: string;
  }>;
  created_at: string | null;
}

export interface OptimizationItem {
  id: number;
  strategy_code: string;
  title: string;
  material_code: string;
  current_requirement: number;
  optimized_requirement: number;
  unit: string;
  estimated_cost_savings: number;
  improvement_pct: number;
  trade_offs: string;
  assumptions: string;
  safety_notice: string;
}

export interface ProcurementItem {
  id: number;
  project_id: number;
  material_code: string;
  material_name: string;
  base_requirement: number;
  wastage_adjusted_qty: number;
  available_stock: number;
  net_to_purchase: number;
  unit: string;
  unit_price: number;
  estimated_cost: number;
  supplier_name: string;
  supplier_contact: string;
  status: string;
  expected_delivery_date: string;
  notes: string;
}

export interface CarbonSummary {
  project_id: number;
  disclaimer: string;
  total_kgco2e: number;
  total_tonnes_co2e: number;
  breakdown: Array<{
    material_code: string;
    material_name: string;
    quantity: number;
    unit: string;
    emission_factor: number;
    emissions_kgco2e: number;
    share_pct: number;
    source: string;
    assumptions: string;
  }>;
  reduction_opportunities: Array<{
    title: string;
    potential_reduction_kgco2e: number;
    notes: string;
  }>;
}

export interface DrawingUploadItem {
  id: number;
  project_id: number;
  original_filename: string;
  file_type: string;
  file_size_bytes: number;
  page_count: number;
  preview_url: string | null;
  extracted_text: string;
  analysis_notes: string;
  status: string;
  uploaded_at: string | null;
  detected_elements: Array<{
    id: number;
    drawing_id: number;
    label: string;
    element_type: string;
    floor_level: string;
    detected_text: string;
    length_m: number;
    width_m: number;
    height_or_depth_m: number;
    thickness_m: number;
    count: number;
    confidence: number;
    is_verified: boolean;
    imported_element_id: number | null;
  }>;
}
