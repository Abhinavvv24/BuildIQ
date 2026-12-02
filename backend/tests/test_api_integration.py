"""End-to-end API integration tests using FastAPI TestClient."""

from __future__ import annotations

from app.services.seed_service import ensure_demo_project


def test_full_end_to_end_api_workflow(client, db_session):
    ensure_demo_project(db_session, force=True)

    # 1. Health & Dashboard
    assert client.get("/api/health").status_code == 200
    dash = client.get("/api/dashboard").json()
    assert dash["kpis"]["total_projects"] >= 1
    assert dash["kpis"]["total_concrete_m3"] > 0

    # 2. Create project -> Add Slab -> Check Quantity & WHY? trace -> BOQ -> Cost -> Reports
    proj = client.post("/api/projects", json={
        "name": "API Integration Villa",
        "location": "Bengaluru",
        "num_floors": 2,
        "built_up_area_sqm": 180.0,
    }).json()
    pid = proj["id"]

    el = client.post(f"/api/projects/{pid}/elements", json={
        "name": "Ground Slab",
        "element_type": "slab",
        "count": 1,
        "length_m": 10.0,
        "width_m": 9.0,
        "thickness_m": 0.15,
        "concrete_grade": "M20",
        "include_formwork": True,
    }).json()
    assert len(el["quantities"]) == 2
    trace_id = el["quantities"][0]["trace_id"]
    trace = client.get(f"/api/traces/{trace_id}").json()
    assert trace["final_result"] == 13.5

    # 3. BOQ duplicate custom rejection
    boq1 = client.post(f"/api/projects/{pid}/boq/items", json={
        "category": "Other", "description": "Soil Testing", "quantity": 1, "unit": "ls", "rate": 15000,
    })
    assert boq1.status_code == 201
    boq_dup = client.post(f"/api/projects/{pid}/boq/items", json={
        "category": "Other", "description": "Soil Testing", "quantity": 1, "unit": "ls", "rate": 15000,
    })
    assert boq_dup.status_code == 409

    # 4. Cost config update & PDF/Excel download
    cost = client.put(f"/api/projects/{pid}/cost/config", json={"overhead_pct": 12.0, "tax_pct": 18.0}).json()
    assert cost["grand_total"] > cost["direct_subtotal"]

    pdf_res = client.post(f"/api/projects/{pid}/reports/pdf", json={"report_type": "project_estimate"}).json()
    dl_pdf = client.get(pdf_res["download_url"])
    assert dl_pdf.status_code == 200
    assert dl_pdf.content.startswith(b"%PDF-")

    xl_res = client.post(f"/api/projects/{pid}/reports/excel", json={"workbook_type": "cost_estimation"}).json()
    dl_xl = client.get(xl_res["download_url"])
    assert dl_xl.status_code == 200
    assert len(dl_xl.content) > 1000

    # 5. Project duplicate & archive
    dup = client.post(f"/api/projects/{pid}/duplicate").json()
    assert dup["id"] != pid
    arch = client.post(f"/api/projects/{dup['id']}/archive").json()
    assert arch["status"] == "archived"
