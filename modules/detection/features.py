"""Feature engineering for CYBER ECHO anomaly detection."""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from config.settings import ML_CONFIG, SENSITIVE_EVENT_TYPES, SENSITIVE_RESOURCES
from modules.memory.profiler import UserBehaviorProfile, compare_event_to_profile

FEATURE_COLUMNS: List[str] = [
    "hour_sin",
    "hour_cos",
    "day_of_week",
    "is_weekend",
    "minutes_since_prev_activity",
    "hour_frequency",
    "resource_frequency",
    "machine_frequency",
    "event_type_frequency",
    "events_in_rolling_window",
    "is_sensitive_resource",
    "is_sensitive_event_type",
    "behavioral_deviation_magnitude",
]

FEATURE_DESCRIPTIONS: Dict[str, str] = {
    "hour_sin": "Sine of event hour (cyclical time-of-day encoding).",
    "hour_cos": "Cosine of event hour (cyclical time-of-day encoding).",
    "day_of_week": "Day of week (0=Monday .. 6=Sunday).",
    "is_weekend": "1 if Saturday or Sunday, else 0.",
    "minutes_since_prev_activity": "Minutes elapsed since the user's previous event (capped at 480).",
    "hour_frequency": "Historical probability of this user acting at this hour.",
    "resource_frequency": "Historical probability of this user accessing this resource.",
    "machine_frequency": "Historical probability of this user using this machine.",
    "event_type_frequency": "Historical probability of this user performing this event_type.",
    "events_in_rolling_window": "Number of events by the same user in the preceding rolling window.",
    "is_sensitive_resource": "1 if the target resource is in the sensitive resource list.",
    "is_sensitive_event_type": "1 if the event_type is high-impact (e.g., permission_change, file_download).",
    "behavioral_deviation_magnitude": "1 minus mean of (hour, resource, machine) historical probabilities.",
}


def extract_features(
    events_df: pd.DataFrame,
    profiles: Dict[str, UserBehaviorProfile],
    fallback_profile: Optional[UserBehaviorProfile] = None,
    window_minutes: int = int(ML_CONFIG["rolling_window_minutes"]),
) -> pd.DataFrame:
    """
    Transform normalized events into numerical ML features using learned behavioral profiles.

    Strictly avoids using any ground-truth labels or future events.
    """
    if events_df.empty:
        return pd.DataFrame(columns=FEATURE_COLUMNS)

    df = events_df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").reset_index(drop=True)

    # Compute per-user rolling window counts and time since previous activity
    minutes_since_prev = np.zeros(len(df), dtype=float)
    rolling_counts = np.ones(len(df), dtype=float)

    window_delta = pd.Timedelta(minutes=window_minutes)
    for _, idx in df.groupby("user_id").groups.items():
        user_indices = list(idx)
        timestamps = df.loc[user_indices, "timestamp"].tolist()
        for pos, row_i in enumerate(user_indices):
            if pos == 0:
                minutes_since_prev[row_i] = 60.0
            else:
                diff_min = (timestamps[pos] - timestamps[pos - 1]).total_seconds() / 60.0
                minutes_since_prev[row_i] = min(max(diff_min, 0.0), 480.0)

            cutoff = timestamps[pos] - window_delta
            count_in_win = sum(1 for t in timestamps[: pos + 1] if t >= cutoff)
            rolling_counts[row_i] = float(count_in_win)

    rows = []
    for i, row in df.iterrows():
        ts = row["timestamp"]
        hour = ts.hour + ts.minute / 60.0
        angle = 2.0 * np.pi * (hour / 24.0)

        uid = str(row["user_id"])
        prof = profiles.get(uid)
        comp = compare_event_to_profile(row, profile=prof, fallback_profile=fallback_profile)

        h_prob = comp["hour_prob"]
        r_prob = comp["resource_prob"]
        m_prob = comp["machine_prob"]
        e_prob = comp["event_type_prob"]

        res_lower = str(row.get("resource", "")).lower()
        etype_lower = str(row.get("event_type", "")).lower()
        is_sens_res = 1.0 if any(s in res_lower for s in SENSITIVE_RESOURCES) else 0.0
        is_sens_evt = 1.0 if etype_lower in SENSITIVE_EVENT_TYPES else 0.0

        dev_mag = 1.0 - float(np.mean([h_prob, r_prob, m_prob]))

        rows.append(
            {
                "hour_sin": float(np.sin(angle)),
                "hour_cos": float(np.cos(angle)),
                "day_of_week": float(ts.day_of_week),
                "is_weekend": 1.0 if ts.day_of_week >= 5 else 0.0,
                "minutes_since_prev_activity": float(minutes_since_prev[i]),
                "hour_frequency": float(h_prob),
                "resource_frequency": float(r_prob),
                "machine_frequency": float(m_prob),
                "event_type_frequency": float(e_prob),
                "events_in_rolling_window": float(rolling_counts[i]),
                "is_sensitive_resource": is_sens_res,
                "is_sensitive_event_type": is_sens_evt,
                "behavioral_deviation_magnitude": float(np.clip(dev_mag, 0.0, 1.0)),
            }
        )

    return pd.DataFrame(rows, columns=FEATURE_COLUMNS)
