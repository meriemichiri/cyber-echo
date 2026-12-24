"""Configurable rule-based behavioral deviation analysis for CYBER ECHO."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from config.settings import RULE_CONFIG, SENSITIVE_EVENT_TYPES, SENSITIVE_RESOURCES
from modules.memory.profiler import UserBehaviorProfile, compare_event_to_profile


def evaluate_behavioral_rules(
    events_df: pd.DataFrame,
    feature_df: pd.DataFrame,
    profiles: Dict[str, UserBehaviorProfile],
    fallback_profile: Optional[UserBehaviorProfile] = None,
    rule_config: Optional[Dict[str, Any]] = None,
) -> pd.DataFrame:
    """
    Evaluate configurable behavioral deviation rules for each event.

    Returns a DataFrame with:
        - rule_score: float in [0.0, 1.0]
        - triggered_rules: list[str] explaining each triggered rule
        - rule_confidence: str ("High" or "Low (Insufficient History)")
    """
    if events_df.empty:
        return pd.DataFrame(columns=["rule_score", "triggered_rules", "rule_confidence"])

    cfg = {**RULE_CONFIG, **(rule_config or {})}
    scores: List[float] = []
    reasons_list: List[List[str]] = []
    confidences: List[str] = []

    for idx, row in events_df.iterrows():
        uid = str(row["user_id"])
        prof = profiles.get(uid)
        comp = compare_event_to_profile(row, profile=prof, fallback_profile=fallback_profile)

        triggered: List[str] = []
        score = 0.0

        ts = pd.to_datetime(row["timestamp"])
        etype = str(row.get("event_type", "")).lower()
        resource = str(row.get("resource", ""))
        machine = str(row.get("machine_id", ""))

        # Rule 1: Unusual hour
        if comp["is_unusual_hour"]:
            score += float(cfg["unusual_hour_weight"])
            triggered.append(
                f"Activity at unusual hour ({ts.strftime('%H:%M')}, historical probability {comp['hour_prob']:.1%})"
            )

        # Rule 2: Rare resource access
        if comp["is_rare_resource"] and resource not in ("sso_gateway", "unspecified"):
            score += float(cfg["rare_resource_weight"])
            triggered.append(
                f"Access to rarely used resource '{resource}' (historical probability {comp['resource_prob']:.1%})"
            )

        # Rule 3: Unusual machine
        if comp["is_unusual_machine"]:
            score += float(cfg["unusual_machine_weight"])
            triggered.append(
                f"Activity from unfamiliar machine '{machine}' (historical probability {comp['machine_prob']:.1%})"
            )

        # Rule 4: High activity burst in rolling window
        rolling_cnt = float(feature_df.loc[idx, "events_in_rolling_window"]) if idx in feature_df.index else 1.0
        expected_hourly = (prof.daily_volume_mean / 8.0) if prof and prof.daily_volume_mean > 0 else 3.0
        burst_threshold = max(
            float(cfg["min_burst_events"]),
            expected_hourly * float(cfg["burst_event_multiplier"]),
        )
        if rolling_cnt >= burst_threshold:
            score += float(cfg["high_frequency_weight"])
            triggered.append(
                f"Elevated activity burst ({int(rolling_cnt)} events in rolling window vs ~{expected_hourly:.1f}/hr baseline)"
            )

        # Rule 5: Sensitive resource or high-impact event type combined with any deviation
        res_lower = resource.lower()
        is_sens_res = any(s in res_lower for s in SENSITIVE_RESOURCES)
        is_sens_evt = etype in SENSITIVE_EVENT_TYPES
        if is_sens_res or is_sens_evt:
            # Sensitive actions alone add modest weight; combined with deviation they add full weight
            weight = float(cfg["sensitive_action_weight"]) if triggered else float(cfg["sensitive_action_weight"]) * 0.4
            score += weight
            if is_sens_evt and is_sens_res:
                triggered.append(f"High-impact '{etype}' on sensitive resource '{resource}'")
            elif is_sens_evt:
                triggered.append(f"High-impact event type '{etype}'")
            else:
                triggered.append(f"Access to sensitive resource '{resource}'")

        scores.append(float(np.clip(score, 0.0, 1.0)))
        reasons_list.append(triggered)
        confidences.append(str(comp["confidence"]))

    return pd.DataFrame(
        {
            "rule_score": scores,
            "triggered_rules": reasons_list,
            "rule_confidence": confidences,
        },
        index=events_df.index,
    )
