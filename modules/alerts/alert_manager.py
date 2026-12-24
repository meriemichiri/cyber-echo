"""Alert generation and investigation status management for CYBER ECHO."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from config.settings import DEFAULT_DB_PATH, RISK_THRESHOLDS
from database.db import (
    get_alert_by_id,
    get_alert_history,
    load_alerts,
    save_alerts,
    update_alert_status,
)
from modules.correlation.correlation_engine import CorrelatedSequence
from modules.detection.risk_scoring import risk_level_from_score
from modules.explainability.explanations import (
    explain_correlated_sequence,
    explain_single_event,
)


def _make_alert_id(prefix: str, key: str) -> str:
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:10].upper()
    return f"{prefix}-{digest}"


def generate_alerts(
    scored_events_df: pd.DataFrame,
    sequences: List[CorrelatedSequence],
    feature_df: Optional[pd.DataFrame] = None,
    standalone_min_risk: float = float(RISK_THRESHOLDS["High"]),
) -> List[Dict[str, Any]]:
    """
    Create explainable security alerts from correlated sequences and standalone high-risk events.
    """
    if scored_events_df.empty:
        return []

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    alerts: List[Dict[str, Any]] = []
    covered_event_ids = set()

    # 1. Sequence-based alerts
    for seq in sequences:
        seq_df = scored_events_df[scored_events_df["event_id"].isin(seq.event_ids)]
        if seq_df.empty:
            continue

        peak_risk = float(seq_df["risk_score"].max())
        mean_risk = float(seq_df["risk_score"].mean())
        combined_risk = round(min(100.0, 0.7 * peak_risk + 0.3 * mean_risk + seq.correlation_score * 15.0), 2)
        if combined_risk < RISK_THRESHOLDS["Medium"]:
            continue

        severity = risk_level_from_score(combined_risk)
        exp = explain_correlated_sequence(seq, seq_df, feature_df=feature_df)

        supporting = seq_df[
            ["event_id", "timestamp", "user_id", "machine_id", "event_type", "resource", "risk_score"]
        ].copy()
        supporting["timestamp"] = supporting["timestamp"].astype(str)

        alert_id = _make_alert_id("ALT", f"{seq.user_id}|{seq.start_time}|{','.join(seq.event_ids)}")
        alerts.append(
            {
                "alert_id": alert_id,
                "created_at": now,
                "event_timestamp": seq.start_time,
                "user_id": seq.user_id,
                "machine_id": ", ".join(seq.machines),
                "risk_score": combined_risk,
                "severity": severity,
                "title": f"Correlated Behavioral Sequence ({len(seq.event_ids)} events) — {seq.user_id}",
                "explanation": exp["explanation"],
                "supporting_events": supporting.to_dict(orient="records"),
                "detection_reasons": exp["detection_reasons"],
                "recommendations": exp["recommendations"],
                "sequence_id": seq.sequence_id,
                "status": "New",
                "analyst_notes": "",
            }
        )
        covered_event_ids.update(seq.event_ids)

    # 2. Standalone high-risk events not covered by a sequence
    standalone = scored_events_df[
        (~scored_events_df["event_id"].isin(covered_event_ids))
        & (scored_events_df["risk_score"] >= standalone_min_risk)
    ]
    for idx, row in standalone.iterrows():
        eid = str(row["event_id"])
        feat_row = feature_df.loc[idx] if feature_df is not None and idx in feature_df.index else None
        exp = explain_single_event(row, feature_row=feat_row)
        risk_s = float(row["risk_score"])
        severity = risk_level_from_score(risk_s)
        ts_str = str(row["timestamp"])

        alert_id = _make_alert_id("ALT", f"single|{eid}")
        alerts.append(
            {
                "alert_id": alert_id,
                "created_at": now,
                "event_timestamp": ts_str,
                "user_id": str(row["user_id"]),
                "machine_id": str(row.get("machine_id", "unknown")),
                "risk_score": round(risk_s, 2),
                "severity": severity,
                "title": f"Anomalous {row['event_type']} on {row.get('resource', 'resource')} — {row['user_id']}",
                "explanation": exp["explanation"],
                "supporting_events": [
                    {
                        "event_id": eid,
                        "timestamp": ts_str,
                        "user_id": str(row["user_id"]),
                        "machine_id": str(row.get("machine_id", "unknown")),
                        "event_type": str(row["event_type"]),
                        "resource": str(row.get("resource", "unspecified")),
                        "risk_score": round(risk_s, 2),
                    }
                ],
                "detection_reasons": exp["detection_reasons"],
                "recommendations": exp["recommendations"],
                "sequence_id": "",
                "status": "New",
                "analyst_notes": "",
            }
        )

    alerts.sort(key=lambda a: a["risk_score"], reverse=True)
    return alerts


class AlertManager:
    """High-level interface for persisting and investigating alerts."""

    def __init__(self, db_path: Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)

    def persist_alerts(self, alerts: List[Dict[str, Any]]) -> int:
        return save_alerts(alerts, db_path=self.db_path)

    def list_alerts(
        self, status: Optional[str] = None, severity: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        return load_alerts(db_path=self.db_path, status=status, severity=severity)

    def get_alert(self, alert_id: str) -> Optional[Dict[str, Any]]:
        return get_alert_by_id(alert_id, db_path=self.db_path)

    def update_status(self, alert_id: str, new_status: str, notes: str = "") -> bool:
        return update_alert_status(alert_id, new_status, notes=notes, db_path=self.db_path)

    def get_history(self, alert_id: str) -> List[Dict[str, Any]]:
        return get_alert_history(alert_id, db_path=self.db_path)
