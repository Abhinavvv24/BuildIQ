# BuildIQ REST API Reference

Interactive OpenAPI/Swagger documentation is available at **`http://127.0.0.1:8000/docs`** when the backend is running.

## Endpoints Overview

- **Health & Dashboard:** `GET /api/health`, `GET /api/dashboard`
- **Projects:** `GET/POST /api/projects`, `GET/PUT/DELETE /api/projects/{id}`, `POST /api/projects/{id}/duplicate`, `POST /api/projects/{id}/archive`, `POST /api/projects/{id}/recalculate`, `POST /api/projects/demo/reset`
- **Building Elements:** `GET/POST /api/projects/{id}/elements`, `PUT/DELETE /api/elements/{id}`
- **Quantities, Materials & WHY? Traces:**
  - `GET /api/projects/{id}/quantities`, `POST /api/projects/{id}/quantities/recalculate`
  - `GET /api/projects/{id}/materials`, `POST /api/projects/{id}/materials/recalculate`
  - `GET /api/traces/{trace_id}`, `GET /api/projects/{id}/traces`
  - `GET/PUT /api/assumptions`, `GET/PUT /api/wastage`
- **BOQ Generator:** `GET /api/projects/{id}/boq`, `POST /api/projects/{id}/boq/generate`, `POST /api/projects/{id}/boq/items`, `PUT/DELETE /api/boq/items/{id}`
- **Rate Analysis:** `GET/POST /api/rates`, `PUT /api/rates/{id}`, `POST /api/rates/{id}/override`, `GET /api/rates/{id}/history`
- **Cost Estimation:** `GET /api/projects/{id}/cost`, `PUT /api/projects/{id}/cost/config`, `GET /api/costs/compare`
- **Audit & Validation:** `GET /api/projects/{id}/validation`, `POST /api/projects/{id}/validation/run`, `POST /api/validation/issues/{id}/resolve`, `GET /api/projects/{id}/audit-logs`
- **Scenario Lab:** `GET/POST /api/projects/{id}/scenarios`, `DELETE /api/scenarios/{id}`
- **Material Optimization:** `GET /api/projects/{id}/optimizations`, `POST /api/projects/{id}/optimizations/run`
- **Procurement & Stock:** `GET /api/projects/{id}/procurement`, `POST /api/projects/{id}/procurement/sync`, `PUT /api/procurement/{id}`, `GET/PUT /api/projects/{id}/stock`
- **Carbon Intelligence:** `GET /api/projects/{id}/carbon`, `GET /api/carbon/factors`, `PUT /api/carbon/factors/{id}`
- **Drawing Intelligence:** `GET /api/projects/{id}/drawings`, `POST /api/projects/{id}/drawings/upload`, `GET /api/drawings/{id}/preview`, `POST /api/drawings/{id}/elements`, `PUT /api/drawing-elements/{id}`, `POST /api/drawings/{id}/import-verified`
- **Reports:** `GET /api/reports/catalog`, `GET /api/projects/{id}/reports`, `POST /api/projects/{id}/reports/pdf`, `POST /api/projects/{id}/reports/excel`, `GET /api/reports/{id}/download`
- **Settings & Backup:** `GET/PUT /api/settings`, `POST /api/settings/backup`
