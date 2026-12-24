"""End-to-end integration test for CYBER ECHO pipeline and evaluation."""

from __future__ import annotations

from database.db import load_alerts, load_events
from modules.pipeline import CyberEchoPipeline
from training.evaluate_model import evaluate_pipeline
from training.generate_data import save_synthetic_dataset


def test_end_to_end_pipeline_and_evaluation(tmp_path) -> None:
    db_path = tmp_path / "e2e.db"
    model_path = tmp_path / "e2e_model.joblib"
    ev_csv = tmp_path / "demo.csv"
    lbl_csv = tmp_path / "demo_labels.csv"

    save_synthetic_dataset(events_path=ev_csv, labels_path=lbl_csv, num_days=10, train_days=7, seed=42)

    pipeline = CyberEchoPipeline(db_path=db_path, model_path=model_path)
    # Run evaluation on held-out test split
    report = evaluate_pipeline(data_path=ev_csv, labels_path=lbl_csv, model_path=model_path)

    assert report["test_events"] > 0
    assert report["true_anomalies"] == 14
    assert report["cyber_echo_combined"]["recall"] >= 0.70
    assert report["correlation_performance"]["scenarios_correlated"] >= 2

    # Run full pipeline persistence check
    import pandas as pd
    df = pd.read_csv(ev_csv)
    res = pipeline.evaluate_events(df, persist=True, mode="test_e2e")
    assert res.anomalies_detected > 0
    assert len(res.alerts) >= 2

    persisted_events = load_events(db_path=db_path)
    persisted_alerts = load_alerts(db_path=db_path)
    assert len(persisted_events) == len(df)
    assert len(persisted_alerts) == len(res.alerts)
