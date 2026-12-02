"""Civil Engineering Quantity Calculation Engine with full WHY? traceability.

Supports distinct geometric methods per building element type rather than one generic formula.
Every calculation enforces unit consistency, validates dimensions, and records step-by-step traces.
"""

from __future__ import annotations

import math
from typing import Any
from sqlalchemy.orm import Session

from app.models import BuildingElement, CalculationTrace, QuantityCalculation
from app.services.trace_service import create_trace


ELEMENT_CATEGORY_MAP: dict[str, str] = {
    "slab": "concrete",
    "foundation": "concrete",
    "isolated_footing": "concrete",
    "raft_foundation": "concrete",
    "column": "concrete",
    "beam": "concrete",
    "staircase": "concrete",
    "concrete_wall": "concrete",
    "pcc_bed": "concrete",
    "excavation": "earthwork",
    "reinforcement": "reinforcement",
    "brick_masonry": "masonry",
    "block_masonry": "masonry",
    "internal_wall": "masonry",
    "external_wall": "masonry",
    "partition_wall": "masonry",
    "internal_plaster": "finishing",
    "external_plaster": "finishing",
    "flooring": "finishing",
    "tiling": "finishing",
    "painting": "finishing",
    "waterproofing": "finishing",
}


def validate_element_inputs(element: BuildingElement) -> None:
    """Validate element geometry before computing quantities."""
    if element.count is None or element.count <= 0:
        raise ValueError(f"Element '{element.name}': count must be greater than 0.")
    for attr in ("length_m", "width_m", "height_or_depth_m", "thickness_m", "openings_area_sqm"):
        val = getattr(element, attr) or 0.0
        if val < 0:
            raise ValueError(f"Element '{element.name}': {attr} cannot be negative.")


