"""Behavioral profiling and comparison logic for CYBER ECHO."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from config.settings import BEHAVIORAL_MEMORY_CONFIG


@dataclass
class UserBehaviorProfile:
    """Stores learned historical behavioral patterns for a user."""

    user_id: str
    event_count: int = 0
    distinct_days: int = 0
    is_mature: bool = False
    baseline_frozen: bool = False
    hour_distribution: Dict[str, float] = field(default_factory=dict)
    login_hour_distribution: Dict[str, float] = field(default_factory=dict)
    resource_frequencies: Dict[str, float] = field(default_factory=dict)
    machine_frequencies: Dict[str, float] = field(default_factory=dict)
    event_type_frequencies: Dict[str, float] = field(default_factory=dict)
    daily_volume_mean: float = 0.0
    daily_volume_std: float = 1.0
    median_inter_event_minutes: float = 30.0
    common_transitions: Dict[str, float] = field(default_factory=dict)
    first_seen: str = ""
    last_seen: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UserBehaviorProfile":
        return cls(**data)

    def top_resources(self, n: int = 5) -> List[tuple[str, float]]:
        return sorted(self.resource_frequencies.items(), key=lambda x: x[1], reverse=True)[:n]

    def top_machines(self, n: int = 5) -> List[tuple[str, float]]:
        return sorted(self.machine_frequencies.items(), key=lambda x: x[1], reverse=True)[:n]

    def usual_hours_list(self, threshold: float = 0.03) -> List[int]:
        return sorted(int(h) for h, p in self.hour_distribution.items() if p >= threshold)

    def summary(self) -> Dict[str, Any]:
        return {
            "user_id": self.user_id,
            "event_count": self.event_count,
            "distinct_days": self.distinct_days,
            "is_mature": self.is_mature,
            "baseline_frozen": self.baseline_frozen,
            "usual_hours": self.usual_hours_list(),
            "top_resources": self.top_resources(5),
            "top_machines": self.top_machines(3),
            "daily_volume_mean": round(self.daily_volume_mean, 2),
            "daily_volume_std": round(self.daily_volume_std, 2),
            "median_inter_event_minutes": round(self.median_inter_event_minutes, 2),
            "first_seen": self.first_seen,
            "last_seen": self.last_seen,
        }


def _normalized_counts(series: pd.Series) -> Dict[str, float]:
    if series.empty:
        return {}
    vc = series.astype(str).value_counts(normalize=True)
    return {str(k): round(float(v), 6) for k, v in vc.items()}


def build_user_profile(
    user_id: str,
    user_df: pd.DataFrame,
    config: Optional[Dict[str, Any]] = None,
    baseline_frozen: bool = False,
) -> UserBehaviorProfile:
    """Build a behavioral profile from a user's historical events."""
    cfg = {**BEHAVIORAL_MEMORY_CONFIG, **(config or {})}
    df = user_df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").reset_index(drop=True)

    event_count = len(df)
    if event_count == 0:
        return UserBehaviorProfile(user_id=user_id, baseline_frozen=baseline_frozen)

    df["_hour"] = df["timestamp"].dt.hour.astype(str)
    df["_date"] = df["timestamp"].dt.date

    distinct_days = int(df["_date"].nunique())
    is_mature = (
        event_count >= int(cfg["min_learning_events"])
        and distinct_days >= int(cfg["min_learning_days"])
    )

    hour_dist = _normalized_counts(df["_hour"])
    login_df = df[df["event_type"] == "login"]
    login_hour_dist = _normalized_counts(login_df["_hour"]) if not login_df.empty else hour_dist

    daily_counts = df.groupby("_date").size().astype(float)
    daily_mean = float(daily_counts.mean())
    daily_std = float(daily_counts.std(ddof=0)) if len(daily_counts) > 1 else max(1.0, daily_mean * 0.25)
    daily_std = max(daily_std, 1.0)

    diffs = df["timestamp"].diff().dt.total_seconds().dropna() / 60.0
    # Filter out overnight gaps (> 8 hours) when computing active inter-event cadence
    active_diffs = diffs[diffs <= 480.0]
    median_gap = float(active_diffs.median()) if not active_diffs.empty else 30.0

    # Event-type transitions
    transitions: Dict[str, int] = {}
    etypes = df["event_type"].tolist()
    for a, b in zip(etypes[:-1], etypes[1:]):
        key = f"{a}->{b}"
        transitions[key] = transitions.get(key, 0) + 1
    total_trans = sum(transitions.values())
    trans_probs = (
        {k: round(v / total_trans, 6) for k, v in transitions.items()}
        if total_trans > 0
        else {}
    )

    return UserBehaviorProfile(
        user_id=user_id,
        event_count=event_count,
        distinct_days=distinct_days,
        is_mature=is_mature,
        baseline_frozen=baseline_frozen,
        hour_distribution=hour_dist,
        login_hour_distribution=login_hour_dist,
        resource_frequencies=_normalized_counts(df["resource"]),
        machine_frequencies=_normalized_counts(df["machine_id"]),
        event_type_frequencies=_normalized_counts(df["event_type"]),
        daily_volume_mean=round(daily_mean, 4),
        daily_volume_std=round(daily_std, 4),
        median_inter_event_minutes=round(median_gap, 4),
        common_transitions=trans_probs,
        first_seen=df["timestamp"].iloc[0].strftime("%Y-%m-%d %H:%M:%S"),
        last_seen=df["timestamp"].iloc[-1].strftime("%Y-%m-%d %H:%M:%S"),
    )


