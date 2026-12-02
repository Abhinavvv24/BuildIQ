"""Procurement Planner Engine: syncs material requirements, stock deduction, and purchase tracking.

Strictly prevents negative net purchase quantities (net_to_purchase = max(0, wastage_adjusted - stock)).
"""

from __future__ import annotations

from typing import Any
from sqlalchemy.orm import Session

from app.models import ProcurementRecord, StockRecord
from app.services.material_engine import summarize_project_materials
from app.services.rate_engine import INDICATIVE_MATERIAL_PRICES


def sync_project_procurement(db: Session, project_id: int) -> list[ProcurementRecord]:
    """Generate or refresh procurement rows from current material requirements and site stock."""
    mat_summary = summarize_project_materials(db, project_id)
    stock_map = {
        s.material_code: s
        for s in db.query(StockRecord).filter(StockRecord.project_id == project_id).all()
    }
    existing_map = {
        p.material_code: p
        for p in db.query(ProcurementRecord).filter(ProcurementRecord.project_id == project_id).all()
    }

    active_codes = set()
    records: list[ProcurementRecord] = []
    for m in mat_summary:
        code = m["material_code"]
        active_codes.add(code)
        stock_rec = stock_map.get(code)
        avail = max(0.0, float(stock_rec.available_quantity)) if stock_rec else 0.0
        wastage_adj = float(m["final_quantity"])
        net_purchase = max(0.0, round(wastage_adj - avail, 3))
        default_price = INDICATIVE_MATERIAL_PRICES.get(code, (0.0, m["unit"]))[0]

        rec = existing_map.get(code)
        if not rec:
            rec = ProcurementRecord(
                project_id=project_id,
                material_code=code,
                material_name=m["material_name"],
                unit=m["unit"],
                unit_price=default_price,
                status="planned",
            )
            db.add(rec)

        rec.material_name = m["material_name"]
        rec.base_requirement = m["base_quantity"]
        rec.wastage_adjusted_qty = wastage_adj
        rec.available_stock = avail
        rec.net_to_purchase = net_purchase
        rec.unit = m["unit"]
        if rec.unit_price <= 0:
            rec.unit_price = default_price
        rec.estimated_cost = round(net_purchase * float(rec.unit_price), 2)
        records.append(rec)

    # Remove stale procurement rows whose materials no longer exist in project calculations
    for code, stale in existing_map.items():
        if code not in active_codes:
            db.delete(stale)

    db.flush()
    return sorted(records, key=lambda r: r.material_code)


def adjust_stock(
    db: Session,
    project_id: int,
    material_code: str,
    material_name: str,
    available_quantity: float,
    unit: str,
    warehouse_location: str = "Site Store",
) -> StockRecord:
    """Create or update available site stock (enforces non-negative stock) and re-sync procurement."""
    if available_quantity < 0:
        raise ValueError("Available stock quantity cannot be negative.")
    rec = (
        db.query(StockRecord)
        .filter(StockRecord.project_id == project_id, StockRecord.material_code == material_code)
        .first()
    )
    if not rec:
        rec = StockRecord(
            project_id=project_id,
            material_code=material_code,
            material_name=material_name,
            available_quantity=round(available_quantity, 3),
            unit=unit,
            warehouse_location=warehouse_location,
        )
        db.add(rec)
    else:
        rec.available_quantity = round(available_quantity, 3)
        rec.warehouse_location = warehouse_location
    db.flush()
    sync_project_procurement(db, project_id)
    return rec
