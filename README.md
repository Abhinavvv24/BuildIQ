# BuildIQ — Intelligent Construction Estimation & Decision Platform

**Tagline:** *Calculate. Verify. Optimize. Build.*

BuildIQ is a full-stack Civil Engineering estimation, quantity takeoff, Bill of Quantities (BOQ), rate analysis, validation, scenario modeling, procurement, preliminary embodied-carbon, and drawing-assisted takeoff platform.

---

## Core Capabilities

1. **Dashboard & Project Management** — Portfolio KPIs, project creation/editing/duplication/archiving, and an end-to-end **G+2 Residential Building** demonstration project (`Aarav Heights`).
2. **Building Elements & Quantity Calculator** — Distinct civil engineering calculation methods for slabs, columns (rectangular/circular), beams (with optional slab overlap deduction), strip/raft/isolated footings (including trapezoidal frustum prismoidal formula, PCC bed, and pit excavation), geometric staircases (waist slab + triangular step prisms + landing), concrete walls, brick/block masonry with openings, internal/external plaster, flooring, tiling, painting, waterproofing, and **explicit BBS reinforcement** (never guessed from concrete volume).
3. **Material Calculation Engine** — Base Quantity → Material Conversion → Wastage Adjustment → Final Requirement with global defaults and project-specific overrides.
4. **WHY? Calculation Traceability** — Every quantity, material, BOQ, and cost figure carries a `WHY?` button backed by persisted `calculation_traces` and ordered `calculation_steps` in SQLite/PostgreSQL.
5. **Automated BOQ Generator** — Duplicate-free BOQ generation linked directly to source calculations, supporting category filtering, search, custom items, and audited manual edits.
6. **Rate Database & Composite Rate Analysis** — Material + Labour + Equipment + Other cost breakdowns, project-level overrides, rate history, and explicit distinction between `indicative_sample`, `user_entered`, and `verified_external` rates.
7. **Cost Estimation** — Direct BOQ subtotal, configurable overheads, contingency, margin, flat charges, taxes/GST, cost per m², and cross-project comparison without double-counting.
8. **Audit & Validation Engine** — Detects missing dimensions, negative/zero values, duplicates, openings exceeding wall area, anomalous cement consumption, anomalous wastage, and missing rates with a Data Quality Score.
9. **Scenario Lab** — Non-destructive what-if analysis comparing slab thickness, concrete grade, masonry thickness, tile sizing, wastage, floor area, and rate changes against the preserved baseline.
10. **Material Optimization** — Waste, tile-layout, batching, and stock-netting recommendations with trade-offs and mandatory structural safety disclaimers.
11. **Procurement Planner** — Net purchase calculation (`max(0, wastage_adjusted - stock)`), site stock adjustments, supplier tracking, and purchase status management.
12. **Carbon Intelligence** — Preliminary embodied-carbon estimates (`kgCO2e` / `tCO2e`) using configurable emission factors with source/scope metadata.
13. **Drawing Intelligence** — Secure PDF/PNG/JPG upload, PyMuPDF page rendering & text/dimension parsing, and a mandatory human verification workflow before importing elements.
14. **PDF & Excel Reporting** — 11 branded ReportLab PDF templates (plus selectable sections for Complete Project Report) and 7 openpyxl Excel workbooks with live formulas.

---

## Technology Stack

- **Backend:** Python 3.14, FastAPI, SQLAlchemy 2.x, Pydantic v2, ReportLab, openpyxl, PyMuPDF, Pillow, pytest
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, Recharts, Lucide React
- **Database:** SQLite (default, with WAL & foreign keys enabled) — architecture ready for PostgreSQL via `BUILDIQ_DATABASE_URL`

---

## Quick Start (Local Development)

### 1. Environment Configuration
Copy `.env.example` to `.env` if you wish to customize paths, CORS origins, or database URL:
```powershell
Copy-Item .env.example .env
```

### 2. Backend Setup & Startup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
```
On startup, BuildIQ initializes the database schema, seeds global defaults, and creates the **Aarav Heights — G+2 Residential Building** demo project automatically.

### 3. Frontend Setup & Startup
In a second terminal:
```powershell
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173** in your browser. Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.

### Vercel (ephemeral demo)

Import the repository root as a Vercel project. The root `vercel.json` builds the FastAPI backend and Vite frontend as separate services, routes `/api/*` to the backend, and sends other paths to the frontend. The frontend uses same-origin `/api/...` requests, so no service binding is needed.

On Vercel, the backend defaults its SQLite database and generated files to `/tmp/buildiq`. This supports a demo deployment only: the filesystem is ephemeral and may differ between function instances, so database changes, uploads, reports, and backups are not durable. Use a shared database and persistent object storage before relying on this deployment for production data.

---

## Running Automated Tests

### Backend (`pytest`)
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

### Frontend Typecheck & Production Build
```powershell
cd frontend
npm run build
```

---

## Documentation Index

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE.md)
- [REST API Reference](docs/API.md)

---

## Known Limitations & Engineering Disclaimers

1. **Indicative Defaults Only:** Sample mix ratios, dry volume factors, wastage rates, composite work rates, and embodied-carbon factors are illustrative defaults. Always replace with project specifications, local DSR/market quotes, and verified EPDs.
2. **Not Structural Design Software:** BuildIQ performs quantity takeoff and cost estimation; it does not check structural load paths, reinforcement detailing, or code compliance.
3. **Reinforcement Steel:** BuildIQ intentionally refuses to guess steel tonnage from concrete volume; supply explicit Bar Bending Schedule (BBS) weights or bar lengths.
4. **Drawing Intelligence:** Automated extraction parses vector text from PDFs using regex heuristics. Scanned raster PDFs, PNGs, and JPGs rely on manual marking/verification on the rendered preview; no OCR engine is assumed.
5. **Preliminary Carbon Estimates:** Carbon Intelligence provides screening-level cradle-to-gate estimates, not verified ISO 14040 / EN 15978 LCAs.