def build_global_fallback_profile(events_df: pd.DataFrame) -> UserBehaviorProfile:
    """Build an aggregate fallback profile for users with insufficient history."""
    profile = build_user_profile("__global_fallback__", events_df)
    profile.is_mature = False
    return profile


def _blend_distributions(
    old_dist: Dict[str, float],
    new_dist: Dict[str, float],
    alpha: float,
) -> Dict[str, float]:
    """Conservatively blend two probability distributions using EMA weight alpha."""
    keys = set(old_dist.keys()) | set(new_dist.keys())
    blended = {}
    for k in keys:
        val = (1.0 - alpha) * old_dist.get(k, 0.0) + alpha * new_dist.get(k, 0.0)
        if val > 1e-5:
            blended[k] = round(val, 6)
    total = sum(blended.values())
    if total > 0:
        blended = {k: round(v / total, 6) for k, v in blended.items()}
    return blended


def update_profile_conservatively(
    profile: UserBehaviorProfile,
    new_events_df: pd.DataFrame,
    ema_alpha: float = 0.10,
    config: Optional[Dict[str, Any]] = None,
) -> UserBehaviorProfile:
    """
    Update an existing profile conservatively using newly observed legitimate events.
    If baseline_frozen is True, returns the profile unchanged.
    """
    if profile.baseline_frozen or new_events_df.empty:
        return profile

    cfg = {**BEHAVIORAL_MEMORY_CONFIG, **(config or {})}
    new_prof = build_user_profile(profile.user_id, new_events_df, config=cfg)

    total_events = profile.event_count + new_prof.event_count
    total_days = profile.distinct_days + new_prof.distinct_days
    is_mature = (
        total_events >= int(cfg["min_learning_events"])
        and total_days >= int(cfg["min_learning_days"])
    )

    return UserBehaviorProfile(
        user_id=profile.user_id,
        event_count=total_events,
        distinct_days=total_days,
        is_mature=is_mature,
        baseline_frozen=profile.baseline_frozen,
        hour_distribution=_blend_distributions(
            profile.hour_distribution, new_prof.hour_distribution, ema_alpha
        ),
        login_hour_distribution=_blend_distributions(
            profile.login_hour_distribution, new_prof.login_hour_distribution, ema_alpha
        ),
        resource_frequencies=_blend_distributions(
            profile.resource_frequencies, new_prof.resource_frequencies, ema_alpha
        ),
        machine_frequencies=_blend_distributions(
            profile.machine_frequencies, new_prof.machine_frequencies, ema_alpha
        ),
        event_type_frequencies=_blend_distributions(
            profile.event_type_frequencies, new_prof.event_type_frequencies, ema_alpha
        ),
        daily_volume_mean=round(
            (1.0 - ema_alpha) * profile.daily_volume_mean + ema_alpha * new_prof.daily_volume_mean,
            4,
        ),
        daily_volume_std=round(
            max(1.0, (1.0 - ema_alpha) * profile.daily_volume_std + ema_alpha * new_prof.daily_volume_std),
            4,
        ),
        median_inter_event_minutes=round(
            (1.0 - ema_alpha) * profile.median_inter_event_minutes
            + ema_alpha * new_prof.median_inter_event_minutes,
            4,
        ),
        common_transitions=_blend_distributions(
            profile.common_transitions, new_prof.common_transitions, ema_alpha
        ),
        first_seen=profile.first_seen or new_prof.first_seen,
        last_seen=new_prof.last_seen or profile.last_seen,
    )


