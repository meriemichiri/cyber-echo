"""Tests for feature engineering, Isolation Forest, behavioral rules, and risk scoring."""

from __future__ import annotations

import pandas as pd

from modules.detection.behavioral_rules import evaluate_behavioral_rules
from modules.detection.features import FEATURE_COLUMNS, extract_features
from modules.detection.isolation_forest import AnomalyDetector
from modules.detection.risk_scoring import compute_risk_scores, risk_level_from_score
from modules.memory.profile_manager import ProfileManager


def test_features_and_isolation_forest_lifecycle(temp_db, temp_model, synthetic_pair) -> None:
    events_df, truth_df = synthetic_pair
    train_ids = set(truth_df[truth_df["split"] == "train"]["event_id"])
    test_ids = set(truth_df[truth_df["split"] == "test"]["event_id"])

    train_df = events_df[events_df["event_id"].isin(train_ids)].copy()
    test_df = events_df[events_df["event_id"].isin(test_ids)].copy()

    pm = ProfileManager(db_path=temp_db)
    pm.build_profiles(train_df)

    train_feats = extract_features(train_df, pm.profiles, pm.fallback_profile)
    assert list(train_feats.columns) == FEATURE_COLUMNS
    assert len(train_feats) == len(train_df)

    detector = AnomalyDetector(contamination=0.05)
    detector.fit(train_feats)
    assert detector.is_fitted
    detector.save(temp_model)

    reloaded = AnomalyDetector.load(temp_model)
    test_feats = extract_features(test_df, pm.profiles, pm.fallback_profile)
    preds = reloaded.predict(test_feats)
    assert len(preds) == len(test_df)
    assert (preds["ml_score"] >= 0.0).all() and (preds["ml_score"] <= 1.0).all()


def test_insufficient_training_data_fallback() -> None:
    tiny_feats = pd.DataFrame(
        [{col: 0.0 for col in FEATURE_COLUMNS} for _ in range(3)]
    )
    detector = AnomalyDetector()
    detector.fit(tiny_feats)
    assert not detector.is_fitted
    assert detector.insufficient_data

    preds = detector.predict(tiny_feats)
    assert len(preds) == 3


def test_behavioral_rules_and_risk_scoring(temp_db, synthetic_pair) -> None:
    events_df, truth_df = synthetic_pair
    train_ids = set(truth_df[truth_df["split"] == "train"]["event_id"])
    test_ids = set(truth_df[truth_df["split"] == "test"]["event_id"])
    train_df = events_df[events_df["event_id"].isin(train_ids)].copy()
    test_df = events_df[events_df["event_id"].isin(test_ids)].copy()

    pm = ProfileManager(db_path=temp_db)
    pm.build_profiles(train_df)
    test_feats = extract_features(test_df, pm.profiles, pm.fallback_profile)

    rule_res = evaluate_behavioral_rules(test_df, test_feats, pm.profiles, pm.fallback_profile)
    assert len(rule_res) == len(test_df)

    risk_df = compute_risk_scores(
        test_df,
        ml_scores=pd.Series(0.8, index=test_df.index),
        rule_scores=rule_res["rule_score"],
        correlation_scores=pd.Series(0.5, index=test_df.index),
    )
    assert (risk_df["risk_score"] >= 0.0).all() and (risk_df["risk_score"] <= 100.0).all()
    assert risk_level_from_score(85.0) == "Critical"
    assert risk_level_from_score(65.0) == "High"
    assert risk_level_from_score(40.0) == "Medium"
    assert risk_level_from_score(10.0) == "Low"
