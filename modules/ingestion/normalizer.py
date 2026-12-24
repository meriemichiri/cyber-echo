"""Event normalization and cleaning for CYBER ECHO."""

from __future__ import annotations

import hashlib
from typing import List, Tuple

import pandas as pd

from config.settings import STANDARD_EVENT_COLUMNS


def _deterministic_event_id(row: pd.Series) -> str:
    """Create a deterministic short hash ID when event_id is missing."""
    raw = (
        f"{row['timestamp']}|{row['user_id']}|{row['machine_id']}|"
        f"{row['event_type']}|{row['resource']}|{row['action']}|{row['source_ip']}"
    )
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
    return f"evt_{digest}"


def normalize_events(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
    """
    Clean, normalize, deduplicate, and standardize an event DataFrame.

    Returns:
        Tuple of (normalized DataFrame, list of informational warnings).
    """
    warnings: List[str] = []
    work = df.copy()

    # Standardize column names to lowercase stripped
    work.columns = [str(c).strip().lower() for c in work.columns]

    # Parse timestamps to UTC-naive datetime (consistent internal format)
    work["timestamp"] = pd.to_datetime(work["timestamp"], errors="coerce", utc=True)
    before_drop = len(work)
    work = work[work["timestamp"].notna()].copy()
    work["timestamp"] = work["timestamp"].dt.tz_convert(None)

    # Clean user_id and drop empty
    work["user_id"] = work["user_id"].astype(str).str.strip()
    work = work[(work["user_id"] != "") & (work["user_id"].str.lower() != "nan")].copy()

    dropped = before_drop - len(work)
    if dropped > 0:
        warnings.append(f"Dropped {dropped} rows due to invalid timestamp or missing user_id.")

    # Fill missing optional standard columns
    defaults = {
        "machine_id": "unknown_machine",
        "event_type": "resource_access",
        "resource": "unspecified",
        "action": "access",
        "source_ip": "0.0.0.0",
        "status": "success",
    }
    for col, default_val in defaults.items():
        if col not in work.columns:
            work[col] = default_val
        else:
            work[col] = (
                work[col]
                .fillna(default_val)
                .astype(str)
                .str.strip()
                .replace({"": default_val, "nan": default_val, "None": default_val})
            )

    # Normalize categorical casing
    work["event_type"] = work["event_type"].str.lower()
    work["action"] = work["action"].str.lower()
    work["status"] = work["status"].str.lower()

    # Handle event_id
    if "event_id" not in work.columns:
        work["event_id"] = work.apply(_deterministic_event_id, axis=1)
    else:
        work["event_id"] = work["event_id"].astype(str).str.strip()
        missing_id_mask = (work["event_id"] == "") | (work["event_id"].str.lower() == "nan")
        if missing_id_mask.any():
            work.loc[missing_id_mask, "event_id"] = work[missing_id_mask].apply(
                _deterministic_event_id, axis=1
            )

    # Deduplicate
    pre_dedup = len(work)
    work = work.drop_duplicates(subset=["event_id"], keep="first")
    work = work.drop_duplicates(
        subset=["timestamp", "user_id", "machine_id", "event_type", "resource", "action"],
        keep="first",
    )
    dups_removed = pre_dedup - len(work)
    if dups_removed > 0:
        warnings.append(f"Removed {dups_removed} duplicate events.")

    # Sort chronologically
    work = work.sort_values("timestamp").reset_index(drop=True)

    # Preserve extra columns (e.g., is_anomaly ground truth if present, but keep standard columns first)
    extra_cols = [c for c in work.columns if c not in STANDARD_EVENT_COLUMNS]
    ordered_cols = STANDARD_EVENT_COLUMNS + extra_cols
    work = work[ordered_cols]

    return work, warnings
