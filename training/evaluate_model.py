"""Executable evaluation script comparing CYBER ECHO ML + Rules vs Rule-Only baseline."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict

import pandas as pd
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score

from config.settings import (
    DEFAULT_MODEL_PATH,
    DEFAULT_SYNTHETIC_CSV,
    DEFAULT_SYNTHETIC_GROUND_TRUTH,
)
from modules.ingestion.loader import ingest_events
from modules.pipeline import CyberEchoPipeline
from training.generate_data import save_synthetic_dataset


def _compute_metrics(y_true: pd.Series, y_pred: pd.Series) -> Dict[str, Any]:
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0
    return {
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "false_positive_rate": round(fpr, 4),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def evaluate_pipeline(
    data_path: Path = DEFAULT_SYNTHETIC_CSV,
    labels_path: Path = DEFAULT_SYNTHETIC_GROUND_TRUTH,
    model_path: Path = DEFAULT_MODEL_PATH,
) -> Dict[str, Any]:
    """
    Evaluate CYBER ECHO strictly on the held-out test split (no data leakage).
    """
    if not Path(data_path).exists() or not Path(labels_path).exists():
        save_synthetic_dataset(events_path=data_path, labels_path=labels_path)

    clean_df, val_res, _, _ = ingest_events(data_path, file_format="csv")
    if not val_res.is_valid:
        raise RuntimeError(f"Validation failed: {val_res.errors}")

    truth_df = pd.read_csv(labels_path)
    merged_truth = clean_df[["event_id"]].merge(truth_df, on="event_id", how="inner")

    train_ids = set(merged_truth[merged_truth["split"] == "train"]["event_id"])
    test_ids = set(merged_truth[merged_truth["split"] == "test"]["event_id"])

    train_df = clean_df[clean_df["event_id"].isin(train_ids)].copy()
    test_df = clean_df[clean_df["event_id"].isin(test_ids)].copy()

    # Use an isolated temporary DB path so evaluation does not overwrite live app DB
    eval_db = Path(model_path).parent / "_eval_temp.db"
    pipeline = CyberEchoPipeline(db_path=eval_db, model_path=model_path)
    pipeline.learn_baseline(train_df, freeze_baseline=True)
    detector = pipeline.train_model(train_df, save_model=True)

    result = pipeline.evaluate_events(test_df, detector=detector, persist=False, mode="evaluation")
    eval_df = result.events_df.merge(
        merged_truth[["event_id", "is_anomaly", "scenario_id"]].rename(
            columns={"is_anomaly": "true_anomaly"}
        ),
        on="event_id",
        how="inner",
    )

    y_true = eval_df["true_anomaly"].astype(int)
    y_pred_cyber_echo = eval_df["is_anomaly"].astype(int)
    y_pred_rules_only = (eval_df["rule_score"] >= 0.45).astype(int)
    y_pred_ml_only = (eval_df["ml_score"] >= 0.55).astype(int)

    # Sequence correlation detection rate
    true_scenarios = set(
        eval_df[eval_df["true_anomaly"] == 1]["scenario_id"].unique()
    ) - {"normal"}
    detected_scenario_events = eval_df[
        (eval_df["true_anomaly"] == 1) & (eval_df["sequence_id"] != "")
    ]
    detected_scenarios = set(detected_scenario_events["scenario_id"].unique())

    report = {
        "test_events": int(len(eval_df)),
        "true_anomalies": int(y_true.sum()),
        "cyber_echo_combined": _compute_metrics(y_true, y_pred_cyber_echo),
        "isolation_forest_only": _compute_metrics(y_true, y_pred_ml_only),
        "rule_based_baseline": _compute_metrics(y_true, y_pred_rules_only),
        "correlation_performance": {
            "total_injected_scenarios": len(true_scenarios),
            "scenarios_correlated": len(detected_scenarios),
            "scenario_recall": round(
                len(detected_scenarios) / len(true_scenarios), 4
            ) if true_scenarios else 0.0,
            "sequences_generated": len(result.sequences),
        },
        "limitation_note": (
            "Metrics are measured on a controlled synthetic dataset and do not "
            "by themselves demonstrate real-world enterprise detection effectiveness."
        ),
    }

    if eval_db.exists():
        eval_db.unlink()
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate CYBER ECHO on synthetic test split.")
    parser.add_argument("--data", type=Path, default=DEFAULT_SYNTHETIC_CSV)
    parser.add_argument("--labels", type=Path, default=DEFAULT_SYNTHETIC_GROUND_TRUTH)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL_PATH)
    args = parser.parse_args()

    report = evaluate_pipeline(
        data_path=args.data, labels_path=args.labels, model_path=args.model
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
