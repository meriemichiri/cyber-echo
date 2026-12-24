"""Tests for streaming LANL BZ2 ingestion, computer behavioral profiles, and LANL pipeline."""

from __future__ import annotations

import asyncio
import bz2
import io
from pathlib import Path

import httpx
import pandas as pd

from backend.main import create_app
from modules.ingestion.lanl_bz2 import ingest_lanl_bz2, stream_lanl_bz2_chunks
from modules.memory.profile_manager import ProfileManager
from modules.pipeline import CyberEchoPipeline


def _build_sample_lanl_bz2(path: Path, with_header: bool = False) -> Path:
    lines = []
    if with_header:
        lines.append("time,user,computer")
    # 30 normal daytime events for U1 and U2
    for i in range(30):
        t = 9 * 3600 + i * 300
        lines.append(f"{t},U1@DOM1,C100")
        lines.append(f"{t + 60},U2@DOM1,C200")
    # Malformed rows that must be counted as invalid without crashing
    lines.append("bad_time,U1@DOM1,C100")
    lines.append("36000,?,C100")
    lines.append("36050,U1@DOM1")
    lines.append("-5,U1@DOM1,C100")
    # Unusual late-night event on unfamiliar computer
    lines.append("86500,U1@DOM1,C999")
    lines.append("86560,U1@DOM1,C998")

    payload = ("\n".join(lines) + "\n").encode("utf-8")
    with bz2.open(path, "wb") as fh:
        fh.write(payload)
    return path


def test_streaming_bz2_ingestion_and_stats(tmp_path: Path) -> None:
    bz2_path = _build_sample_lanl_bz2(tmp_path / "lanl_sample.bz2", with_header=True)
    chunks_iter, stats = stream_lanl_bz2_chunks(bz2_path, chunk_size=20)
    chunks = list(chunks_iter)

    assert len(chunks) >= 2
    assert stats.valid_records == 62
    assert stats.invalid_records == 4
    assert stats.distinct_users == 2
    assert stats.distinct_computers == 4
    assert stats.chronological_order_verified is True

    df, full_stats = ingest_lanl_bz2(bz2_path, chunk_size=25, max_records=100)
    assert len(df) == 62
    assert full_stats.valid_records == 62
    assert df["timestamp"].is_monotonic_increasing
    assert set(df["dataset_source"].unique()) == {"lanl"}


def test_computer_behavioral_profiles_and_pipeline(tmp_path: Path) -> None:
    bz2_path = _build_sample_lanl_bz2(tmp_path / "lanl-auth-dataset-1-00.bz2", with_header=False)
    db_path = tmp_path / "lanl_test.db"
    model_path = tmp_path / "iforest.joblib"

    pipeline = CyberEchoPipeline(db_path=db_path, model_path=model_path)
    res, stats, report = pipeline.run_lanl_bz2(
        source=bz2_path,
        chunk_size=25,
        max_records=100,
        train_ratio=0.70,
        contamination=0.05,
        persist=True,
    )

    assert stats.valid_records == 62
    assert report["is_real_dataset"] is True
    assert report["ground_truth_available"] is False
    assert report["distinct_users"] == 2
    assert report["distinct_computers"] == 4
    assert len(res.events_df) == report["test_events"]

    pm = ProfileManager(db_path=db_path)
    assert "U1@DOM1" in pm.profiles
    assert "C100" in pm.computer_profiles
    c100 = pm.computer_profiles["C100"]
    assert c100.distinct_users >= 1
    assert c100.event_count > 0


def test_fastapi_bz2_upload_and_computer_endpoints(tmp_path: Path) -> None:
    bz2_path = _build_sample_lanl_bz2(tmp_path / "lanl-auth-dataset-1-00.bz2", with_header=False)
    db_path = tmp_path / "api_lanl.db"
    model_path = tmp_path / "api_lanl.joblib"
    app = create_app(
        db_path=db_path,
        model_path=model_path,
        reports_dir=tmp_path / "reports",
    )

    async def _run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
        ) as client:
            raw_bytes = bz2_path.read_bytes()
            up = await client.post(
                "/api/pipeline/upload",
                files={"file": ("lanl-auth-dataset-1-00.bz2", io.BytesIO(raw_bytes), "application/x-bzip2")},
                data={"dataset_source": "lanl", "mode": "learn_and_evaluate"},
            )
            assert up.status_code == 200
            up_json = up.json()
            assert up_json["dataset_source"] == "lanl"
            assert up_json["dataset_adapter"] == "LANL BZ2 Streaming"
            assert up_json["pdf_url"] is not None

            pdf_resp = await client.get(up_json["pdf_url"])
            assert pdf_resp.status_code == 200
            assert pdf_resp.headers["content-type"].startswith("application/pdf")
            assert pdf_resp.content.startswith(b"%PDF-")

            comps = await client.get("/api/computers?dataset_source=lanl")
            assert comps.status_code == 200
            comp_list = comps.json()
            assert len(comp_list) >= 2

            first_cid = comp_list[0]["computer_id"]
            comp_det = await client.get(f"/api/computers/{first_cid}?dataset_source=lanl")
            assert comp_det.status_code == 200
            assert comp_det.json()["computer_id"] == first_cid

    asyncio.run(_run())