def _compute_element_outputs(el: BuildingElement) -> list[dict[str, Any]]:
    """Compute one or more quantity records (primary + associated formwork/pcc/excavation where applicable)."""
    validate_element_inputs(el)
    etype = el.element_type
    extra = el.extra_params or {}
    n = int(el.count)
    L = float(el.length_m or 0.0)
    W = float(el.width_m or 0.0)
    H = float(el.height_or_depth_m or 0.0)
    T = float(el.thickness_m or 0.0)
    O = float(el.openings_area_sqm or 0.0)
    results: list[dict[str, Any]] = []

    if etype == "slab":
        if L <= 0 or W <= 0 or T <= 0:
            raise ValueError(f"Slab '{el.name}' requires positive length_m, width_m, and thickness_m.")
        single_vol = L * W * T
        gross = single_vol * n
        ded = O * T * n
        net = max(0.0, gross - ded)
        results.append({
            "activity_type": "rcc",
            "description": f"RCC Slab ({el.concrete_grade}) - {el.name}",
            "gross_quantity": gross,
            "deduction_quantity": ded,
            "net_quantity": net,
            "unit": "m3",
            "formula": f"({L} × {W} × {T} × {n}) - ({O} × {T} × {n})",
            "method": "Rectangular Slab Volume Method (L × W × Thickness × Count minus cutout openings)",
            "inputs": {"length_m": L, "width_m": W, "thickness_m": T, "count": n, "openings_area_sqm": O, "concrete_grade": el.concrete_grade},
            "steps": [
                {"label": "Single slab gross volume", "expression": f"{L} × {W} × {T}", "value": single_vol, "unit": "m3"},
                {"label": "Total gross volume", "expression": f"{single_vol:.4f} × {n}", "value": gross, "unit": "m3"},
                {"label": "Cutout deduction volume", "expression": f"{O} × {T} × {n}", "value": ded, "unit": "m3"},
                {"label": "Net slab concrete volume", "expression": f"{gross:.4f} - {ded:.4f}", "value": net, "unit": "m3"},
            ],
            "assumptions": {"concrete_grade": el.concrete_grade, "openings_deducted": O > 0},
            "basis": "Standard geometric volume takeoff for horizontal RCC slab.",
        })
        if el.include_formwork:
            soffit = max(0.0, (L * W - O)) * n
            edge = 2.0 * (L + W) * T * n
            fw = soffit + edge
            results.append({
                "activity_type": "formwork",
                "description": f"Slab Shuttering & Edge Formwork - {el.name}",
                "gross_quantity": fw,
                "deduction_quantity": 0.0,
                "net_quantity": fw,
                "unit": "m2",
                "formula": f"(({L}×{W} - {O}) + 2×({L}+{W})×{T}) × {n}",
                "method": "Slab Soffit + Perimeter Edge Shuttering Area",
                "inputs": {"length_m": L, "width_m": W, "thickness_m": T, "openings_area_sqm": O, "count": n},
                "steps": [
                    {"label": "Net soffit area", "expression": f"({L} × {W} - {O}) × {n}", "value": soffit, "unit": "m2"},
                    {"label": "Perimeter edge shuttering", "expression": f"2 × ({L} + {W}) × {T} × {n}", "value": edge, "unit": "m2"},
                    {"label": "Total slab formwork", "expression": f"{soffit:.4f} + {edge:.4f}", "value": fw, "unit": "m2"},
                ],
                "assumptions": {"includes_edge_formwork": True},
                "basis": "Contact-surface area method for slab centering & shuttering.",
            })

    elif etype == "column":
        shape = str(extra.get("shape", "rectangular")).lower()
        if shape == "circular":
            dia = float(extra.get("diameter_m", W or L))
            if dia <= 0 or H <= 0:
                raise ValueError(f"Circular column '{el.name}' requires positive diameter_m and height_or_depth_m.")
            area = math.pi * (dia / 2.0) ** 2
            net = area * H * n
            results.append({
                "activity_type": "rcc",
                "description": f"RCC Circular Column ({el.concrete_grade}) - {el.name}",
                "gross_quantity": net,
                "deduction_quantity": 0.0,
                "net_quantity": net,
                "unit": "m3",
                "formula": f"π × ({dia}/2)² × {H} × {n}",
                "method": "Circular Column Cross-Section × Height × Count",
                "inputs": {"diameter_m": dia, "height_m": H, "count": n, "concrete_grade": el.concrete_grade},
                "steps": [
                    {"label": "Circular cross-sectional area", "expression": f"π × ({dia}/2)²", "value": area, "unit": "m2"},
                    {"label": "Total column concrete", "expression": f"{area:.4f} × {H} × {n}", "value": net, "unit": "m3"},
                ],
                "assumptions": {"shape": "circular", "concrete_grade": el.concrete_grade},
                "basis": "Cylindrical concrete volume calculation.",
            })
            if el.include_formwork:
                fw = math.pi * dia * H * n
                results.append({
                    "activity_type": "formwork",
                    "description": f"Circular Column Formwork - {el.name}",
                    "gross_quantity": fw,
                    "deduction_quantity": 0.0,
                    "net_quantity": fw,
                    "unit": "m2",
                    "formula": f"π × {dia} × {H} × {n}",
                    "method": "Cylindrical Lateral Surface Area",
                    "inputs": {"diameter_m": dia, "height_m": H, "count": n},
                    "steps": [{"label": "Lateral formwork area", "expression": f"π × {dia} × {H} × {n}", "value": fw, "unit": "m2"}],
                    "assumptions": {"shape": "circular"},
                    "basis": "Contact-surface formwork area.",
                })
        else:
            if L <= 0 or W <= 0 or H <= 0:
                raise ValueError(f"Column '{el.name}' requires positive length_m, width_m, and height_or_depth_m.")
            single = L * W * H
            net = single * n
            results.append({
                "activity_type": "rcc",
                "description": f"RCC Column ({el.concrete_grade}) - {el.name}",
                "gross_quantity": net,
                "deduction_quantity": 0.0,
                "net_quantity": net,
                "unit": "m3",
                "formula": f"{L} × {W} × {H} × {n}",
                "method": "Rectangular Prism Column Volume (L × W × H × Count)",
                "inputs": {"length_m": L, "width_m": W, "height_m": H, "count": n, "concrete_grade": el.concrete_grade},
                "steps": [
                    {"label": "Single column volume", "expression": f"{L} × {W} × {H}", "value": single, "unit": "m3"},
                    {"label": "Total column volume", "expression": f"{single:.4f} × {n}", "value": net, "unit": "m3"},
                ],
                "assumptions": {"shape": "rectangular", "concrete_grade": el.concrete_grade},
                "basis": "Standard vertical RCC column prism takeoff.",
            })
            if el.include_formwork:
                fw = 2.0 * (L + W) * H * n
                results.append({
                    "activity_type": "formwork",
                    "description": f"Column Formwork - {el.name}",
                    "gross_quantity": fw,
                    "deduction_quantity": 0.0,
                    "net_quantity": fw,
                    "unit": "m2",
                    "formula": f"2 × ({L} + {W}) × {H} × {n}",
                    "method": "Column 4-Face Perimeter Formwork",
                    "inputs": {"length_m": L, "width_m": W, "height_m": H, "count": n},
                    "steps": [{"label": "4-face shuttering area", "expression": f"2 × ({L} + {W}) × {H} × {n}", "value": fw, "unit": "m2"}],
                    "assumptions": {"faces": 4},
                    "basis": "Perimeter × height contact shuttering.",
                })

    elif etype == "beam":
        if L <= 0 or W <= 0 or H <= 0:
            raise ValueError(f"Beam '{el.name}' requires positive length_m, width_m, and height_or_depth_m (depth).")
        slab_ded = float(extra.get("slab_thickness_deduction_m", 0.0))
        eff_depth = max(0.0, H - slab_ded)
        single = L * W * eff_depth
        net = single * n
        results.append({
            "activity_type": "rcc",
            "description": f"RCC Beam ({el.concrete_grade}) - {el.name}",
            "gross_quantity": L * W * H * n,
            "deduction_quantity": L * W * slab_ded * n,
            "net_quantity": net,
            "unit": "m3",
            "formula": f"{L} × {W} × ({H} - {slab_ded}) × {n}",
            "method": "Beam Cross-Section (with optional slab overlap deduction) × Length × Count",
            "inputs": {"length_m": L, "width_m": W, "depth_m": H, "slab_deduction_m": slab_ded, "count": n, "concrete_grade": el.concrete_grade},
            "steps": [
                {"label": "Effective beam depth", "expression": f"{H} - {slab_ded}", "value": eff_depth, "unit": "m"},
                {"label": "Single beam net volume", "expression": f"{L} × {W} × {eff_depth:.4f}", "value": single, "unit": "m3"},
                {"label": "Total beam concrete", "expression": f"{single:.4f} × {n}", "value": net, "unit": "m3"},
            ],
            "assumptions": {"slab_overlap_deducted_m": slab_ded, "concrete_grade": el.concrete_grade},
            "basis": "Beam volume excluding any overlapping slab thickness if already measured in slab.",
        })
        if el.include_formwork:
            fw = (W + 2.0 * eff_depth) * L * n
            results.append({
                "activity_type": "formwork",
                "description": f"Beam Soffit & Sides Formwork - {el.name}",
                "gross_quantity": fw,
                "deduction_quantity": 0.0,
                "net_quantity": fw,
                "unit": "m2",
                "formula": f"({W} + 2 × {eff_depth:.4f}) × {L} × {n}",
                "method": "Beam Soffit + Two Vertical Sides Contact Area",
                "inputs": {"length_m": L, "width_m": W, "effective_depth_m": eff_depth, "count": n},
                "steps": [{"label": "Beam formwork area", "expression": f"({W} + 2 × {eff_depth:.4f}) × {L} × {n}", "value": fw, "unit": "m2"}],
                "assumptions": {"sides": 2, "soffit": 1},
                "basis": "Standard beam shuttering contact surface.",
            })

    elif etype in ("foundation", "isolated_footing", "raft_foundation"):
        depth = T if T > 0 else H
        if L <= 0 or W <= 0 or depth <= 0:
            raise ValueError(f"Foundation '{el.name}' requires positive length_m, width_m, and thickness_m/height_or_depth_m.")
        top_L = float(extra.get("top_length_m", 0.0))
        top_W = float(extra.get("top_width_m", 0.0))
        slope_H = float(extra.get("sloped_height_m", 0.0))
        edge_beam_vol = float(extra.get("edge_beam_volume_m3", 0.0))

        base_vol = L * W * depth
        slope_vol = 0.0
        steps = [{"label": "Base pad volume", "expression": f"{L} × {W} × {depth}", "value": base_vol, "unit": "m3"}]
        if etype == "isolated_footing" and top_L > 0 and top_W > 0 and slope_H > 0:
            a1 = L * W
            a2 = top_L * top_W
            slope_vol = (slope_H / 3.0) * (a1 + a2 + math.sqrt(a1 * a2))
            steps.append({
                "label": "Trapezoidal sloped frustum (prismoidal)",
                "expression": f"({slope_H}/3) × ({a1:.3f} + {a2:.3f} + √({a1:.3f}×{a2:.3f}))",
                "value": slope_vol,
                "unit": "m3",
            })
        if edge_beam_vol > 0:
            steps.append({"label": "Thickened edge/grade beam volume", "expression": f"{edge_beam_vol}", "value": edge_beam_vol, "unit": "m3"})

        single = base_vol + slope_vol + edge_beam_vol
        net = single * n
        steps.append({"label": "Total foundation concrete", "expression": f"{single:.4f} × {n}", "value": net, "unit": "m3"})

        results.append({
            "activity_type": "rcc",
            "description": f"RCC {etype.replace('_', ' ').title()} ({el.concrete_grade}) - {el.name}",
            "gross_quantity": net,
            "deduction_quantity": 0.0,
            "net_quantity": net,
            "unit": "m3",
            "formula": f"({L}×{W}×{depth} + {slope_vol:.4f} + {edge_beam_vol:.4f}) × {n}",
            "method": "Pad + Trapezoidal Frustum (if sloped) / Raft Prism Takeoff",
            "inputs": {"length_m": L, "width_m": W, "pad_thickness_m": depth, "top_length_m": top_L, "top_width_m": top_W, "sloped_height_m": slope_H, "count": n},
            "steps": steps,
            "assumptions": {"concrete_grade": el.concrete_grade, "trapezoidal_frustum_used": slope_vol > 0},
            "basis": "Standard geometric pad and frustum volume calculation.",
        })
        if el.include_formwork:
            fw = 2.0 * (L + W) * depth * n
            results.append({
                "activity_type": "formwork",
                "description": f"Foundation Side Formwork - {el.name}",
                "gross_quantity": fw,
                "deduction_quantity": 0.0,
                "net_quantity": fw,
                "unit": "m2",
                "formula": f"2 × ({L} + {W}) × {depth} × {n}",
                "method": "Foundation Vertical Edge Shuttering",
                "inputs": {"length_m": L, "width_m": W, "depth_m": depth, "count": n},
                "steps": [{"label": "Vertical edge formwork", "expression": f"2 × ({L} + {W}) × {depth} × {n}", "value": fw, "unit": "m2"}],
                "assumptions": {"vertical_pad_sides_only": True},
                "basis": "Perimeter side shuttering for foundation pad.",
            })
        # Optional PCC & Excavation if configured in extra_params
        pcc_t = float(extra.get("pcc_thickness_m", 0.0))
        pcc_off = float(extra.get("pcc_offset_m", 0.1))
        if pcc_t > 0:
            pcc_L = L + 2.0 * pcc_off
            pcc_W = W + 2.0 * pcc_off
            pcc_vol = pcc_L * pcc_W * pcc_t * n
            results.append({
                "activity_type": "pcc",
                "description": f"PCC Levelling Bed under {el.name}",
                "gross_quantity": pcc_vol,
                "deduction_quantity": 0.0,
                "net_quantity": pcc_vol,
                "unit": "m3",
                "formula": f"({L} + 2×{pcc_off}) × ({W} + 2×{pcc_off}) × {pcc_t} × {n}",
                "method": "Footprint with Offset × PCC Thickness × Count",
                "inputs": {"length_m": L, "width_m": W, "offset_m": pcc_off, "pcc_thickness_m": pcc_t, "count": n},
                "steps": [{"label": "PCC volume", "expression": f"{pcc_L:.3f} × {pcc_W:.3f} × {pcc_t} × {n}", "value": pcc_vol, "unit": "m3"}],
                "assumptions": {"pcc_grade": str(extra.get("pcc_grade", "M10")), "offset_each_side_m": pcc_off},
                "basis": "Plain cement concrete bedding beneath foundation.",
            })
        exc_d = float(extra.get("excavation_depth_m", 0.0))
        exc_ws = float(extra.get("working_space_m", 0.3))
        if exc_d > 0:
            exc_L = L + 2.0 * exc_ws
            exc_W = W + 2.0 * exc_ws
            exc_vol = exc_L * exc_W * exc_d * n
            results.append({
                "activity_type": "excavation",
                "description": f"Foundation Pit Excavation for {el.name}",
                "gross_quantity": exc_vol,
                "deduction_quantity": 0.0,
                "net_quantity": exc_vol,
                "unit": "m3",
                "formula": f"({L} + 2×{exc_ws}) × ({W} + 2×{exc_ws}) × {exc_d} × {n}",
                "method": "Pit Footprint with Working Space × Excavation Depth × Count",
                "inputs": {"length_m": L, "width_m": W, "working_space_m": exc_ws, "excavation_depth_m": exc_d, "count": n},
                "steps": [{"label": "Excavation volume", "expression": f"{exc_L:.3f} × {exc_W:.3f} × {exc_d} × {n}", "value": exc_vol, "unit": "m3"}],
                "assumptions": {"working_space_each_side_m": exc_ws, "vertical_pit_sides": True},
                "basis": "Rectangular pit excavation with working clearance.",
            })

    elif etype == "staircase":
        riser = float(extra.get("riser_m", 0.15))
        tread = float(extra.get("tread_m", 0.25))
        num_steps = int(extra.get("num_steps", 10))
        stair_w = W if W > 0 else float(extra.get("stair_width_m", 1.2))
        waist_t = T if T > 0 else float(extra.get("waist_thickness_m", 0.15))
        land_l = float(extra.get("landing_length_m", L if L > 0 else 1.2))
        land_w = float(extra.get("landing_width_m", stair_w))
        land_t = float(extra.get("landing_thickness_m", waist_t))
        if riser <= 0 or tread <= 0 or num_steps <= 0 or stair_w <= 0 or waist_t <= 0:
            raise ValueError(f"Staircase '{el.name}' requires positive riser, tread, num_steps, width, and waist thickness.")
        inclined_len = num_steps * math.sqrt(riser ** 2 + tread ** 2)
        waist_vol = inclined_len * stair_w * waist_t
        steps_vol = num_steps * (0.5 * riser * tread) * stair_w
        landing_vol = land_l * land_w * land_t
        single = waist_vol + steps_vol + landing_vol
        net = single * n
        results.append({
            "activity_type": "rcc",
            "description": f"RCC Staircase ({el.concrete_grade}) - {el.name}",
            "gross_quantity": net,
            "deduction_quantity": 0.0,
            "net_quantity": net,
            "unit": "m3",
            "formula": f"(({inclined_len:.3f}×{stair_w}×{waist_t}) + ({num_steps}×0.5×{riser}×{tread}×{stair_w}) + ({land_l}×{land_w}×{land_t})) × {n}",
            "method": "Geometric Waist-Slab + Triangular Step Prisms + Rectangular Landing Method",
            "inputs": {
                "riser_m": riser, "tread_m": tread, "num_steps": num_steps,
                "stair_width_m": stair_w, "waist_thickness_m": waist_t,
                "landing_length_m": land_l, "landing_width_m": land_w, "landing_thickness_m": land_t,
                "count": n, "concrete_grade": el.concrete_grade,
            },
            "steps": [
                {"label": "Inclined flight length", "expression": f"{num_steps} × √({riser}² + {tread}²)", "value": inclined_len, "unit": "m"},
                {"label": "Waist slab concrete", "expression": f"{inclined_len:.4f} × {stair_w} × {waist_t}", "value": waist_vol, "unit": "m3"},
                {"label": "Triangular step prisms", "expression": f"{num_steps} × 0.5 × {riser} × {tread} × {stair_w}", "value": steps_vol, "unit": "m3"},
                {"label": "Landing slab concrete", "expression": f"{land_l} × {land_w} × {land_t}", "value": landing_vol, "unit": "m3"},
                {"label": "Total staircase concrete", "expression": f"{single:.4f} × {n}", "value": net, "unit": "m3"},
            ],
            "assumptions": {
                "geometric_model": "Waist-slab with triangular steps and rectangular landing",
                "concrete_grade": el.concrete_grade,
            },
            "basis": "Configurable geometric staircase takeoff; verify flight/landing continuity against structural drawings.",
        })
        if el.include_formwork:
            soffit = (inclined_len * stair_w + land_l * land_w) * n
            risers_fw = (num_steps * riser * stair_w) * n
            sides_fw = 2.0 * (inclined_len * waist_t + land_l * land_t) * n
            fw = soffit + risers_fw + sides_fw
            results.append({
                "activity_type": "formwork",
                "description": f"Staircase Soffit, Risers & Side Formwork - {el.name}",
                "gross_quantity": fw,
                "deduction_quantity": 0.0,
                "net_quantity": fw,
                "unit": "m2",
                "formula": f"Soffit({soffit:.2f}) + Risers({risers_fw:.2f}) + Sides({sides_fw:.2f})",
                "method": "Staircase Soffit + Riser Boards + Stringer Side Shuttering",
                "inputs": {"inclined_length_m": round(inclined_len, 3), "stair_width_m": stair_w, "num_steps": num_steps, "count": n},
                "steps": [
                    {"label": "Flight + landing soffit", "expression": f"({inclined_len:.3f}×{stair_w} + {land_l}×{land_w}) × {n}", "value": soffit, "unit": "m2"},
                    {"label": "Step riser shuttering", "expression": f"{num_steps} × {riser} × {stair_w} × {n}", "value": risers_fw, "unit": "m2"},
                    {"label": "Side stringer shuttering", "expression": f"2 × ({inclined_len:.3f}×{waist_t} + {land_l}×{land_t}) × {n}", "value": sides_fw, "unit": "m2"},
                    {"label": "Total staircase formwork", "expression": f"{soffit:.2f} + {risers_fw:.2f} + {sides_fw:.2f}", "value": fw, "unit": "m2"},
                ],
                "assumptions": {"includes_riser_planks": True},
                "basis": "Standard staircase shuttering contact surface calculation.",
            })

    elif etype == "concrete_wall":
        if L <= 0 or H <= 0 or T <= 0:
            raise ValueError(f"Concrete wall '{el.name}' requires positive length_m, height_or_depth_m, and thickness_m.")
        gross_area = L * H
        net_area = max(0.0, gross_area - O)
        net_vol = net_area * T * n
        results.append({
            "activity_type": "rcc",
            "description": f"RCC Wall ({el.concrete_grade}) - {el.name}",
            "gross_quantity": gross_area * T * n,
            "deduction_quantity": O * T * n,
            "net_quantity": net_vol,
            "unit": "m3",
            "formula": f"(({L} × {H}) - {O}) × {T} × {n}",
            "method": "Net Wall Elevation Area × Wall Thickness × Count",
            "inputs": {"length_m": L, "height_m": H, "thickness_m": T, "openings_area_sqm": O, "count": n},
            "steps": [
                {"label": "Gross elevation area", "expression": f"{L} × {H}", "value": gross_area, "unit": "m2"},
                {"label": "Net wall area", "expression": f"{gross_area:.3f} - {O}", "value": net_area, "unit": "m2"},
                {"label": "Net concrete volume", "expression": f"{net_area:.3f} × {T} × {n}", "value": net_vol, "unit": "m3"},
            ],
            "assumptions": {"concrete_grade": el.concrete_grade},
            "basis": "Vertical RCC wall volume minus openings.",
        })
        if el.include_formwork:
            fw = 2.0 * net_area * n
            results.append({
                "activity_type": "formwork",
                "description": f"RCC Wall 2-Face Formwork - {el.name}",
                "gross_quantity": fw,
                "deduction_quantity": 0.0,
                "net_quantity": fw,
                "unit": "m2",
                "formula": f"2 × {net_area:.3f} × {n}",
                "method": "Two-Face Wall Formwork",
                "inputs": {"net_area_sqm": net_area, "count": n},
                "steps": [{"label": "Two-face formwork", "expression": f"2 × {net_area:.3f} × {n}", "value": fw, "unit": "m2"}],
                "assumptions": {"faces": 2},
                "basis": "Both vertical faces shuttered.",
            })

    elif etype == "pcc_bed":
        depth = T if T > 0 else H
        if L <= 0 or W <= 0 or depth <= 0:
            raise ValueError(f"PCC Bed '{el.name}' requires positive length_m, width_m, and thickness_m.")
        net = L * W * depth * n
        results.append({
            "activity_type": "pcc",
            "description": f"PCC Bed ({el.concrete_grade or 'M10'}) - {el.name}",
            "gross_quantity": net,
            "deduction_quantity": 0.0,
            "net_quantity": net,
            "unit": "m3",
            "formula": f"{L} × {W} × {depth} × {n}",
            "method": "Rectangular PCC Volume",
            "inputs": {"length_m": L, "width_m": W, "thickness_m": depth, "count": n, "concrete_grade": el.concrete_grade},
            "steps": [{"label": "PCC volume", "expression": f"{L} × {W} × {depth} × {n}", "value": net, "unit": "m3"}],
            "assumptions": {"concrete_grade": el.concrete_grade or "M10"},
            "basis": "Plain cement concrete bedding volume.",
        })

    elif etype == "excavation":
        depth = H if H > 0 else T
        if L <= 0 or W <= 0 or depth <= 0:
            raise ValueError(f"Excavation '{el.name}' requires positive length_m, width_m, and height_or_depth_m.")
        net = L * W * depth * n
        results.append({
            "activity_type": "excavation",
            "description": f"Earthwork Excavation - {el.name}",
            "gross_quantity": net,
            "deduction_quantity": 0.0,
            "net_quantity": net,
            "unit": "m3",
            "formula": f"{L} × {W} × {depth} × {n}",
            "method": "Rectangular Excavation Volume (L × W × Depth × Count)",
            "inputs": {"length_m": L, "width_m": W, "depth_m": depth, "count": n},
            "steps": [{"label": "Excavated volume", "expression": f"{L} × {W} × {depth} × {n}", "value": net, "unit": "m3"}],
            "assumptions": {"vertical_sides": True, "soil_bulking_not_applied_to_bank_volume": True},
            "basis": "Net bank-measure earthwork volume.",
        })

    elif etype == "reinforcement":
        # Explicit reinforcement takeoff only — never derived from concrete volume percentages!
        explicit_kg = float(extra.get("explicit_weight_kg", 0.0))
        bar_dia = float(extra.get("bar_diameter_mm", 0.0))
        bar_len = float(extra.get("bar_length_m", L))
        if explicit_kg > 0:
            net_kg = explicit_kg * n
            formula = f"{explicit_kg} kg × {n}"
            steps = [{"label": "Total reinforcement mass", "expression": formula, "value": net_kg, "unit": "kg"}]
            inputs = {"explicit_weight_kg": explicit_kg, "count": n}
            method = "User-Supplied Bar Bending Schedule (BBS) Mass"
        elif bar_dia > 0 and bar_len > 0:
            unit_wt = (bar_dia ** 2) / 162.0
            single_kg = bar_len * unit_wt
            net_kg = single_kg * n
            formula = f"({bar_dia}² / 162) × {bar_len} × {n}"
            steps = [
                {"label": "Unit weight per metre (d²/162)", "expression": f"{bar_dia}² / 162", "value": unit_wt, "unit": "kg/m"},
                {"label": "Single bar weight", "expression": f"{unit_wt:.4f} × {bar_len}", "value": single_kg, "unit": "kg"},
                {"label": "Total reinforcement mass", "expression": f"{single_kg:.4f} × {n}", "value": net_kg, "unit": "kg"},
            ]
            inputs = {"bar_diameter_mm": bar_dia, "bar_length_m": bar_len, "count": n}
            method = "Bar Bending Length × Standard Steel Unit Weight (d²/162 kg/m)"
        else:
            raise ValueError(
                f"Reinforcement '{el.name}' requires explicit_weight_kg or (bar_diameter_mm and bar_length_m). "
                "BuildIQ does not invent steel tonnage from concrete volume."
            )
        results.append({
            "activity_type": "reinforcement",
            "description": f"Reinforcement Steel ({extra.get('steel_grade', 'Fe500')}) - {el.name}",
            "gross_quantity": net_kg,
            "deduction_quantity": 0.0,
            "net_quantity": net_kg,
            "unit": "kg",
            "formula": formula,
            "method": method,
            "inputs": inputs,
            "steps": steps,
            "assumptions": {"steel_grade": extra.get("steel_grade", "Fe500"), "source": "Explicit BBS / Bar Input"},
            "basis": "Explicit reinforcement bar input (independent of concrete volume).",
        })

    elif etype in ("brick_masonry", "block_masonry", "internal_wall", "external_wall", "partition_wall"):
        if L <= 0 or H <= 0 or T <= 0:
            raise ValueError(f"Masonry '{el.name}' requires positive length_m, height_or_depth_m, and thickness_m.")
        gross_area = L * H
        net_area = max(0.0, gross_area - O)
        gross_vol = gross_area * T * n
        ded_vol = O * T * n
        net_vol = net_area * T * n
        masonry_kind = str(extra.get("masonry_unit", "block" if etype == "block_masonry" else "brick")).lower()
        results.append({
            "activity_type": "masonry",
            "description": f"{masonry_kind.title()} Masonry ({el.mortar_ratio}) - {el.name}",
            "gross_quantity": gross_vol,
            "deduction_quantity": ded_vol,
            "net_quantity": net_vol,
            "unit": "m3",
            "formula": f"(({L} × {H}) - {O}) × {T} × {n}",
            "method": "Net Wall Elevation Area × Wall Thickness × Count",
            "inputs": {"length_m": L, "height_m": H, "thickness_m": T, "openings_area_sqm": O, "count": n, "mortar_ratio": el.mortar_ratio, "masonry_unit": masonry_kind},
            "steps": [
                {"label": "Gross wall area", "expression": f"{L} × {H}", "value": gross_area, "unit": "m2"},
                {"label": "Net wall area after openings", "expression": f"{gross_area:.3f} - {O}", "value": net_area, "unit": "m2"},
                {"label": "Net masonry volume", "expression": f"{net_area:.3f} × {T} × {n}", "value": net_vol, "unit": "m3"},
            ],
            "assumptions": {"masonry_unit": masonry_kind, "mortar_ratio": el.mortar_ratio},
            "basis": "Net masonry volume after deducting door/window openings.",
        })

    elif etype in ("internal_plaster", "external_plaster", "painting"):
        if L <= 0 or H <= 0:
            raise ValueError(f"{etype.replace('_', ' ').title()} '{el.name}' requires positive length_m and height_or_depth_m.")
        faces = int(extra.get("faces", 1))
        gross = L * H * faces * n
        ded = O * faces * n
        net = max(0.0, gross - ded)
        act = "painting" if etype == "painting" else "plaster"
        plaster_t_mm = float(extra.get("plaster_thickness_mm", 12.0 if etype == "internal_plaster" else 18.0))
        coats = int(extra.get("coats", 2))
        results.append({
            "activity_type": act,
            "description": f"{etype.replace('_', ' ').title()} - {el.name}",
            "gross_quantity": gross,
            "deduction_quantity": ded,
            "net_quantity": net,
            "unit": "m2",
            "formula": f"(({L} × {H}) - {O}) × {faces} × {n}",
            "method": "Wall Surface Area × Selected Faces × Count minus Opening Deductions",
            "inputs": {"length_m": L, "height_m": H, "faces": faces, "openings_area_sqm": O, "count": n, "plaster_thickness_mm": plaster_t_mm, "coats": coats},
            "steps": [
                {"label": "Gross surface area", "expression": f"{L} × {H} × {faces} × {n}", "value": gross, "unit": "m2"},
                {"label": "Opening deductions", "expression": f"{O} × {faces} × {n}", "value": ded, "unit": "m2"},
                {"label": "Net surface area", "expression": f"{gross:.3f} - {ded:.3f}", "value": net, "unit": "m2"},
            ],
            "assumptions": (
                {"faces": faces, "coats": coats, "primer_coats": int(extra.get("primer_coats", 1))}
                if act == "painting"
                else {"faces": faces, "plaster_thickness_mm": plaster_t_mm, "mortar_ratio": el.mortar_ratio or "1:4"}
            ),
            "basis": "Net surface area calculation with explicit face count and opening deductions.",
        })

    elif etype in ("flooring", "tiling", "waterproofing"):
        if L <= 0 or W <= 0:
            raise ValueError(f"{etype.title()} '{el.name}' requires positive length_m and width_m.")
        base_area = max(0.0, (L * W - O)) * n
        skirting_len = float(extra.get("skirting_perimeter_m", 0.0))
        skirting_h = float(extra.get("skirting_height_m", 0.0))
        extra_area = skirting_len * skirting_h * n
        net = base_area + extra_area
        steps = [
            {"label": "Net horizontal area", "expression": f"({L} × {W} - {O}) × {n}", "value": base_area, "unit": "m2"},
        ]
        if extra_area > 0:
            steps.append({
                "label": "Skirting / upturn area",
                "expression": f"{skirting_len} × {skirting_h} × {n}",
                "value": extra_area,
                "unit": "m2",
            })
        steps.append({"label": f"Total {etype} area", "expression": f"{base_area:.3f} + {extra_area:.3f}", "value": net, "unit": "m2"})
        results.append({
            "activity_type": etype,
            "description": f"{etype.title()} - {el.name}",
            "gross_quantity": (L * W * n) + extra_area,
            "deduction_quantity": O * n,
            "net_quantity": net,
            "unit": "m2",
            "formula": f"(({L} × {W} - {O}) + ({skirting_len} × {skirting_h})) × {n}",
            "method": "Net Plan Area + Skirting/Upturn Surface Area",
            "inputs": {"length_m": L, "width_m": W, "openings_area_sqm": O, "skirting_perimeter_m": skirting_len, "skirting_height_m": skirting_h, "count": n},
            "steps": steps,
            "assumptions": {
                "tile_length_mm": float(extra.get("tile_length_mm", 600.0)),
                "tile_width_mm": float(extra.get("tile_width_mm", 600.0)),
                "bed_thickness_mm": float(extra.get("bed_thickness_mm", 20.0)),
            },
            "basis": "Horizontal area minus cutouts plus skirting/upturn where specified.",
        })
    else:
        raise ValueError(f"Unsupported element_type '{etype}'.")

    return results


