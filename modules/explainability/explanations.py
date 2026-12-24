"""Human-readable explainability for CYBER ECHO anomalies and alerts."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd

from modules.correlation.correlation_engine import CorrelatedSequence


def build_feature_evidence(feature_row: pd.Series) -> List[str]:
    """Translate actual numerical ML features into plain-English evidence statements."""
    evidence: List[str] = []
    if float(feature_row.get("hour_frequency", 1.0)) < 0.03:
        evidence.append(
            f"Low historical hour frequency ({float(feature_row['hour_frequency']):.1%})"
        )
    if float(feature_row.get("resource_frequency", 1.0)) < 0.05:
        evidence.append(
            f"Rare resource access frequency ({float(feature_row['resource_frequency']):.1%})"
        )
    if float(feature_row.get("machine_frequency", 1.0)) < 0.05:
        evidence.append(
            f"Unfamiliar machine frequency ({float(feature_row['machine_frequency']):.1%})"
        )
    if float(feature_row.get("events_in_rolling_window", 1.0)) >= 5:
        evidence.append(
            f"High rolling-window activity ({int(feature_row['events_in_rolling_window'])} events)"
        )
    if float(feature_row.get("is_sensitive_resource", 0.0)) >= 1.0:
        evidence.append("Target resource is classified as sensitive")
    if float(feature_row.get("is_sensitive_event_type", 0.0)) >= 1.0:
        evidence.append("High-impact action type (e.g., permission change or file download)")
    return evidence


def build_investigation_recommendations(
    event_types: List[str],
    resources: List[str],
    machines: List[str],
) -> List[str]:
    """Generate actionable next steps for a SOC analyst."""
    recs: List[str] = [
        f"Verify with the user whether activity on {', '.join(machines)} was authorized.",
    ]
    if "login" in event_types:
        recs.append("Check SSO / VPN authentication logs and source IP geolocation for the session.")
    if "permission_change" in event_types:
        recs.append("Audit recent ACL/role modifications and revert unauthorized privilege grants.")
    if "file_download" in event_types or "file_access" in event_types:
        recs.append(
            f"Review data access logs for sensitive resources ({', '.join(resources[:4])}) to assess potential data exposure."
        )
    recs.append("Correlate with endpoint EDR/antivirus telemetry before closing or escalating.")
    return recs


def explain_correlated_sequence(
    sequence: CorrelatedSequence,
    seq_events_df: pd.DataFrame,
    feature_df: Optional[pd.DataFrame] = None,
) -> Dict[str, Any]:
    """Build a complete structured explanation for a correlated behavioral sequence."""
    all_rules: List[str] = []
    for reasons in seq_events_df.get("detection_reasons", []):
        if isinstance(reasons, list):
            for r in reasons:
                if r not in all_rules:
                    all_rules.append(r)

    feature_evidence: List[str] = []
    if feature_df is not None and not feature_df.empty:
        for idx in seq_events_df.index:
            if idx in feature_df.index:
                for ev in build_feature_evidence(feature_df.loc[idx]):
                    if ev not in feature_evidence:
                        feature_evidence.append(ev)

    peak_ml = float(seq_events_df["ml_score"].max()) if "ml_score" in seq_events_df else 0.0
    peak_risk = float(seq_events_df["risk_score"].max()) if "risk_score" in seq_events_df else 0.0

    explanation = (
        f"User '{sequence.user_id}' exhibited a correlated sequence of {len(sequence.event_ids)} "
        f"unusual events on machine(s) {', '.join(sequence.machines)} between {sequence.start_time} "
        f"and {sequence.end_time}. Sequence: {sequence.description}. "
        f"Peak Isolation Forest anomaly score: {peak_ml:.2f}; composite risk indicator: {peak_risk:.1f}/100. "
        f"Note: This behavioral deviation is an indicator for human investigation and does not automatically prove an attack."
    )

    recommendations = build_investigation_recommendations(
        sequence.event_types, sequence.resources, sequence.machines
    )

    return {
        "explanation": explanation,
        "detection_reasons": all_rules[:8] + [f"ML/Feature evidence: {e}" for e in feature_evidence[:5]],
        "recommendations": recommendations,
    }


def explain_single_event(
    event_row: pd.Series,
    feature_row: Optional[pd.Series] = None,
) -> Dict[str, Any]:
    """Build a structured explanation for an individual high-risk anomalous event."""
    uid = str(event_row["user_id"])
    mid = str(event_row.get("machine_id", "unknown"))
    ts = str(event_row["timestamp"])
    etype = str(event_row["event_type"])
    res = str(event_row.get("resource", "unspecified"))
    ml_s = float(event_row.get("ml_score", 0.0))
    risk_s = float(event_row.get("risk_score", 0.0))

    reasons = list(event_row.get("detection_reasons", []))
    if feature_row is not None:
        for ev in build_feature_evidence(feature_row):
            if ev not in reasons:
                reasons.append(f"ML/Feature evidence: {ev}")

    explanation = (
        f"User '{uid}' performed '{etype}' on resource '{res}' from machine '{mid}' at {ts}. "
        f"This event deviated from the user's learned behavioral baseline (ML score: {ml_s:.2f}, "
        f"risk indicator: {risk_s:.1f}/100). "
        f"Note: Behavioral anomalies require analyst verification and do not automatically prove malicious intent."
    )

    recommendations = build_investigation_recommendations([etype], [res], [mid])
    return {
        "explanation": explanation,
        "detection_reasons": reasons,
        "recommendations": recommendations,
    }
