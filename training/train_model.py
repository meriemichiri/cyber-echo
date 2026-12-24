"""Executable script to train CYBER ECHO behavioral profiles and Isolation Forest."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from config.settings import (
    DEFAULT_MODEL_PATH,
    DEFAULT_SYNTHETIC_CSV,
    ML_CONFIG,
)
from modules.ingestion.loader import ingest_events
from modules.pipeline import CyberEchoPipeline
from training.generate_data import save_synthetic_dataset


def train_pipeline(
    data_path: Path = DEFAULT_SYNTHETIC_CSV,
    model_path: Path = DEFAULT_MODEL_PATH,
    contamination: float = float(ML_CONFIG["contamination"]),
    train_days: int = 7,
) -> None:
    """Train behavioral memory profiles and Isolation Forest on clean baseline data."""
    if not Path(data_path).exists():
        print(f"Dataset not found at {data_path}. Generating synthetic dataset...")
        save_synthetic_dataset()

    clean_df, val_res, warnings, _ = ingest_events(data_path, file_format="csv")
    if not val_res.is_valid:
        raise RuntimeError(f"Validation failed: {val_res.errors}")
    for w in warnings:
        print(f"[WARNING] {w}")

    clean_df["timestamp"] = pd.to_datetime(clean_df["timestamp"])
    cutoff = clean_df["timestamp"].min() + pd.Timedelta(days=train_days)
    train_df = clean_df[clean_df["timestamp"] < cutoff].copy()
    if train_df.empty:
        split_idx = int(len(clean_df) * 0.7)
        train_df = clean_df.iloc[:split_idx].copy()

    pipeline = CyberEchoPipeline(model_path=model_path)
    pipeline.learn_baseline(train_df, freeze_baseline=True)
    detector = pipeline.train_model(train_df, contamination=contamination, save_model=True)

    print(f"Trained profiles for {len(pipeline.profile_manager.profiles)} users on {len(train_df)} baseline events.")
    print(f"Isolation Forest model saved -> {model_path}")
    print(f"Model metadata: {detector.metadata}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Train CYBER ECHO Isolation Forest model.")
    parser.add_argument("--data", type=Path, default=DEFAULT_SYNTHETIC_CSV)
    parser.add_argument("--model-out", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--contamination", type=float, default=float(ML_CONFIG["contamination"]))
    parser.add_argument("--train-days", type=int, default=7)
    args = parser.parse_args()
    train_pipeline(
        data_path=args.data,
        model_path=args.model_out,
        contamination=args.contamination,
        train_days=args.train_days,
    )


if __name__ == "__main__":
    main()
