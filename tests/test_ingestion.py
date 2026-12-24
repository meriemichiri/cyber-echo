"""Tests for CSV/JSON ingestion, validation, normalization, and adapters."""

from __future__ import annotations

import json

import pandas as pd

from modules.ingestion.loader import ingest_events
from modules.ingestion.validator import validate_dataframe, validate_upload_file


def test_csv_ingestion_and_deduplication(tmp_path) -> None:
    csv_path = tmp_path / "events.csv"
    df = pd.DataFrame(
        [
            {
                "event_id": "E1",
                "timestamp": "2026-12-01 09:00:00",
                "user_id": "alice",
                "machine_id": "WS-1",
                "event_type": "LOGIN",
                "resource": "sso",
            },
            {
                "event_id": "E1",
                "timestamp": "2026-12-01 09:00:00",
                "user_id": "alice",
                "machine_id": "WS-1",
                "event_type": "LOGIN",
                "resource": "sso",
            },
            {
                "timestamp": "2026-12-01 09:05:00",
                "user_id": "alice",
                "event_type": "file_access",
            },
        ]
    )
    df.to_csv(csv_path, index=False)

    clean_df, val_res, warnings, _ = ingest_events(csv_path, file_format="csv")
    assert val_res.is_valid
    assert len(clean_df) == 2
    assert clean_df["event_type"].tolist() == ["login", "file_access"]
    assert any("duplicate" in w.lower() for w in warnings)


def test_json_ingestion() -> None:
    payload = json.dumps(
        {
            "events": [
                {
                    "timestamp": "2026-12-01T10:00:00Z",
                    "user_id": "bob",
                    "event_type": "file_download",
                    "resource": "report.pdf",
                }
            ]
        }
    ).encode("utf-8")

    clean_df, val_res, _, _ = ingest_events(payload, file_format="json")
    assert val_res.is_valid
    assert len(clean_df) == 1
    assert clean_df.iloc[0]["user_id"] == "bob"


def test_validation_rejects_missing_required_columns() -> None:
    bad_df = pd.DataFrame([{"foo": "bar"}])
    res = validate_dataframe(bad_df)
    assert not res.is_valid
    assert any("Missing required columns" in e for e in res.errors)


def test_upload_file_security_checks() -> None:
    bad_ext = validate_upload_file("malware.exe", 1024)
    assert not bad_ext.is_valid

    empty = validate_upload_file("logs.csv", 0)
    assert not empty.is_valid

    ok = validate_upload_file("logs.csv", 2048)
    assert ok.is_valid


def test_cic_ids2017_adapter() -> None:
    raw = pd.DataFrame(
        [
            {
                "Timestamp": "2026-12-01 12:00:00",
                "Src IP": "192.168.1.10",
                "Dst IP": "10.0.0.5",
                "Dst Port": "443",
                "Label": "BENIGN",
            }
        ]
    ).to_csv(index=False).encode("utf-8")

    clean_df, val_res, warnings, adapter_res = ingest_events(raw, file_format="csv")
    assert adapter_res.applied
    assert adapter_res.dataset_name == "CIC-IDS2017"
    assert val_res.is_valid
    assert clean_df.iloc[0]["user_id"] == "host_192.168.1.10"
    assert len(warnings) > 0
