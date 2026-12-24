"""Shared Pytest fixtures for CYBER ECHO."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from training.generate_data import generate_synthetic_dataset


@pytest.fixture
def temp_db(tmp_path: Path) -> Path:
    return tmp_path / "test_cyber_echo.db"


@pytest.fixture
def temp_model(tmp_path: Path) -> Path:
    return tmp_path / "test_iforest.joblib"


@pytest.fixture
def synthetic_pair() -> tuple[pd.DataFrame, pd.DataFrame]:
    return generate_synthetic_dataset(num_days=8, train_days=6, seed=42)
