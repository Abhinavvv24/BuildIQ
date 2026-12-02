"""BuildIQ FastAPI application entry point."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import SessionLocal, init_db
from app.routers import (
    boq,
    calculations,
    carbon,
    costs,
    dashboard,
    drawings,
    elements,
    optimization,
    procurement,
    projects,
    rates,
    reports,
    scenarios,
    settings as settings_router,
    validation,
)
from app.services.material_engine import ensure_default_assumptions
from app.services.rate_engine import ensure_default_rates
from app.services.carbon_engine import ensure_default_carbon_factors
from app.services.seed_service import ensure_demo_project

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("buildiq")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        ensure_default_assumptions(db)
        ensure_default_rates(db)
        ensure_default_carbon_factors(db)
        if settings.seed_demo:
            ensure_demo_project(db, force=False)
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Error during BuildIQ startup initialization")
    finally:
        db.close()
    yield


app = FastAPI(
    title="BuildIQ — Intelligent Construction Estimation & Decision Platform",
    description="Calculate. Verify. Optimize. Build.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled exception: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error occurred."})


@app.get("/api/health")
def health():
    return {"status": "ok", "app": "BuildIQ", "tagline": "Calculate. Verify. Optimize. Build."}


for r in (
    dashboard.router,
    projects.router,
    elements.router,
    calculations.router,
    boq.router,
    rates.router,
    costs.router,
    validation.router,
    scenarios.router,
    optimization.router,
    procurement.router,
    carbon.router,
    drawings.router,
    reports.router,
    settings_router.router,
):
    app.include_router(r)