def compare_event_to_profile(
    event_row: pd.Series | Dict[str, Any],
    profile: Optional[UserBehaviorProfile],
    fallback_profile: Optional[UserBehaviorProfile] = None,
    config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compare a single event against a user's behavioral profile (or fallback)."""
    cfg = {**BEHAVIORAL_MEMORY_CONFIG, **(config or {})}
    active_profile = profile
    used_fallback = False

    if active_profile is None or not active_profile.is_mature:
        if active_profile is None and fallback_profile is not None:
            active_profile = fallback_profile
            used_fallback = True
        elif active_profile is not None and not active_profile.is_mature:
            used_fallback = True

    if active_profile is None or active_profile.event_count == 0:
        return {
            "hour_prob": 0.05,
            "resource_prob": 0.05,
            "machine_prob": 0.05,
            "event_type_prob": 0.10,
            "is_unusual_hour": False,
            "is_rare_resource": False,
            "is_unusual_machine": False,
            "confidence": "Low (No Profile)",
            "used_fallback": True,
        }

    ts = pd.to_datetime(event_row["timestamp"])
    hour_key = str(ts.hour)
    resource = str(event_row.get("resource", "unspecified"))
    machine = str(event_row.get("machine_id", "unknown_machine"))
    etype = str(event_row.get("event_type", "resource_access"))

    hour_dist = (
        active_profile.login_hour_distribution
        if etype == "login" and active_profile.login_hour_distribution
        else active_profile.hour_distribution
    )

    hour_prob = float(hour_dist.get(hour_key, 0.0))
    resource_prob = float(active_profile.resource_frequencies.get(resource, 0.0))
    machine_prob = float(active_profile.machine_frequencies.get(machine, 0.0))
    etype_prob = float(active_profile.event_type_frequencies.get(etype, 0.0))

    return {
        "hour_prob": hour_prob,
        "resource_prob": resource_prob,
        "machine_prob": machine_prob,
        "event_type_prob": etype_prob,
        "is_unusual_hour": hour_prob < float(cfg["unusual_hour_threshold"]),
        "is_rare_resource": resource_prob < float(cfg["rare_resource_threshold"]),
        "is_unusual_machine": machine_prob < float(cfg["rare_machine_threshold"]),
        "confidence": "Low (Insufficient History)" if used_fallback else "High",
        "used_fallback": used_fallback,
    }


@dataclass
class ComputerBehaviorProfile:
    """Stores learned historical authentication and usage patterns for a computer/host."""

    computer_id: str
    event_count: int = 0
    distinct_users: int = 0
    distinct_days: int = 0
    user_frequencies: Dict[str, float] = field(default_factory=dict)
    hour_distribution: Dict[str, float] = field(default_factory=dict)
    daily_volume_mean: float = 0.0
    daily_volume_std: float = 1.0
    first_seen: str = ""
    last_seen: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ComputerBehaviorProfile":
        return cls(**data)

    def top_users(self, n: int = 5) -> List[tuple[str, float]]:
        return sorted(self.user_frequencies.items(), key=lambda x: x[1], reverse=True)[:n]


def build_computer_profile(
    computer_id: str,
    comp_df: pd.DataFrame,
) -> ComputerBehaviorProfile:
    """Build a behavioral profile from a computer's historical authentication events."""
    df = comp_df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").reset_index(drop=True)

    event_count = len(df)
    if event_count == 0:
        return ComputerBehaviorProfile(computer_id=computer_id)

    df["_hour"] = df["timestamp"].dt.hour.astype(str)
    df["_date"] = df["timestamp"].dt.date

    distinct_users = int(df["user_id"].nunique())
    distinct_days = int(df["_date"].nunique())

    daily_counts = df.groupby("_date").size().astype(float)
    daily_mean = float(daily_counts.mean())
    daily_std = float(daily_counts.std(ddof=0)) if len(daily_counts) > 1 else max(1.0, daily_mean * 0.25)
    daily_std = max(daily_std, 1.0)

    return ComputerBehaviorProfile(
        computer_id=computer_id,
        event_count=event_count,
        distinct_users=distinct_users,
        distinct_days=distinct_days,
        user_frequencies=_normalized_counts(df["user_id"]),
        hour_distribution=_normalized_counts(df["_hour"]),
        daily_volume_mean=round(daily_mean, 4),
        daily_volume_std=round(daily_std, 4),
        first_seen=df["timestamp"].iloc[0].strftime("%Y-%m-%d %H:%M:%S"),
        last_seen=df["timestamp"].iloc[-1].strftime("%Y-%m-%d %H:%M:%S"),
    )
