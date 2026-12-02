# BuildIQ Relational Database Schema

BuildIQ uses SQLAlchemy 2.x declarative models (`backend/app/models.py`) with foreign-key enforcement (`PRAGMA foreign_keys=ON` on SQLite) and a `schema_migrations` version table.

## Key Entities

| Table | Purpose |
|---|---|
| `projects` | Project metadata, floor count, built-up area, dimensions, status (`active`/`archived`), demo flag |
| `building_elements` | Typed civil elements (`slab`, `column`, `beam`, `isolated_footing`, `staircase`, `external_wall`, `reinforcement`, etc.) + `extra_params` JSON |
| `quantity_calculations` | Computed gross, deduction, and net quantities per element & activity, linked to `trace_id` |
| `calculation_traces` & `calculation_steps` | Full `WHY?` transparency ledger storing inputs, formula, method, ordered steps, assumptions, and timestamp |
| `materials`, `material_assumptions`, `wastage_assumptions` | Material catalog plus global defaults (`project_id IS NULL`) and project-specific overrides |
| `material_calculations` | Base quantity, wastage %, wastage quantity, and final requirement per source calculation |
| `rate_records`, `rate_analysis_lines`, `rate_history` | Composite rates (Material/Labour/Equipment/Other), source classification, project overrides, and change history |
| `boq_items` | Deduplicated BOQ rows (`UNIQUE(project_id, source_key)`), linked to `rate_record_id` and `trace_id` |
| `cost_configs` & `cost_components` | Project overhead %, contingency %, margin %, flat charges, tax %, and persisted cost breakdown |
| `validation_issues` & `audit_logs` | Automated audit findings (severity, explanation, suggested action) and immutable edit trail |
| `scenarios` & `scenario_changes` | Saved what-if parameter overrides and baseline vs scenario deltas |
| `optimization_results` | Constraint-driven waste & procurement optimization suggestions with safety disclaimers |
| `stock_records` & `procurement_records` | Site inventory and net purchase plans (`UNIQUE(project_id, material_code)`) |
| `carbon_factors` | Configurable embodied-carbon factors with source, publication date, and geographic scope |
| `drawing_uploads` & `detected_drawing_elements` | Uploaded PDF/PNG/JPG metadata, extracted text, and unverified/verified candidate elements |
| `reports` | Generated PDF and Excel report metadata |
| `app_settings` | Platform-level configuration key/value pairs |
