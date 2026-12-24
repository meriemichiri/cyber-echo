"""Transparent risk scoring (0-100) for CYBER ECHO."""

from __future__ import annotations

from typing import Dict, Optional

import numpy as np
import pandas as pd

from config.settings import (
    RISK_THRESHOLDS,
    RISK_WEIGHTS,
    SENSITIVE_EVENT_TYPES,
    SENSITIVE_RESOURCES,
)


def risk_level_from_score(score: float) -> str:
    """Map a 0-100 risk score to Low, Medium, High, or Critical."""
    if score >= RISK_THRESHOLDS["Critical"]:
        return "Critical"
    if score >= RISK_THRESHOLDS["High"]:
        return "High"
    if score >= RISK_THRESHOLDS["Medium"]:
        return "Medium"
    return "Low"


def compute_risk_scores(
    events_df: pd.DataFrame,
    ml_scores: pd.Series,
    rule_scores: pd.Series,
    correlation_scores: pd.Series,
    ml_is_anomaly: Optional[pd.Series] = None,
    weights: Optional[Dict[str, float]] = None,
) -> pd.DataFrame:
    """
    Compute a transparent 0-100 risk score combining:
      - Behavioral deviation (rule_score)
      - Machine Learning anomaly score (ml_score)
      - Temporal correlation (correlation_score)
      - Event intrinsic severity (sensitive resource / high-impact action)

    Note: This score is a triage prioritization indicator, NOT a calibrated
    probability of an attack.
    """
    if events_df.empty:
        return pd.DataFrame(columns=["risk_score", "risk_level", "is_anomaly"])

    w = {**RISK_WEIGHTS, **(weights or {})}
    total_w = sum(w.values()) or 1.0
    w_beh = w["behavioral_deviation"] / total_w
    w_ml = w["ml_anomaly"] / total_w
    w_corr = w["temporal_correlation"] / total_w
    w_sev = w["event_severity"] / total_w

    ml_s = ml_scores.reindex(events_df.index).fillna(0.0).to_numpy(dtype=float)
    rule_s = rule_scores.reindex(events_df.index).fillna(0.0).to_numpy(dtype=float)
    corr_s = correlation_scores.reindex(events_df.index).fillna(0.0).to_numpy(dtype=float)

    sev_s = np.zeros(len(events_df), dtype=float)
    for i, (_, row) in enumerate(events_df.iterrows()):
        res = str(row.get("resource", "")).lower()
        etype = str(row.get("event_type", "")).lower()
        s = 0.0
        if etype in SENSITIVE_EVENT_TYPES:
            s += 0.5
        if any(sr in res for sr in SENSITIVE_RESOURCES):
            s += 0.5
        sev_s[i] = min(s, 1.0)

    raw_0_1 = w_beh * rule_s + w_ml * ml_s + w_corr * corr_s + w_sev * sev_s
    risk_0_100 = np.round(np.clip(raw_0_1 * 100.0, 0.0, 100.0), 2)
    levels = [risk_level_from_score(float(s)) for s in risk_0_100]

    ml_flags = (
        ml_is_anomaly.reindex(events_df.index).fillna(0).to_numpy(dtype=int)
        if ml_is_anomaly is not None
        else np.zeros(len(events_df), dtype=int)
    )

    is_anomaly = [
        1 if (score >= RISK_THRESHOLDS["Medium"] or (ml_f == 1 and r_s >= 0.25) or c_s > 0.0) else 0
        for score, ml_f, r_s, c_s in zip(risk_0_100, ml_flags, rule_s, corr_s)
    ]

    return pd.DataFrame(
        {
            "risk_score": risk_0_100,
            "risk_level": levels,
            "is_anomaly": is_anomaly,
        },
        index=events_df.index,
    )
