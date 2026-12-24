"""High-level Behavioral Memory manager backed by SQLite persistence."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from config.settings import BEHAVIORAL_MEMORY_CONFIG, DEFAULT_DB_PATH
from database.db import (
    load_all_computer_profiles,
    load_all_profiles,
    load_computer_profile,
    load_user_profile,
    save_computer_profile,
    save_user_profile,
)
from modules.memory.profiler import (
    ComputerBehaviorProfile,
    UserBehaviorProfile,
    build_computer_profile,
    build_global_fallback_profile,
    build_user_profile,
    compare_event_to_profile,
    update_profile_conservatively,
)


class ProfileManager:
    """Manages learning, monitoring, updating, and persisting user & computer behavioral profiles."""

    def __init__(
        self,
        db_path: Path = DEFAULT_DB_PATH,
        config: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.config = {**BEHAVIORAL_MEMORY_CONFIG, **(config or {})}
        self.profiles: Dict[str, UserBehaviorProfile] = {}
        self.computer_profiles: Dict[str, ComputerBehaviorProfile] = {}
        self.fallback_profile: Optional[UserBehaviorProfile] = None
        self.load_profiles()

    def load_profiles(self) -> Dict[str, UserBehaviorProfile]:
        """Load all persisted user and computer profiles from SQLite."""
        raw = load_all_profiles(self.db_path)
        self.profiles = {
            uid: UserBehaviorProfile.from_dict(data)
            for uid, data in raw.items()
            if uid != "__global_fallback__"
        }
        if "__global_fallback__" in raw:
            self.fallback_profile = UserBehaviorProfile.from_dict(raw["__global_fallback__"])

        raw_comp = load_all_computer_profiles(self.db_path)
        self.computer_profiles = {
            cid: ComputerBehaviorProfile.from_dict(data)
            for cid, data in raw_comp.items()
        }
        return self.profiles

    def build_profiles(
        self,
        events_df: pd.DataFrame,
        freeze_baseline: bool = False,
        dataset_source: str = "synthetic",
    ) -> Dict[str, UserBehaviorProfile]:
        """Build and persist behavioral profiles for all users and computers in events_df."""
        if events_df.empty:
            return self.profiles

        self.fallback_profile = build_global_fallback_profile(events_df)
        save_user_profile(
            self.fallback_profile.to_dict(),
            self.db_path,
            dataset_source=dataset_source,
        )

        for user_id, user_df in events_df.groupby("user_id"):
            uid = str(user_id)
            profile = build_user_profile(
                uid,
                user_df,
                config=self.config,
                baseline_frozen=freeze_baseline,
            )
            self.profiles[uid] = profile
            save_user_profile(profile.to_dict(), self.db_path, dataset_source=dataset_source)

        if "machine_id" in events_df.columns:
            for comp_id, comp_df in events_df.groupby("machine_id"):
                cid = str(comp_id)
                cprof = build_computer_profile(cid, comp_df)
                self.computer_profiles[cid] = cprof
                save_computer_profile(
                    cprof.to_dict(),
                    self.db_path,
                    dataset_source=dataset_source,
                )

        return self.profiles

    def update_profiles(
        self,
        legitimate_events_df: pd.DataFrame,
        ema_alpha: Optional[float] = None,
    ) -> Dict[str, UserBehaviorProfile]:
        """Conservatively update profiles using verified normal events."""
        if legitimate_events_df.empty or self.config.get("freeze_baseline", False):
            return self.profiles

        alpha = float(ema_alpha if ema_alpha is not None else self.config["ema_alpha"])
        for user_id, user_df in legitimate_events_df.groupby("user_id"):
            uid = str(user_id)
            if uid in self.profiles:
                updated = update_profile_conservatively(
                    self.profiles[uid], user_df, ema_alpha=alpha, config=self.config
                )
            else:
                updated = build_user_profile(uid, user_df, config=self.config)
            self.profiles[uid] = updated
            save_user_profile(updated.to_dict(), self.db_path)

        return self.profiles

    def set_freeze_baseline(self, freeze: bool) -> None:
        """Freeze or unfreeze all stored user baselines."""
        self.config["freeze_baseline"] = freeze
        for uid, prof in self.profiles.items():
            prof.baseline_frozen = freeze
            save_user_profile(prof.to_dict(), self.db_path)

    def get_profile(self, user_id: str) -> Optional[UserBehaviorProfile]:
        """Retrieve a user's profile from memory or SQLite."""
        if user_id in self.profiles:
            return self.profiles[user_id]
        raw = load_user_profile(user_id, self.db_path)
        if raw:
            prof = UserBehaviorProfile.from_dict(raw)
            self.profiles[user_id] = prof
            return prof
        return None

    def compare_event(self, event_row: pd.Series | Dict[str, Any]) -> Dict[str, Any]:
        """Compare an event against the corresponding user profile (or fallback)."""
        uid = str(event_row.get("user_id", ""))
        prof = self.get_profile(uid)
        return compare_event_to_profile(
            event_row,
            profile=prof,
            fallback_profile=self.fallback_profile,
            config=self.config,
        )

    def export_summaries(self) -> List[Dict[str, Any]]:
        """Export human-readable summaries of all user profiles."""
        return [prof.summary() for prof in self.profiles.values()]
