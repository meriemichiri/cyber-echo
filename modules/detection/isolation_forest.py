"""Isolation Forest anomaly detection wrapper for CYBER ECHO."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

from config.settings import DEFAULT_MODEL_PATH, ML_CONFIG
from modules.detection.features import FEATURE_COLUMNS


class AnomalyDetector:
    """Scikit-learn Isolation Forest anomaly detector with scaling and persistence."""

    def __init__(
        self,
        contamination: float = float(ML_CONFIG["contamination"]),
        n_estimators: int = int(ML_CONFIG["n_estimators"]),
        random_state: int = int(ML_CONFIG["random_state"]),
    ) -> None:
        self.contamination = float(np.clip(contamination, 0.001, 0.49))
        self.n_estimators = int(n_estimators)
        self.random_state = int(random_state)
        self.scaler = StandardScaler()
        self.model = IsolationForest(
            contamination=self.contamination,
            n_estimators=self.n_estimators,
            max_samples=ML_CONFIG["max_samples"],
            random_state=self.random_state,
        )
        self.feature_columns: List[str] = list(FEATURE_COLUMNS)
        self.is_fitted: bool = False
        self.insufficient_data: bool = False
        self.metadata: Dict[str, Any] = {}

    def fit(self, feature_df: pd.DataFrame) -> "AnomalyDetector":
        """Train the StandardScaler and Isolation Forest on baseline feature vectors."""
        if feature_df.empty or len(feature_df) < 10:
            self.is_fitted = False
            self.insufficient_data = True
            self.metadata = {
                "trained_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                "n_samples": len(feature_df),
                "status": "insufficient_training_data",
            }
            return self

        X = feature_df[self.feature_columns].fillna(0.0).to_numpy(dtype=float)
        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled)
        self.is_fitted = True
        self.insufficient_data = False
        self.metadata = {
            "trained_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            "n_samples": int(len(feature_df)),
            "contamination": self.contamination,
            "n_estimators": self.n_estimators,
            "status": "trained",
        }
        return self

    def predict(self, feature_df: pd.DataFrame) -> pd.DataFrame:
        """
        Score events and classify them as normal (0) or potentially anomalous (1).

        Returns a DataFrame with columns:
            - ml_raw_score: IsolationForest decision_function (higher = more normal)
            - ml_score: normalized [0.0, 1.0] anomaly score (higher = more anomalous)
            - ml_is_anomaly: 1 if flagged by IsolationForest, else 0
        """
        if feature_df.empty:
            return pd.DataFrame(columns=["ml_raw_score", "ml_score", "ml_is_anomaly"])

        if not self.is_fitted:
            # Graceful fallback when training data was insufficient
            dev = feature_df.get(
                "behavioral_deviation_magnitude",
                pd.Series(np.zeros(len(feature_df))),
            ).to_numpy(dtype=float)
            is_anom = (dev >= 0.85).astype(int)
            return pd.DataFrame(
                {
                    "ml_raw_score": 0.5 - dev,
                    "ml_score": np.clip(dev, 0.0, 1.0),
                    "ml_is_anomaly": is_anom,
                },
                index=feature_df.index,
            )

        X = feature_df[self.feature_columns].fillna(0.0).to_numpy(dtype=float)
        X_scaled = self.scaler.transform(X)

        raw_scores = self.model.decision_function(X_scaled)  # >0 normal, <0 anomaly
        preds = self.model.predict(X_scaled)  # 1 normal, -1 anomaly
        is_anomaly = (preds == -1).astype(int)

        # Convert decision_function to smooth [0, 1] score using sigmoid-like mapping
        # decision_function ~ [-0.35, +0.35]; negative values map > 0.5
        norm_score = 1.0 / (1.0 + np.exp(6.0 * raw_scores))
        norm_score = np.clip(norm_score, 0.0, 1.0)

        return pd.DataFrame(
            {
                "ml_raw_score": raw_scores,
                "ml_score": norm_score,
                "ml_is_anomaly": is_anomaly,
            },
            index=feature_df.index,
        )

    def save(self, path: Path = DEFAULT_MODEL_PATH) -> Path:
        """Persist trained model, scaler, and metadata using joblib."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "scaler": self.scaler,
            "model": self.model,
            "feature_columns": self.feature_columns,
            "contamination": self.contamination,
            "n_estimators": self.n_estimators,
            "random_state": self.random_state,
            "is_fitted": self.is_fitted,
            "insufficient_data": self.insufficient_data,
            "metadata": self.metadata,
        }
        joblib.dump(payload, path)
        return path

    @classmethod
    def load(cls, path: Path = DEFAULT_MODEL_PATH) -> "AnomalyDetector":
        """Load a persisted AnomalyDetector from disk."""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Trained model not found at {path}")
        payload = joblib.load(path)
        instance = cls(
            contamination=payload["contamination"],
            n_estimators=payload["n_estimators"],
            random_state=payload["random_state"],
        )
        instance.scaler = payload["scaler"]
        instance.model = payload["model"]
        instance.feature_columns = payload["feature_columns"]
        instance.is_fitted = payload["is_fitted"]
        instance.insufficient_data = payload["insufficient_data"]
        instance.metadata = payload.get("metadata", {})
        return instance
