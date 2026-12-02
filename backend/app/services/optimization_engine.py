"""Material Optimization Engine: identifies waste, surplus, cutting and procurement savings
without compromising structural safety or specified design requirements.
"""

from __future__ import annotations

from typing import Any
from sqlalchemy.orm import Session

from app.models import OptimizationResult, StockRecord
from app.services.material_engine import summarize_project_materials
from app.services.rate_engine import INDICATIVE_MATERIAL_PRICES


SAFETY_NOTICE = (
    "Preliminary cost/waste optimization suggestion only. BuildIQ does NOT evaluate structural safety, "
    "load paths, or code compliance. Any specification or material substitution requires written approval "
    "from the Structural Engineer of Record."
)


def run_material_optimization(
    db: Session,
    project_id: int,
    target_wastage_reduction_pct: float = 1.5,
    include_tile_layout_opt: bool = True,
    include_stock_netting: bool = True,
    include_rmc_batching: bool = True,
) -> list[OptimizationResult]:
    """Generate transparent, constraint-aware material optimization recommendations."""
    db.query(OptimizationResult).filter(OptimizationResult.project_id == project_id).delete()
    db.flush()

    mat_summary = summarize_project_materials(db, project_id)
    stock_rows = {
        s.material_code: s.available_quantity
        for s in db.query(StockRecord).filter(StockRecord.project_id == project_id).all()
    }
    results: list[OptimizationResult] = []

    # 1. Tile cutting waste optimization
    tiles = next((m for m in mat_summary if m["material_code"] == "tiles"), None)
    if include_tile_layout_opt and tiles and tiles["final_quantity"] > 0:
        curr = tiles["final_quantity"]
        # Reducing tile cutting waste from current ~7% down to ~4% via modular layout planning
        new_w_pct = max(2.5, tiles["effective_wastage_pct"] - 3.0)
        opt_qty = round(tiles["base_quantity"] * (1.0 + new_w_pct / 100.0), 2)
        saved_qty = max(0.0, curr - opt_qty)
        unit_price = INDICATIVE_MATERIAL_PRICES["tiles"][0]
        savings = round(saved_qty * unit_price, 2)
        imp_pct = round((saved_qty / curr * 100.0) if curr > 0 else 0.0, 2)
        if saved_qty > 0:
            res = OptimizationResult(
                project_id=project_id,
                strategy_code="TILE_MODULAR_LAYOUT",
                title="Optimize Tile Cutting Layout & Room Modularity",
                material_code="tiles",
                current_requirement=curr,
                optimized_requirement=opt_qty,
                unit="nos",
                estimated_cost_savings=savings,
                improvement_pct=imp_pct,
                trade_offs="Requires pre-laying dry bond pattern and selecting room-compatible tile dimensions; slightly higher layout supervision.",
                assumptions=f"Reduces tile cutting wastage from {tiles['effective_wastage_pct']}% to {new_w_pct:.1f}% using indicative tile price ₹{unit_price}/tile.",
                safety_notice=SAFETY_NOTICE,
            )
            db.add(res)
            results.append(res)

    # 2. Ready-mix / controlled batching cement & aggregate waste reduction
    cement = next((m for m in mat_summary if m["material_code"] == "cement"), None)
    if include_rmc_batching and cement and cement["final_quantity"] > 0:
        curr = cement["final_quantity"]
        new_w_pct = max(1.0, cement["effective_wastage_pct"] - min(target_wastage_reduction_pct, 2.0))
        opt_qty = round(cement["base_quantity"] * (1.0 + new_w_pct / 100.0), 2)
        saved_qty = max(0.0, curr - opt_qty)
        unit_price = INDICATIVE_MATERIAL_PRICES["cement"][0]
        savings = round(saved_qty * unit_price, 2)
        imp_pct = round((saved_qty / curr * 100.0) if curr > 0 else 0.0, 2)
        if saved_qty > 0:
            res = OptimizationResult(
                project_id=project_id,
                strategy_code="CONTROLLED_BATCHING_CEMENT",
                title="Controlled Weigh-Batching & Covered Storage for Cement",
                material_code="cement",
                current_requirement=curr,
                optimized_requirement=opt_qty,
                unit="bags",
                estimated_cost_savings=savings,
                improvement_pct=imp_pct,
                trade_offs="Requires dry, elevated shed storage and weigh-batching calibration; does not alter design mix cement content.",
                assumptions=f"Targets site handling loss reduction from {cement['effective_wastage_pct']}% to {new_w_pct:.1f}% without lowering structural concrete grade.",
                safety_notice=SAFETY_NOTICE,
            )
            db.add(res)
            results.append(res)

    # 3. Stock-first surplus avoidance across all materials
    if include_stock_netting:
        for m in mat_summary:
            code = m["material_code"]
            avail = float(stock_rows.get(code, 0.0))
            if avail > 0:
                curr = m["final_quantity"]
                net = max(0.0, round(curr - avail, 2))
                used_stock = round(curr - net, 2)
                price = INDICATIVE_MATERIAL_PRICES.get(code, (0.0, ""))[0]
                savings = round(used_stock * price, 2)
                imp_pct = round((used_stock / curr * 100.0) if curr > 0 else 0.0, 2)
                res = OptimizationResult(
                    project_id=project_id,
                    strategy_code=f"STOCK_REUSE_{code.upper()}",
                    title=f"Utilize Available Site Stock for {m['material_name']}",
                    material_code=code,
                    current_requirement=curr,
                    optimized_requirement=net,
                    unit=m["unit"],
                    estimated_cost_savings=savings,
                    improvement_pct=imp_pct,
                    trade_offs="Requires quality/expiry inspection (especially for cement shelf life) before issuing existing stock.",
                    assumptions=f"Applies {avail:.2f} {m['unit']} of verified site stock before issuing fresh purchase orders.",
                    safety_notice=SAFETY_NOTICE,
                )
                db.add(res)
                results.append(res)

    # 4. General aggregate & brick handling waste discipline
    for code, title in [("bricks", "Palletized Brick Unloading to Cut Breakage"), ("sand", "Paved Stockpile Pad for Sand & Aggregate")]:
        m = next((x for x in mat_summary if x["material_code"] == code), None)
        if m and m["final_quantity"] > 0 and m["effective_wastage_pct"] > 2.0:
            curr = m["final_quantity"]
            new_w = max(2.0, m["effective_wastage_pct"] - target_wastage_reduction_pct)
            opt_q = round(m["base_quantity"] * (1.0 + new_w / 100.0), 2)
            saved = max(0.0, curr - opt_q)
            price = INDICATIVE_MATERIAL_PRICES.get(code, (0.0, ""))[0]
            if saved > 0:
                res = OptimizationResult(
                    project_id=project_id,
                    strategy_code=f"WASTE_DISCIPLINE_{code.upper()}",
                    title=title,
                    material_code=code,
                    current_requirement=curr,
                    optimized_requirement=opt_q,
                    unit=m["unit"],
                    estimated_cost_savings=round(saved * price, 2),
                    improvement_pct=round((saved / curr * 100.0) if curr > 0 else 0.0, 2),
                    trade_offs="Requires modest site-prep or palletized delivery coordination with supplier.",
                    assumptions=f"Lowers wastage from {m['effective_wastage_pct']}% to {new_w:.1f}%.",
                    safety_notice=SAFETY_NOTICE,
                )
                db.add(res)
                results.append(res)

    db.flush()
    return results
