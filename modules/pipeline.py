"""End-to-end orchestration pipeline for CYBER ECHO."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import networkx as nx
import pandas as pd

from config.settings import (
    DEFAULT_DB_PATH,
    DEFAULT_MODEL_PATH,
    DEFAULT_SYNTHETIC_CSV,
    ML_CONFIG,
)
from database.db import init_db, record_pipeline_run, upsert_events
from modules.alerts.alert_manager import AlertManager, generate_alerts
from modules.correlation.correlation_engine import CorrelatedSequence, correlate_events
from modules.correlation.event_graph import build_event_graph
from modules.detection.behavioral_rules import evaluate_behavioral_rules
from modules.detection.features import extract_features
from modules.detection.isolation_forest import AnomalyDetector
from modules.detection.risk_scoring import compute_risk_scores
from modules.ingestion.lanl_bz2 import LANLIngestionStats, ingest_lanl_bz2
from modules.ingestion.loader import ingest_events
from modules.memory.profile_manager import ProfileManager
from training.generate_data import save_synthetic_dataset


@dataclass
class PipelineResult:
    """Summary and outputs of a full detection pipeline run."""

    events_df: pd.DataFrame
    feature_df: pd.DataFrame
    sequences: List[CorrelatedSequence]
    alerts: List[Dict[str, Any]]
    graph: nx.Graph
    anomalies_detected: int


class CyberEchoPipeline:
    """Coordinates ingestion, behavioral memory, ML detection, correlation, and alerting."""

    def __init__(
        self,
        db_path: Path = DEFAULT_DB_PATH,
        model_path: Path = DEFAULT_MODEL_PATH,
    ) -> None:
        self.db_path = Path(db_path)
        self.model_path = Path(model_path)
        init_db(self.db_path)
        self.profile_manager = ProfileManager(db_path=self.db_path)
        self.alert_manager = AlertManager(db_path=self.db_path)

    def learn_baseline(
        self,
        baseline_df: pd.DataFrame,
        freeze_baseline: bool = False,
        dataset_source: str = "synthetic",
    ) -> ProfileManager:
        """Build and persist behavioral profiles from clean historical baseline events."""
        self.profile_manager.build_profiles(
            baseline_df,
            freeze_baseline=freeze_baseline,
            dataset_source=dataset_source,
        )
        return self.profile_manager

    def train_model(
        self,
        baseline_df: pd.DataFrame,
        contamination: float = float(ML_CONFIG["contamination"]),
        save_model: bool = True,
    ) -> AnomalyDetector:
        """Extract features from baseline events and train the Isolation Forest model."""
        if not self.profile_manager.profiles:
            self.learn_baseline(baseline_df)

        feat_df = extract_features(
            baseline_df,
            profiles=self.profile_manager.profiles,
            fallback_profile=self.profile_manager.fallback_profile,
        )
        detector = AnomalyDetector(contamination=contamination)
        detector.fit(feat_df)
        if save_model:
            detector.save(self.model_path)
        return detector

    def evaluate_events(
        self,
        events_df: pd.DataFrame,
        detector: Optional[AnomalyDetector] = None,
        persist: bool = True,
        mode: str = "monitoring",
        dataset_source: str = "synthetic",
    ) -> PipelineResult:
        """Run full detection, correlation, risk scoring, and alerting on events_df."""
        if events_df.empty:
            return PipelineResult(
                events_df=events_df,
                feature_df=pd.DataFrame(),
                sequences=[],
                alerts=[],
                graph=nx.Graph(),
                anomalies_detected=0,
            )

        events_df = events_df.copy()
        events_df["timestamp"] = pd.to_datetime(events_df["timestamp"])
        events_df = events_df.sort_values("timestamp").reset_index(drop=True)

        if not self.profile_manager.profiles:
            self.learn_baseline(events_df)

        if detector is None:
            if self.model_path.exists():
                detector = AnomalyDetector.load(self.model_path)
            else:
                detector = self.train_model(events_df, save_model=True)

        feat_df = extract_features(
            events_df,
            profiles=self.profile_manager.profiles,
            fallback_profile=self.profile_manager.fallback_profile,
        )
        ml_res = detector.predict(feat_df)
        rule_res = evaluate_behavioral_rules(
            events_df,
            feat_df,
            profiles=self.profile_manager.profiles,
            fallback_profile=self.profile_manager.fallback_profile,
        )

        prelim = 0.55 * rule_res["rule_score"] + 0.45 * ml_res["ml_score"]
        corr_scores, seq_ids, sequences = correlate_events(events_df, prelim_scores=prelim)

        risk_df = compute_risk_scores(
            events_df,
            ml_scores=ml_res["ml_score"],
            rule_scores=rule_res["rule_score"],
            correlation_scores=corr_scores,
            ml_is_anomaly=ml_res["ml_is_anomaly"],
        )

        out_df = events_df.copy()
        out_df["ml_score"] = ml_res["ml_score"].round(4)
        out_df["rule_score"] = rule_res["rule_score"].round(4)
        out_df["correlation_score"] = corr_scores.round(4)
        out_df["risk_score"] = risk_df["risk_score"]
        out_df["risk_level"] = risk_df["risk_level"]
        out_df["is_anomaly"] = risk_df["is_anomaly"]
        out_df["detection_reasons"] = rule_res["triggered_rules"]
        out_df["sequence_id"] = seq_ids
        out_df["dataset_source"] = dataset_source

        graph = build_event_graph(out_df)
        alerts = generate_alerts(out_df, sequences, feature_df=feat_df)
        for alert in alerts:
            alert["dataset_source"] = dataset_source
        anomalies_detected = int(out_df["is_anomaly"].sum())

        if persist:
            upsert_events(out_df, db_path=self.db_path, dataset_source=dataset_source)
            self.alert_manager.persist_alerts(alerts)
            record_pipeline_run(
                run_id=f"RUN-{uuid.uuid4().hex[:8].upper()}",
                events_processed=len(out_df),
                anomalies_detected=anomalies_detected,
                alerts_generated=len(alerts),
                mode=mode,
                notes="Full detection and correlation pipeline executed.",
                db_path=self.db_path,
                dataset_source=dataset_source,
            )

        return PipelineResult(
            events_df=out_df,
            feature_df=feat_df,
            sequences=sequences,
            alerts=alerts,
            graph=graph,
            anomalies_detected=anomalies_detected,
        )

    def run_demo(
        self,
        contamination: float = float(ML_CONFIG["contamination"]),
        freeze_baseline: bool = True,
    ) -> PipelineResult:
        """
        One-click demonstration workflow:
        1. Generate/load synthetic dataset.
        2. Split first 70% chronological baseline for learning & ML training (no leakage).
        3. Evaluate full dataset and persist results to SQLite.
        """
        if not DEFAULT_SYNTHETIC_CSV.exists():
            save_synthetic_dataset()

        clean_df, val_res, _, _ = ingest_events(DEFAULT_SYNTHETIC_CSV, file_format="csv")
        if not val_res.is_valid or clean_df.empty:
            raise RuntimeError(f"Demo dataset failed validation: {val_res.errors}")

        # Split chronologically: first 7 days = baseline learning, remaining = evaluation
        clean_df["timestamp"] = pd.to_datetime(clean_df["timestamp"])
        min_ts = clean_df["timestamp"].min()
        cutoff = min_ts + pd.Timedelta(days=7)
        baseline_df = clean_df[clean_df["timestamp"] < cutoff].copy()
        if len(baseline_df) < 20:
            split_idx = int(len(clean_df) * 0.7)
            baseline_df = clean_df.iloc[:split_idx].copy()

        self.learn_baseline(baseline_df, freeze_baseline=freeze_baseline, dataset_source="synthetic")
        detector = self.train_model(baseline_df, contamination=contamination, save_model=True)
        return self.evaluate_events(
            clean_df, detector=detector, persist=True, mode="demo", dataset_source="synthetic"
        )

    def run_lanl_bz2(
        self,
        source: Path | bytes,
        chunk_size: int = 25_000,
        max_records: Optional[int] = 50_000,
        train_ratio: float = 0.70,
        contamination: float = float(ML_CONFIG["contamination"]),
        freeze_baseline: bool = True,
        persist: bool = True,
    ) -> tuple[PipelineResult, LANLIngestionStats, Dict[str, Any]]:
        """
        Stream-ingest a real LANL .bz2 authentication dataset, perform a strict
        chronological train/test split (no data leakage), build user & computer
        behavioral profiles, train Isolation Forest on the baseline split, and
        evaluate the held-out test split.
        """
        clean_df, stats = ingest_lanl_bz2(
            source=source,
            chunk_size=chunk_size,
            max_records=max_records,
        )
        if clean_df.empty:
            raise ValueError(
                f"No valid LANL authentication records found in '{stats.source_name}' "
                f"(invalid_records={stats.invalid_records})."
            )

        clean_df["timestamp"] = pd.to_datetime(clean_df["timestamp"])
        clean_df = clean_df.sort_values("timestamp", kind="mergesort").reset_index(drop=True)

        split_idx = max(20, int(len(clean_df) * train_ratio))
        if split_idx >= len(clean_df):
            split_idx = max(1, len(clean_df) - 1)

        train_df = clean_df.iloc[:split_idx].copy()
        test_df = clean_df.iloc[split_idx:].copy()

        self.learn_baseline(train_df, freeze_baseline=freeze_baseline, dataset_source="lanl")
        lanl_model_path = self.model_path.parent / "isolation_forest_lanl.joblib"
        detector = self.train_model(train_df, contamination=contamination, save_model=False)
        detector.save(lanl_model_path)

        result = self.evaluate_events(
            test_df,
            detector=detector,
            persist=persist,
            mode="lanl_bz2_eval",
            dataset_source="lanl",
        )

        sev_dist = (
            result.events_df[result.events_df["is_anomaly"] == 1]["risk_level"]
            .value_counts()
            .to_dict()
        )
        report = {
            "dataset_source": "lanl",
            "is_real_dataset": True,
            "valid_records": stats.valid_records,
            "invalid_records": stats.invalid_records,
            "chunks_processed": stats.chunks_processed,
            "train_events": len(train_df),
            "test_events": len(test_df),
            "distinct_users": int(clean_df["user_id"].nunique()),
            "distinct_computers": int(clean_df["machine_id"].nunique()),
            "train_period": {
                "start": str(train_df["timestamp"].min()),
                "end": str(train_df["timestamp"].max()),
            },
            "test_period": {
                "start": str(test_df["timestamp"].min()),
                "end": str(test_df["timestamp"].max()),
            },
            "anomalies_detected": result.anomalies_detected,
            "anomaly_distribution": {str(k): int(v) for k, v in sev_dist.items()},
            "alerts_generated": len(result.alerts),
            "ground_truth_available": False,
            "note": (
                "LANL authentication records do not include confirmed attack labels; "
                "detected anomalies are behavioral indicators for analyst review, not confirmed attacks."
            ),
        }
        return result, stats, report
