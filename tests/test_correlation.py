"""Tests for NetworkX event graph and temporal correlation engine."""

from __future__ import annotations

import pandas as pd

from modules.correlation.correlation_engine import correlate_events
from modules.correlation.event_graph import build_event_graph, summarize_graph


def test_temporal_correlation_and_graph() -> None:
    df = pd.DataFrame(
        [
            {
                "event_id": "E1",
                "timestamp": "2026-12-09 02:14:00",
                "user_id": "alice.chen",
                "machine_id": "WS-OPS-99",
                "event_type": "login",
                "resource": "sso_gateway",
                "risk_score": 65.0,
                "is_anomaly": 1,
            },
            {
                "event_id": "E2",
                "timestamp": "2026-12-09 02:18:00",
                "user_id": "alice.chen",
                "machine_id": "WS-OPS-99",
                "event_type": "permission_change",
                "resource": "payroll_db",
                "risk_score": 82.0,
                "is_anomaly": 1,
            },
            {
                "event_id": "E3",
                "timestamp": "2026-12-09 02:21:00",
                "user_id": "alice.chen",
                "machine_id": "WS-OPS-99",
                "event_type": "file_download",
                "resource": "payroll_db",
                "risk_score": 88.0,
                "is_anomaly": 1,
            },
        ]
    )
    prelim = pd.Series([0.6, 0.8, 0.85], index=df.index)
    corr_scores, seq_ids, sequences = correlate_events(df, prelim_scores=prelim)

    assert len(sequences) == 1
    assert sequences[0].user_id == "alice.chen"
    assert len(sequences[0].event_ids) == 3
    assert (corr_scores > 0).all()
    assert (seq_ids == "SEQ-001").all()

    df["sequence_id"] = seq_ids
    G = build_event_graph(df)
    stats = summarize_graph(G)
    assert stats["user"] == 1
    assert stats["machine"] == 1
    assert stats["resource"] == 2
    assert stats["event"] == 3
    assert stats["anomalous_events"] == 3
