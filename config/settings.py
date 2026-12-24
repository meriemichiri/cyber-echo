"""Centralized configuration for the CYBER ECHO platform."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple

# Base directories
BASE_DIR: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = BASE_DIR / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"
PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"
SYNTHETIC_DATA_DIR: Path = DATA_DIR / "synthetic"
MODELS_DIR: Path = BASE_DIR / "models"
DOCS_DIR: Path = BASE_DIR / "docs"

# Persistence paths
DEFAULT_DB_PATH: Path = BASE_DIR / "cyber_echo.db"
DEFAULT_MODEL_PATH: Path = MODELS_DIR / "isolation_forest.joblib"
DEFAULT_SYNTHETIC_CSV: Path = SYNTHETIC_DATA_DIR / "cyber_echo_demo.csv"
DEFAULT_SYNTHETIC_GROUND_TRUTH: Path = SYNTHETIC_DATA_DIR / "cyber_echo_demo_labels.csv"

# Standard event schema
STANDARD_EVENT_COLUMNS: List[str] = [
    "event_id",
    "timestamp",
    "user_id",
    "machine_id",
    "event_type",
    "resource",
    "action",
    "source_ip",
    "status",
]

REQUIRED_EVENT_COLUMNS: List[str] = [
    "timestamp",
    "user_id",
    "event_type",
]

SUPPORTED_EVENT_TYPES: List[str] = [
    "login",
    "logout",
    "file_access",
    "file_download",
    "permission_change",
    "resource_access",
    "process_activity",
]

# Sensitive or high-impact resources and actions (used in rules and risk scoring)
SENSITIVE_RESOURCES: Tuple[str, ...] = (
    "/etc/shadow",
    "/etc/passwd",
    "admin_panel",
    "iam_policies",
    "prod_db",
    "payroll_db",
    "secrets_vault",
    "backup_archive",
    "finance_ledger",
    "hr_records",
)

SENSITIVE_EVENT_TYPES: Tuple[str, ...] = (
    "permission_change",
    "file_download",
)

# Behavioral Memory Engine configuration
BEHAVIORAL_MEMORY_CONFIG: Dict[str, object] = {
    "min_learning_events": 15,       # Minimum events before a user profile is considered mature
    "min_learning_days": 3,          # Minimum distinct days of activity for full confidence
    "learning_mode": "adaptive",     # "learning", "monitoring", "adaptive"
    "freeze_baseline": False,        # When True, profiles are not updated during evaluation
    "ema_alpha": 0.10,               # Conservative update rate for legitimate new behavior
    "rare_resource_threshold": 0.05, # Resource frequency below 5% is treated as rare
    "rare_machine_threshold": 0.05,  # Machine frequency below 5% is treated as rare
    "unusual_hour_threshold": 0.03,  # Hour frequency below 3% is treated as outside usual hours
}

# Machine Learning (Isolation Forest) configuration
ML_CONFIG: Dict[str, object] = {
    "contamination": 0.05,
    "n_estimators": 200,
    "max_samples": "auto",
    "random_state": 42,
    "rolling_window_minutes": 60,
}

# Behavioral deviation rules configuration
RULE_CONFIG: Dict[str, object] = {
    "unusual_hour_weight": 0.25,
    "rare_resource_weight": 0.25,
    "unusual_machine_weight": 0.20,
    "high_frequency_weight": 0.20,
    "sensitive_action_weight": 0.25,
    "frequency_z_threshold": 2.5,
    "burst_window_minutes": 30,
    "burst_event_multiplier": 2.5,
    "min_burst_events": 6,
}

# Temporal correlation engine configuration
CORRELATION_CONFIG: Dict[str, object] = {
    "time_window_minutes": 120,      # Max gap between correlated events in a sequence
    "min_sequence_length": 2,        # Minimum anomalous/notable events to form a sequence
    "min_sequence_risk": 35.0,       # Minimum average or peak risk to flag a sequence
}

# Risk scoring configuration (0-100 scale)
RISK_WEIGHTS: Dict[str, float] = {
    "behavioral_deviation": 0.35,
    "ml_anomaly": 0.30,
    "temporal_correlation": 0.20,
    "event_severity": 0.15,
}

RISK_THRESHOLDS: Dict[str, float] = {
    "Low": 0.0,
    "Medium": 35.0,
    "High": 60.0,
    "Critical": 80.0,
}

# Alert management
ALERT_STATUSES: List[str] = [
    "New",
    "Under investigation",
    "Resolved",
    "False positive",
]

# Upload safety limits
MAX_UPLOAD_SIZE_MB: int = 250
ALLOWED_UPLOAD_EXTENSIONS: Tuple[str, ...] = (".csv", ".json", ".bz2")

# Dataset sources (for separating synthetic test data vs real LANL vs custom uploads)
DATASET_SOURCES: Tuple[str, ...] = ("synthetic", "lanl", "custom")
DEFAULT_LANL_SAMPLE_CSV: Path = RAW_DATA_DIR / "lanl_sample.csv"
DEFAULT_LANL_BZ2_PATH: Path = RAW_DATA_DIR / "lanl-auth-dataset-1-00.bz2"
LANL_REFERENCE_EPOCH_UTC: str = "2025-01-01 00:00:00"