def recalculate_element_quantities(db: Session, element: BuildingElement) -> list[QuantityCalculation]:
    """Recalculate and persist quantity records + WHY? traces for a single building element."""
    # Remove previous quantity calculations & traces for this element
    old_calcs = db.query(QuantityCalculation).filter(QuantityCalculation.element_id == element.id).all()
    old_trace_ids = [c.trace_id for c in old_calcs if c.trace_id]
    for oc in old_calcs:
        db.delete(oc)
    if old_trace_ids:
        db.query(CalculationTrace).filter(CalculationTrace.id.in_(old_trace_ids)).delete(synchronize_session=False)
    db.flush()

    computed = _compute_element_outputs(element)
    created: list[QuantityCalculation] = []
    for item in computed:
        qcalc = QuantityCalculation(
            project_id=element.project_id,
            element_id=element.id,
            activity_type=item["activity_type"],
            description=item["description"],
            gross_quantity=round(item["gross_quantity"], 4),
            deduction_quantity=round(item["deduction_quantity"], 4),
            net_quantity=round(item["net_quantity"], 4),
            unit=item["unit"],
            formula_used=item["formula"],
        )
        db.add(qcalc)
        db.flush()

        trace = create_trace(
            db,
            project_id=element.project_id,
            entity_type="quantity",
            entity_id=qcalc.id,
            title=item["description"],
            inputs=item["inputs"],
            formula=item["formula"],
            calculation_method=item["method"],
            steps=item["steps"],
            final_result=item["net_quantity"],
            unit=item["unit"],
            assumptions=item["assumptions"],
            reference_basis=item["basis"],
        )
        qcalc.trace_id = trace.id
        db.flush()
        created.append(qcalc)
    return created


def recalculate_project_quantities(db: Session, project_id: int) -> list[QuantityCalculation]:
    """Recalculate quantities for every building element in a project."""
    elements = db.query(BuildingElement).filter(BuildingElement.project_id == project_id).order_by(BuildingElement.id).all()
    all_calcs: list[QuantityCalculation] = []
    for el in elements:
        all_calcs.extend(recalculate_element_quantities(db, el))
    return all_calcs
