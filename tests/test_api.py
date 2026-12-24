"""Automated tests for the CYBER ECHO FastAPI backend."""

from __future__ import annotations

import asyncio
import io
from pathlib import Path
from typing import Any

import httpx
import pytest

from backend.main import create_app


class SyncASGIClient:
    """Synchronous test wrapper around httpx.AsyncClient + ASGITransport."""

    def __init__(self, app: Any) -> None:
        self._app = app

    def _request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        async def _run() -> httpx.Response:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self._app),
                base_url="http://testserver",
            ) as client:
                return await client.request(method, url, **kwargs)

        return asyncio.run(_run())

    def get(self, url: str, **kwargs: Any) -> httpx.Response:
        return self._request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> httpx.Response:
        return self._request("POST", url, **kwargs)

    def patch(self, url: str, **kwargs: Any) -> httpx.Response:
        return self._request("PATCH", url, **kwargs)


@pytest.fixture()
def api_client(tmp_path: Path) -> SyncASGIClient:
    db_path = tmp_path / "api_test.db"
    model_path = tmp_path / "api_test_iforest.joblib"
    app = create_app(db_path=db_path, model_path=model_path)
    return SyncASGIClient(app)


def test_health_and_empty_overview(api_client: SyncASGIClient) -> None:
    resp = api_client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

    ov = api_client.get("/api/overview")
    assert ov.status_code == 200
    assert ov.json()["kpis"]["events_processed"] == 0


def test_demo_pipeline_and_all_endpoints(api_client: SyncASGIClient) -> None:
    # 1. Run demo pipeline
    demo = api_client.post("/api/pipeline/demo", json={"contamination": 0.05, "freeze_baseline": True})
    assert demo.status_code == 200
    demo_data = demo.json()
    assert demo_data["events_processed"] > 100
    assert demo_data["dataset_source"] == "synthetic"
    assert demo_data["alerts_generated"] >= 1

    # 2. Overview & dataset summary
    ov = api_client.get("/api/overview?dataset_source=synthetic")
    assert ov.status_code == 200
    ov_data = ov.json()
    assert ov_data["kpis"]["events_processed"] == demo_data["events_processed"]
    assert "synthetic" in ov_data["dataset_breakdown"]

    # 3. Profiles
    profs = api_client.get("/api/profiles?dataset_source=synthetic")
    assert profs.status_code == 200
    prof_list = profs.json()
    assert len(prof_list) >= 3
    first_uid = prof_list[0]["user_id"]

    prof_detail = api_client.get(f"/api/profiles/{first_uid}?dataset_source=synthetic")
    assert prof_detail.status_code == 200
    assert len(prof_detail.json()["hour_distribution"]) == 24

    missing_prof = api_client.get("/api/profiles/nonexistent.user")
    assert missing_prof.status_code == 404

    # 4. Paginated events & filters
    filters = api_client.get("/api/events/filters?dataset_source=synthetic")
    assert filters.status_code == 200
    assert len(filters.json()["users"]) >= 3

    ev_page = api_client.get("/api/events?dataset_source=synthetic&classification=anomalous&page=1&page_size=10")
    assert ev_page.status_code == 200
    ev_data = ev_page.json()
    assert len(ev_data["items"]) <= 10
    assert ev_data["anomalous_count"] >= 1

    # 5. Graph
    graph = api_client.get("/api/graph?dataset_source=synthetic&scope=anomalous")
    assert graph.status_code == 200
    g_data = graph.json()
    assert g_data["stats"]["total_nodes"] > 0
    assert len(g_data["nodes"]) == g_data["stats"]["total_nodes"]
    assert len(g_data["edges"]) == g_data["stats"]["total_edges"]

    # 6. Alerts & status update
    alerts = api_client.get("/api/alerts?dataset_source=synthetic")
    assert alerts.status_code == 200
    alert_list = alerts.json()
    assert len(alert_list) >= 1
    aid = alert_list[0]["alert_id"]

    bad_patch = api_client.patch(f"/api/alerts/{aid}/status", json={"status": "InvalidStatus", "notes": "test"})
    assert bad_patch.status_code == 422

    good_patch = api_client.patch(
        f"/api/alerts/{aid}/status",
        json={"status": "Under investigation", "notes": "Triaged via API test"},
    )
    assert good_patch.status_code == 200
    assert good_patch.json()["alert"]["status"] == "Under investigation"
    assert len(good_patch.json()["history"]) >= 2


def test_lanl_upload_separation_and_db_clear(api_client: SyncASGIClient) -> None:
    # Seed synthetic demo first
    demo = api_client.post("/api/pipeline/demo", json={"contamination": 0.05, "freeze_baseline": True})
    assert demo.status_code == 200

    # Upload a LANL-formatted CSV
    rows = [
        "time,src_user,dst_user,src_computer,dst_computer,auth_type,logon_type,auth_orientation,success_failure"
    ]
    for i in range(25):
        hour_offset = 9 * 3600 + i * 180
        rows.append(f"{hour_offset},U101@DOM1,U101@DOM1,C101,C200,Kerberos,Network,LogOn,Success")
    # Add an unusual off-hours LANL event
    rows.append("86500,U101@DOM1,U101@DOM1,C999,C500,NTLM,Interactive,LogOn,Failure")
    lanl_csv = "\n".join(rows).encode("utf-8")

    upload = api_client.post(
        "/api/pipeline/upload",
        files={"file": ("lanl_auth_sample.csv", io.BytesIO(lanl_csv), "text/csv")},
        data={"mode": "learn_and_evaluate", "contamination": "0.05", "freeze_baseline": "true"},
    )
    assert upload.status_code == 200
    up_data = upload.json()
    assert up_data["dataset_source"] == "lanl"
    assert up_data["dataset_adapter"] == "LANL"
    assert up_data["events_processed"] == 26

    # Verify synthetic and lanl remain separated
    syn_ov = api_client.get("/api/overview?dataset_source=synthetic").json()
    lanl_ov = api_client.get("/api/overview?dataset_source=lanl").json()
    assert lanl_ov["kpis"]["events_processed"] == 26
    assert syn_ov["kpis"]["events_processed"] > 100
    assert "lanl" in lanl_ov["dataset_breakdown"]
    assert "synthetic" in lanl_ov["dataset_breakdown"]

    # Clear requires confirm=true
    no_confirm = api_client.post("/api/database/clear", json={"confirm": False})
    assert no_confirm.status_code == 400

    cleared = api_client.post("/api/database/clear", json={"confirm": True})
    assert cleared.status_code == 200
    assert api_client.get("/api/overview").json()["kpis"]["events_processed"] == 0
