"""Temporal event correlation engine for grouping suspicious behavioral sequences."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from config.settings import CORRELATION_CONFIG


@dataclass
class CorrelatedSequence:
    """Represents a temporally correlated sequence of suspicious or notable events."""

    sequence_id: str
    user_id: str
    machines: List[str]
    start_time: str
    end_time: str
    event_ids: List[str]
    event_types: List[str]
    resources: List[str]
    description: str
    correlation_score: float
    peak_prelim_score: float
    events: List[Dict[str, Any]] = field(default_factory=list)


def correlate_events(
    events_df: pd.DataFrame,
    prelim_scores: pd.Series,
    time_window_minutes: int = int(CORRELATION_CONFIG["time_window_minutes"]),
    min_sequence_length: int = int(CORRELATION_CONFIG["min_sequence_length"]),
    notable_threshold: float = 0.25,
) -> Tuple[pd.Series, pd.Series, List[CorrelatedSequence]]:
    """
    Group temporally proximate notable events per user into correlated sequences.

    Does NOT assume every linked event is an attack; instead surfaces coherent
    behavioral chains for analyst investigation.

    Returns:
        (correlation_scores [0..1], sequence_ids, list of CorrelatedSequence)
    """
    if events_df.empty:
        return (
            pd.Series(dtype=float),
            pd.Series(dtype=str),
            [],
        )

    df = events_df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["_prelim"] = prelim_scores.reindex(df.index).fillna(0.0).astype(float)

    corr_scores = pd.Series(0.0, index=df.index, dtype=float)
    seq_ids = pd.Series("", index=df.index, dtype=object)
    sequences: List[CorrelatedSequence] = []

    window_delta = pd.Timedelta(minutes=time_window_minutes)
    seq_counter = 1

    for uid, group in df.groupby("user_id"):
        notable = group[group["_prelim"] >= notable_threshold].sort_values("timestamp")
        if len(notable) < min_sequence_length:
            continue

        # Cluster consecutive notable events within time_window_minutes
        clusters: List[List[Any]] = []
        current_cluster: List[Any] = []
        prev_ts: Optional[pd.Timestamp] = None

        for idx, row in notable.iterrows():
            ts = row["timestamp"]
            if prev_ts is None or (ts - prev_ts) <= window_delta:
                current_cluster.append(idx)
            else:
                if len(current_cluster) >= min_sequence_length:
                    clusters.append(current_cluster)
                current_cluster = [idx]
            prev_ts = ts

        if len(current_cluster) >= min_sequence_length:
            clusters.append(current_cluster)

        for cluster_indices in clusters:
            sub = df.loc[cluster_indices].sort_values("timestamp")
            seq_id = f"SEQ-{seq_counter:03d}"
            seq_counter += 1

            unique_types = list(dict.fromkeys(sub["event_type"].astype(str).tolist()))
            unique_resources = list(dict.fromkeys(sub["resource"].astype(str).tolist()))
            unique_machines = list(dict.fromkeys(sub["machine_id"].astype(str).tolist()))

            # Score combines length, action diversity, and average preliminary deviation
            length_factor = min(len(sub) / 5.0, 1.0)
            diversity_factor = min(len(unique_types) / 4.0, 1.0)
            mean_prelim = float(sub["_prelim"].mean())
            peak_prelim = float(sub["_prelim"].max())

            c_score = float(
                np.clip(0.40 * length_factor + 0.30 * diversity_factor + 0.30 * mean_prelim, 0.0, 1.0)
            )

            # Build readable narrative chain
            steps = [
                f"{r['event_type']} ({r['resource']} @ {pd.to_datetime(r['timestamp']).strftime('%H:%M')})"
                for _, r in sub.iterrows()
            ]
            narrative = " → ".join(steps)

            seq_obj = CorrelatedSequence(
                sequence_id=seq_id,
                user_id=str(uid),
                machines=unique_machines,
                start_time=sub["timestamp"].iloc[0].strftime("%Y-%m-%d %H:%M:%S"),
                end_time=sub["timestamp"].iloc[-1].strftime("%Y-%m-%d %H:%M:%S"),
                event_ids=sub["event_id"].astype(str).tolist(),
                event_types=unique_types,
                resources=unique_resources,
                description=narrative,
                correlation_score=round(c_score, 4),
                peak_prelim_score=round(peak_prelim, 4),
                events=sub.drop(columns=["_prelim"]).assign(
                    timestamp=sub["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
                ).to_dict(orient="records"),
            )
            sequences.append(seq_obj)

            corr_scores.loc[cluster_indices] = c_score
            seq_ids.loc[cluster_indices] = seq_id

    return corr_scores, seq_ids, sequences
