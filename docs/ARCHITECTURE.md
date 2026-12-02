# BuildIQ Architecture & Deployment Guide

## System Architecture

```
React + TypeScript (Vite / Tailwind v4 / Recharts)
        │  HTTP JSON & Binary Downloads (/api/*)
        ▼
FastAPI Routers (15 domain routers)
        │
        ├── Quantity Engine (element-specific geometric methods + formwork/PCC/excavation)
        ├── Material Engine (base -> conversion -> wastage -> final requirement)
        ├── Trace Service (WHY? ledger & ordered calculation steps)
        ├── BOQ Engine (deduplicated aggregation + custom item audit)
        ├── Rate Engine (composite analysis + global/project overrides + history)
        ├── Cost Engine (zero double-counting decomposition + overheads/taxes)
        ├── Validation Engine (engineering sanity & data quality scoring)
        ├── Scenario Engine (non-destructive baseline vs what-if simulation)
        ├── Optimization Engine (waste/layout/stock savings + safety notice)
        ├── Procurement Engine (stock netting, clamped >= 0)
        ├── Carbon Engine (preliminary kgCO2e with factor metadata)
        ├── Drawing Engine (PyMuPDF/Pillow preview + text parsing + verification gate)
        └── Report Service (ReportLab PDFs + openpyxl formula workbooks)
        │
        ▼
SQLAlchemy 2.x ORM ──► SQLite (default) or PostgreSQL (via BUILDIQ_DATABASE_URL)
```

## Production Deployment Notes

1. **PostgreSQL Migration:** Set `BUILDIQ_DATABASE_URL=postgresql+psycopg://user:pass@host:5432/buildiq` and install `psycopg[binary]`. Run `init_db()` on startup.
2. **Frontend Build:** Run `npm run build` in `frontend/` and serve `frontend/dist` behind Nginx/Caddy, forwarding `/api/*` to `uvicorn app.main:app --host 0.0.0.0 --port 8000`.
3. **Security:** Set a strong `BUILDIQ_SECRET_KEY`, restrict `BUILDIQ_CORS_ORIGINS` to your production domain, and back up `backend/data/buildiq.db` (or PostgreSQL) regularly.
