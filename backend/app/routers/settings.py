"""Application Settings and Database Backup router."""

from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import AppSetting
from app.schemas import SettingsUpdateIn

router = APIRouter(prefix="/api/settings", tags=["Settings"])


DEFAULT_APP_SETTINGS = {
    "organization_name": "BuildIQ Engineering Desk",
    "default_currency": "INR",
    "currency_symbol": "₹",
    "measurement_system": "Metric (SI: m, m², m³, kg)",
    "engineering_disclaimer": "All indicative assumptions, sample rates, and preliminary carbon factors require licensed engineer and market verification prior to construction tendering.",
}


@router.get("")
def get_settings(db: Session = Depends(get_db)):
    rows = {r.key: r.value for r in db.query(AppSetting).all()}
    merged = {**DEFAULT_APP_SETTINGS, **rows}
    backups = sorted(
        [p.name for p in settings.backup_dir.glob("*.db")],
        reverse=True,
    )[:10]
    return {"settings": merged, "environment": settings.env, "backups": backups}


@router.put("")
def update_settings(payload: SettingsUpdateIn, db: Session = Depends(get_db)):
    for k, v in payload.settings.items():
        rec = db.query(AppSetting).filter(AppSetting.key == k).first()
        if not rec:
            db.add(AppSetting(key=k, value=str(v)))
        else:
            rec.value = str(v)
    db.commit()
    return get_settings(db)


@router.post("/backup")
def backup_database():
    if not settings.database_url.startswith("sqlite"):
        return {"created": False, "message": "File backup applies to SQLite; use pg_dump for PostgreSQL."}
    db_path = (settings.data_dir / "buildiq.db").resolve()
    if not db_path.exists():
        return {"created": False, "message": "SQLite database file not found yet."}
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_name = f"buildiq_backup_{ts}.db"
    dest = (settings.backup_dir / backup_name).resolve()
    shutil.copy2(str(db_path), str(dest))
    return {"created": True, "filename": backup_name, "size_bytes": dest.stat().st_size}
