"""Reproducible CLI workflow for training and evaluating CYBER ECHO on the real LANL BZ2 dataset."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Optional

from config.settings import DEFAULT_DB_PATH, DEFAULT_LANL_BZ2_PATH, DEFAULT_MODEL_PATH, ML_CONFIG
from modules.pipeline import CyberEchoPipeline


def run_lanl_evaluation(
    bz2_path: Path = DEFAULT_LANL_BZ2_PATH,
    db_path: Path = DEFAULT_DB_PATH,
    model_path: Path = DEFAULT_MODEL_PATH,
    chunk_size: int = 25_000,
    max_records: Optional[int] = 50_000,
    train_ratio: float = 0.70,
    contamination: float = float(ML_CONFIG["contamination"]),
    persist: bool = True,
) -> dict:
    pipeline = CyberEchoPipeline(db_path=db_path, model_path=model_path)
    _, _, report = pipeline.run_lanl_bz2(
        source=bz2_path,
        chunk_size=chunk_size,
        max_records=max_records,
        train_ratio=train_ratio,
        contamination=contamination,
        freeze_baseline=True,
        persist=persist,
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ingest, train, and evaluate CYBER ECHO on lanl-auth-dataset-1-00.bz2"
    )
    parser.add_argument("--bz2", type=Path, default=DEFAULT_LANL_BZ2_PATH)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--chunk-size", type=int, default=25_000)
    parser.add_argument(
        "--max-records",
        type=int,
        default=50_000,
        help="Max records to stream (set 0 for full file).",
    )
    parser.add_argument("--train-ratio", type=float, default=0.70)
    parser.add_argument("--contamination", type=float, default=float(ML_CONFIG["contamination"]))
    parser.add_argument("--no-persist", action="store_true")
    args = parser.parse_args()

    max_rec = None if args.max_records <= 0 else args.max_records
    report = run_lanl_evaluation(
        bz2_path=args.bz2,
        db_path=args.db,
        chunk_size=args.chunk_size,
        max_records=max_rec,
        train_ratio=args.train_ratio,
        contamination=args.contamination,
        persist=not args.no_persist,
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
