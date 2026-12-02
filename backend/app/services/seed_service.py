"""Seed Service: initializes global defaults and a realistic G+2 Residential Building demo project."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import BuildingElement, CostConfig, Project
from app.services.boq_engine import generate_project_boq
from app.services.carbon_engine import ensure_default_carbon_factors
from app.services.cost_engine import calculate_project_cost_summary
from app.services.material_engine import ensure_default_assumptions, recalculate_project_materials
from app.services.optimization_engine import run_material_optimization
from app.services.procurement_engine import adjust_stock, sync_project_procurement
from app.services.quantity_engine import recalculate_project_quantities
from app.services.rate_engine import ensure_default_rates
from app.services.scenario_engine import create_and_run_scenario
from app.services.validation_engine import run_project_validation


def ensure_demo_project(db: Session, force: bool = False) -> Project:
    """Ensure global defaults and the realistic G+2 Residential Villa demo project exist."""
    ensure_default_assumptions(db)
    ensure_default_rates(db)
    ensure_default_carbon_factors(db)

    existing = db.query(Project).filter(Project.code == "PRJ-G2-DEMO").first()
    if existing and not force:
        return existing

    if existing and force:
        db.delete(existing)
        db.flush()

    project = Project(
        name="Aarav Heights — G+2 Residential Building",
        code="PRJ-G2-DEMO",
        location="Pune, Maharashtra (Indicative Demo)",
        building_type="Residential Villa (G+2)",
        construction_type="RCC Framed Structure with Brick Infill Masonry",
        num_floors=3,
        built_up_area_sqm=396.0,
        plot_length_m=15.0,
        plot_width_m=12.0,
        typical_floor_height_m=3.1,
        description=(
            "Complete demonstration G+2 residential building project (12.0m × 11.0m footprint per floor = 132 m²/floor, "
            "396 m² total built-up area) illustrating full BuildIQ quantity takeoff, material conversion, WHY? traces, "
            "BOQ generation, rate analysis, validation, scenario comparison, procurement, carbon, and reporting."
        ),
        status="active",
        is_demo=True,
        assumptions_notes=(
            "All mix ratios, wastage percentages, composite rates, and embodied-carbon factors are indicative baseline "
            "values for demonstration. Verify structural design, BBS, and local market rates prior to tendering."
        ),
    )
    db.add(project)
    db.flush()

    db.add(
        CostConfig(
            project_id=project.id,
            overhead_pct=10.0,
            contingency_pct=5.0,
            tax_pct=18.0,
            profit_margin_pct=0.0,
            other_charges_flat=45000.0,
            other_charges_label="Soil Testing, Cube Testing & Site Mobilization",
            currency_code="INR",
            currency_symbol="₹",
        )
    )

    demo_elements = [
        # Foundations (includes trapezoidal footing + PCC + pit excavation)
        BuildingElement(
            project_id=project.id, name="Isolated Footings F1 (12 Nos)", element_type="isolated_footing",
            category="concrete", floor_level="Substructure", unit="m3", count=12,
            length_m=1.8, width_m=1.8, thickness_m=0.30, concrete_grade="M25", include_formwork=True,
            extra_params={"top_length_m": 0.6, "top_width_m": 0.6, "sloped_height_m": 0.25, "pcc_thickness_m": 0.10, "pcc_offset_m": 0.15, "pcc_grade": "M10", "excavation_depth_m": 1.6, "working_space_m": 0.30},
            notes="12 isolated pad+trapezoidal footings with 100mm PCC bed and 1.6m pit excavation.",
        ),
        # Columns across G, F1, F2
        BuildingElement(
            project_id=project.id, name="RCC Columns C1 (Ground to Roof)", element_type="column",
            category="concrete", floor_level="All Floors", unit="m3", count=36,
            length_m=0.30, width_m=0.45, height_or_depth_m=3.10, concrete_grade="M25", include_formwork=True,
            notes="12 columns × 3 floors = 36 column lifts of 300×450 mm.",
        ),
        # Beams
        BuildingElement(
            project_id=project.id, name="Plinth & Floor Beams B1 (Main Grid)", element_type="beam",
            category="concrete", floor_level="All Floors", unit="m3", count=4,
            length_m=64.0, width_m=0.23, height_or_depth_m=0.45, concrete_grade="M20", include_formwork=True,
            extra_params={"slab_thickness_deduction_m": 0.125},
            notes="Plinth + 3 floor beam grids (deducting 125mm slab overlap on upper levels).",
        ),
        # Slabs
        BuildingElement(
            project_id=project.id, name="Typical Floor & Roof Slabs (G, 1st, Terrace)", element_type="slab",
            category="concrete", floor_level="All Floors", unit="m3", count=3,
            length_m=12.0, width_m=11.0, thickness_m=0.125, openings_area_sqm=7.5, concrete_grade="M20", include_formwork=True,
            notes="3 suspended slabs (12m × 11m × 125mm) minus 7.5 m² staircase cutout per floor.",
        ),
        # Staircase
        BuildingElement(
            project_id=project.id, name="Dog-Legged RCC Staircase (3 Flights)", element_type="staircase",
            category="concrete", floor_level="All Floors", unit="m3", count=3,
            length_m=1.2, width_m=1.2, thickness_m=0.15, concrete_grade="M20", include_formwork=True,
            extra_params={"riser_m": 0.15, "tread_m": 0.25, "num_steps": 20, "stair_width_m": 1.2, "waist_thickness_m": 0.15, "landing_length_m": 2.5, "landing_width_m": 1.2, "landing_thickness_m": 0.15},
            notes="Geometric waist-slab + step prism + landing method for 3 floor flights.",
        ),
        # Explicit Reinforcement (BBS input — never derived from concrete volume!)
        BuildingElement(
            project_id=project.id, name="Structural Reinforcement Steel (Verified BBS)", element_type="reinforcement",
            category="reinforcement", floor_level="All Floors", unit="kg", count=1,
            extra_params={"explicit_weight_kg": 11850.0, "steel_grade": "Fe500"},
            notes="Supplied from structural engineer's Bar Bending Schedule (11,850 kg Fe500 TMT).",
        ),
        # Masonry
        BuildingElement(
            project_id=project.id, name="External 230mm Brick Masonry Walls", element_type="external_wall",
            category="masonry", floor_level="All Floors", unit="m3", count=3,
            length_m=46.0, height_or_depth_m=2.75, thickness_m=0.23, openings_area_sqm=24.0, mortar_ratio="1:6",
            extra_params={"masonry_unit": "brick"},
            notes="Perimeter external walls across 3 floors minus door/window openings (24 m²/floor).",
        ),
        BuildingElement(
            project_id=project.id, name="Internal 115mm Partition Brick Walls", element_type="internal_wall",
            category="masonry", floor_level="All Floors", unit="m3", count=3,
            length_m=38.0, height_or_depth_m=2.75, thickness_m=0.115, openings_area_sqm=14.0, mortar_ratio="1:4",
            extra_params={"masonry_unit": "brick"},
            notes="Internal room partitions across 3 floors minus door openings.",
        ),
        # Plastering
        BuildingElement(
            project_id=project.id, name="Internal Wall Cement Plaster (12mm)", element_type="internal_plaster",
            category="finishing", floor_level="All Floors", unit="m2", count=3,
            length_m=122.0, height_or_depth_m=2.75, openings_area_sqm=38.0, mortar_ratio="1:4",
            extra_params={"faces": 1, "plaster_thickness_mm": 12.0},
            notes="Internal masonry & soffit wall plastering after opening deductions.",
        ),
        BuildingElement(
            project_id=project.id, name="External Weatherproof Cement Plaster (18mm)", element_type="external_plaster",
            category="finishing", floor_level="All Floors", unit="m2", count=3,
            length_m=46.0, height_or_depth_m=3.10, openings_area_sqm=24.0, mortar_ratio="1:4",
            extra_params={"faces": 1, "plaster_thickness_mm": 18.0},
            notes="External facade plastering across 3 levels.",
        ),
        # Flooring & Tiling
        BuildingElement(
            project_id=project.id, name="Living & Bedroom Vitrified Flooring", element_type="flooring",
            category="finishing", floor_level="All Floors", unit="m2", count=3,
            length_m=11.0, width_m=9.5, openings_area_sqm=7.5,
            extra_params={"tile_length_mm": 600.0, "tile_width_mm": 600.0, "fixing_method": "adhesive", "skirting_perimeter_m": 42.0, "skirting_height_m": 0.10},
            notes="600×600 mm vitrified tiles with 100mm skirting.",
        ),
        BuildingElement(
            project_id=project.id, name="Bathroom & Kitchen Ceramic Wall Tiling", element_type="tiling",
            category="finishing", floor_level="All Floors", unit="m2", count=3,
            length_m=18.0, width_m=2.1, openings_area_sqm=3.0,
            extra_params={"tile_length_mm": 300.0, "tile_width_mm": 450.0, "fixing_method": "adhesive"},
            notes="Wet area dado wall tiling (2.1m height).",
        ),
        # Painting & Waterproofing
        BuildingElement(
            project_id=project.id, name="Interior & Exterior Emulsion Painting", element_type="painting",
            category="finishing", floor_level="All Floors", unit="m2", count=1,
            length_m=1.0, height_or_depth_m=1185.0, openings_area_sqm=0.0,
            extra_params={"faces": 1, "coats": 2, "primer_coats": 1},
            notes="Net plastered area (1,185 m²) receiving 1 coat primer + 2 coats emulsion.",
        ),
        BuildingElement(
            project_id=project.id, name="Terrace & Wet-Area Waterproofing", element_type="waterproofing",
            category="finishing", floor_level="Terrace & Toilets", unit="m2", count=1,
            length_m=12.0, width_m=13.5, openings_area_sqm=0.0,
            extra_params={"upturn_perimeter_m": 46.0, "upturn_height_m": 0.30, "skirting_perimeter_m": 46.0, "skirting_height_m": 0.30},
            notes="132 m² terrace + 30 m² wet areas + 300mm parapet upturn.",
        ),
    ]
    for el in demo_elements:
        db.add(el)
    db.flush()

    # Run full integrated pipeline
    recalculate_project_quantities(db, project.id)
    recalculate_project_materials(db, project.id)
    generate_project_boq(db, project.id)
    calculate_project_cost_summary(db, project.id, persist_trace=True)
    run_project_validation(db, project.id)
    adjust_stock(db, project.id, "cement", "Cement (50 kg bags)", 120.0, "bags", "Main Site Shed")
    adjust_stock(db, project.id, "bricks", "Modular Bricks", 4500.0, "nos", "North Plot Yard")
    sync_project_procurement(db, project.id)
    run_material_optimization(db, project.id)

    create_and_run_scenario(
        db,
        project.id,
        "Increase Slabs to 150 mm & Upgrade to M25",
        "Evaluates cost, concrete, cement, and embodied carbon impact of 150 mm slabs with M25 concrete.",
        [
            {"parameter_type": "slab_thickness_mm", "original_value": "125", "new_value": "150", "notes": "Thicker slab for acoustic & deflection stiffness"},
            {"parameter_type": "concrete_grade", "original_value": "M20", "new_value": "M25", "notes": "Higher durability grade"},
        ],
    )
    create_and_run_scenario(
        db,
        project.id,
        "Strict Wastage Control (2.5%) + 800mm Tiles",
        "Tests tighter material waste discipline and larger 800×800 mm vitrified tiles.",
        [
            {"parameter_type": "wastage_pct", "target_scope": "all", "original_value": "3-7%", "new_value": "2.5", "notes": "Target site wastage discipline"},
            {"parameter_type": "tile_size_mm", "original_value": "600", "new_value": "800", "notes": "Larger format flooring tiles"},
        ],
    )

    db.commit()
    db.refresh(project)
    return project
