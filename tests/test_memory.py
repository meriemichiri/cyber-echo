"""Tests for Behavioral Memory Engine and SQLite persistence."""

from __future__ import annotations

import pandas as pd

from modules.memory.profile_manager import ProfileManager
from modules.memory.profiler import compare_event_to_profile


def test_profile_building_persistence_and_comparison(temp_db, synthetic_pair) -> None:
    events_df, truth_df = synthetic_pair
    train_ids = set(truth_df[truth_df["split"] == "train"]["event_id"])
    train_df = events_df[events_df["event_id"].isin(train_ids)].copy()

    pm = ProfileManager(db_path=temp_db)
    profiles = pm.build_profiles(train_df, freeze_baseline=True)

    assert "alice.chen" in profiles
    alice = profiles["alice.chen"]
    assert alice.is_mature
    assert alice.baseline_frozen
    assert alice.event_count > 15

    # Reload from SQLite in a fresh ProfileManager instance
    pm2 = ProfileManager(db_path=temp_db)
    reloaded = pm2.get_profile("alice.chen")
    assert reloaded is not None
    assert reloaded.event_count == alice.event_count

    # Compare normal vs unusual event
    unusual_evt = {
        "timestamp": "2026-12-09 02:15:00",
        "user_id": "alice.chen",
        "machine_id": "WS-UNKNOWN-99",
        "event_type": "login",
        "resource": "iam_policies",
    }
    comp = pm2.compare_event(unusual_evt)
    assert comp["is_unusual_hour"] is True
    assert comp["is_unusual_machine"] is True
    assert comp["is_rare_resource"] is True
    assert comp["confidence"] == "High"


def test_conservative_update_and_freeze(temp_db, synthetic_pair) -> None:
    events_df, truth_df = synthetic_pair
    train_ids = set(truth_df[truth_df["split"] == "train"]["event_id"])
    train_df = events_df[events_df["event_id"].isin(train_ids)].copy()

    pm = ProfileManager(db_path=temp_db)
    pm.build_profiles(train_df, freeze_baseline=True)
    before_count = pm.get_profile("alice.chen").event_count

    # Frozen baseline must not update
    pm.set_freeze_baseline(True)
    new_ev = train_df[train_df["user_id"] == "alice.chen"].head(3).copy()
    pm.update_profiles(new_ev)
    assert pm.get_profile("alice.chen").event_count == before_count

    # Unfrozen baseline updates conservatively
    pm.set_freeze_baseline(False)
    pm.update_profiles(new_ev, ema_alpha=0.10)
    assert pm.get_profile("alice.chen").event_count == before_count + 3


def test_fallback_for_unknown_user(temp_db, synthetic_pair) -> None:
    events_df, _ = synthetic_pair
    pm = ProfileManager(db_path=temp_db)
    pm.build_profiles(events_df.head(50))

    comp = compare_event_to_profile(
        {
            "timestamp": "2026-12-09 03:00:00",
            "user_id": "new.intern",
            "machine_id": "WS-NEW-01",
            "event_type": "login",
            "resource": "wiki",
        },
        profile=None,
        fallback_profile=pm.fallback_profile,
    )
    assert comp["used_fallback"] is True
    assert "Low" in comp["confidence"]
