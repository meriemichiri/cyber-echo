"""SQLite schema and data models for CYBER ECHO."""

from __future__ import annotations

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY,
    timestamp TEXT NOT NULL,
    user_id TEXT NOT NULL,
    machine_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    resource TEXT NOT NULL,
    action TEXT NOT NULL,
    source_ip TEXT NOT NULL,
    status TEXT NOT NULL,
    ml_score REAL DEFAULT 0.0,
    rule_score REAL DEFAULT 0.0,
    correlation_score REAL DEFAULT 0.0,
    risk_score REAL DEFAULT 0.0,
    risk_level TEXT DEFAULT 'Low',
    is_anomaly INTEGER DEFAULT 0,
    detection_reasons TEXT DEFAULT '[]',
    sequence_id TEXT DEFAULT '',
    dataset_source TEXT DEFAULT 'synthetic'
);

CREATE INDEX IF NOT EXISTS idx_events_ts ON events(timestamp);
CREATE INDEX IF NOT EXISTS idx_events_user ON events(user_id);
CREATE INDEX IF NOT EXISTS idx_events_anomaly ON events(is_anomaly);
CREATE INDEX IF NOT EXISTS idx_events_source ON events(dataset_source);

CREATE TABLE IF NOT EXISTS user_profiles (
    user_id TEXT PRIMARY KEY,
    profile_json TEXT NOT NULL,
    event_count INTEGER DEFAULT 0,
    distinct_days INTEGER DEFAULT 0,
    is_mature INTEGER DEFAULT 0,
    baseline_frozen INTEGER DEFAULT 0,
    updated_at TEXT NOT NULL,
    dataset_source TEXT DEFAULT 'synthetic'
);

CREATE TABLE IF NOT EXISTS computer_profiles (
    computer_id TEXT PRIMARY KEY,
    profile_json TEXT NOT NULL,
    event_count INTEGER DEFAULT 0,
    distinct_users INTEGER DEFAULT 0,
    distinct_days INTEGER DEFAULT 0,
    updated_at TEXT NOT NULL,
    dataset_source TEXT DEFAULT 'synthetic'
);

CREATE INDEX IF NOT EXISTS idx_comp_profiles_source ON computer_profiles(dataset_source);

CREATE TABLE IF NOT EXISTS alerts (
    alert_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    event_timestamp TEXT NOT NULL,
    user_id TEXT NOT NULL,
    machine_id TEXT NOT NULL,
    risk_score REAL NOT NULL,
    severity TEXT NOT NULL,
    title TEXT NOT NULL,
    explanation TEXT NOT NULL,
    supporting_events_json TEXT NOT NULL,
    detection_reasons_json TEXT NOT NULL,
    recommendations_json TEXT NOT NULL,
    sequence_id TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'New',
    analyst_notes TEXT DEFAULT '',
    updated_at TEXT NOT NULL,
    dataset_source TEXT DEFAULT 'synthetic'
);

CREATE INDEX IF NOT EXISTS idx_alerts_status ON alerts(status);
CREATE INDEX IF NOT EXISTS idx_alerts_severity ON alerts(severity);
CREATE INDEX IF NOT EXISTS idx_alerts_source ON alerts(dataset_source);

CREATE TABLE IF NOT EXISTS alert_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id TEXT NOT NULL,
    old_status TEXT,
    new_status TEXT NOT NULL,
    notes TEXT DEFAULT '',
    changed_at TEXT NOT NULL,
    FOREIGN KEY (alert_id) REFERENCES alerts(alert_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id TEXT PRIMARY KEY,
    timestamp TEXT NOT NULL,
    events_processed INTEGER DEFAULT 0,
    anomalies_detected INTEGER DEFAULT 0,
    alerts_generated INTEGER DEFAULT 0,
    mode TEXT NOT NULL,
    notes TEXT DEFAULT '',
    dataset_source TEXT DEFAULT 'synthetic'
);
"""
