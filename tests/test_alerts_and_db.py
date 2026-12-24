"""Tests for alert generation, explainability, and SQLite alert persistence."""

from __future__ import annotations

import pandas as pd

from modules.alerts.alert_manager import AlertManager, generate_alerts
from modules.correlation.correlation_engine import CorrelatedSequence


def test_alert_creation_persistence_and_status_updates(temp_db) -> None:
    scored_df = pd.DataFrame(
        [
            {
                "event_id": "E100",
                "timestamp": "2026-12-09 02:14:00",
                "user_id": "alice.chen",
                "machine_id": "WS-OPS-99",
                "event_type": "login",
                "resource": "sso_gateway",
                "ml_score": 0.85,
                "rule_score": 0.70,
                "correlation_score": 0.65,
                "risk_score": 76.0,
                "risk_level": "High",
                "is_anomaly": 1,
                "detection_reasons": ["Activity at unusual hour (02:14)"],
                "sequence_id": "SEQ-001",
            },
            {
                "event_id": "E101",
                "timestamp": "2026-12-09 02:18:00",
                "user_id": "alice.chen",
                "machine_id": "WS-OPS-99",
                "event_type": "permission_change",
                "resource": "payroll_db",
                "ml_score": 0.91,
                "rule_score": 0.85,
                "correlation_score": 0.65,
                "risk_score": 84.0,
                "risk_level": "Critical",
                "is_anomaly": 1,
                "detection_reasons": ["High-impact 'permission_change' on sensitive resource 'payroll_db'"],
                "sequence_id": "SEQ-001",
            },
        ]
    )

    seq = CorrelatedSequence(
        sequence_id="SEQ-001",
        user_id="alice.chen",
        machines=["WS-OPS-99"],
        start_time="2026-12-09 02:14:00",
        end_time="2026-12-09 02:18:00",
        event_ids=["E100", "E101"],
        event_types=["login", "permission_change"],
        resources=["sso_gateway", "payroll_db"],
        description="login (sso_gateway @ 02:14) -> permission_change (payroll_db @ 02:18)",
        correlation_score=0.65,
        peak_prelim_score=0.88,
    )

    alerts = generate_alerts(scored_df, [seq])
    assert len(alerts) == 1
    alert = alerts[0]
    assert alert["severity"] in ("High", "Critical")
    assert "alice.chen" in alert["explanation"]
    assert len(alert["recommendations"]) > 0

    manager = AlertManager(db_path=temp_db)
    saved = manager.persist_alerts(alerts)
    assert saved == 1

    loaded = manager.list_alerts()
    assert len(loaded) == 1
    assert loaded[0]["status"] == "New"

    ok = manager.update_status(alert["alert_id"], "Under investigation", notes="Contacting user")
    assert ok is True

    updated = manager.get_alert(alert["alert_id"])
    assert updated["status"] == "Under investigation"
    assert updated["analyst_notes"] == "Contacting user"

    history = manager.get_history(alert["alert_id"])
    assert len(history) == 2
