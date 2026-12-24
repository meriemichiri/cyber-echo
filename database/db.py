"""SQLite database persistence layer for CYBER ECHO."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

import pandas as pd

from config.settings import ALERT_STATUSES, DEFAULT_DB_PATH
from database.models import SCHEMA_SQL


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


@contextmanager
def get_connection(db_path: Path = DEFAULT_DB_PATH) -> Iterator[sqlite3.Connection]:
    """Context manager yielding a configured SQLite connection."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path = DEFAULT_DB_PATH) -> None:
    """Initialize all SQLite tables and indexes, migrating dataset_source if needed."""
    with get_connection(db_path) as conn:
        # Ensure dataset_source column exists on pre-existing databases before index creation
        for table in ("events", "user_profiles", "computer_profiles", "alerts", "pipeline_runs"):
            existing_table = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?;", (table,)
            ).fetchone()
            if existing_table is not None:
                cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table});").fetchall()}
                if "dataset_source" not in cols:
                    conn.execute(
                        f"ALTER TABLE {table} ADD COLUMN dataset_source TEXT DEFAULT 'synthetic';"
                    )
        conn.executescript(SCHEMA_SQL)


def clear_all_data(db_path: Path = DEFAULT_DB_PATH) -> None:
    """Delete all stored events, profiles, alerts, and run logs."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM alert_history;")
        conn.execute("DELETE FROM alerts;")
        conn.execute("DELETE FROM events;")
        conn.execute("DELETE FROM user_profiles;")
        conn.execute("DELETE FROM computer_profiles;")
        conn.execute("DELETE FROM pipeline_runs;")


def upsert_events(
    events_df: pd.DataFrame,
    db_path: Path = DEFAULT_DB_PATH,
    dataset_source: Optional[str] = None,
) -> int:
    """Insert or update normalized events (with optional detection scores) into SQLite."""
    init_db(db_path)
    if events_df.empty:
        return 0

    df = events_df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"]).dt.strftime("%Y-%m-%d %H:%M:%S")

    rows = []
    for _, row in df.iterrows():
        reasons = row.get("detection_reasons", [])
        if isinstance(reasons, list):
            reasons_str = json.dumps(reasons)
        elif isinstance(reasons, str):
            reasons_str = reasons
        else:
            reasons_str = "[]"

        src = dataset_source or str(row.get("dataset_source", "synthetic") or "synthetic")

        rows.append(
            (
                str(row["event_id"]),
                str(row["timestamp"]),
                str(row["user_id"]),
                str(row.get("machine_id", "unknown_machine")),
                str(row["event_type"]),
                str(row.get("resource", "unspecified")),
                str(row.get("action", "access")),
                str(row.get("source_ip", "0.0.0.0")),
                str(row.get("status", "success")),
                float(row.get("ml_score", 0.0)),
                float(row.get("rule_score", 0.0)),
                float(row.get("correlation_score", 0.0)),
                float(row.get("risk_score", 0.0)),
                str(row.get("risk_level", "Low")),
                int(bool(row.get("is_anomaly", 0))),
                reasons_str,
                str(row.get("sequence_id", "")),
                src,
            )
        )

    sql = """
    INSERT INTO events (
        event_id, timestamp, user_id, machine_id, event_type, resource,
        action, source_ip, status, ml_score, rule_score, correlation_score,
        risk_score, risk_level, is_anomaly, detection_reasons, sequence_id, dataset_source
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(event_id) DO UPDATE SET
        timestamp = excluded.timestamp,
        user_id = excluded.user_id,
        machine_id = excluded.machine_id,
        event_type = excluded.event_type,
        resource = excluded.resource,
        action = excluded.action,
        source_ip = excluded.source_ip,
        status = excluded.status,
        ml_score = excluded.ml_score,
        rule_score = excluded.rule_score,
        correlation_score = excluded.correlation_score,
        risk_score = excluded.risk_score,
        risk_level = excluded.risk_level,
        is_anomaly = excluded.is_anomaly,
        detection_reasons = excluded.detection_reasons,
        sequence_id = excluded.sequence_id,
        dataset_source = excluded.dataset_source;
    """
    with get_connection(db_path) as conn:
        conn.executemany(sql, rows)
    return len(rows)


def load_events(
    db_path: Path = DEFAULT_DB_PATH,
    user_id: Optional[str] = None,
    machine_id: Optional[str] = None,
    only_anomalies: bool = False,
    dataset_source: Optional[str] = None,
) -> pd.DataFrame:
    """Load events from SQLite as a DataFrame."""
    init_db(db_path)
    clauses: List[str] = []
    params: List[Any] = []
    if user_id:
        clauses.append("user_id = ?")
        params.append(user_id)
    if machine_id:
        clauses.append("machine_id = ?")
        params.append(machine_id)
    if only_anomalies:
        clauses.append("is_anomaly = 1")
    if dataset_source and dataset_source != "all":
        clauses.append("dataset_source = ?")
        params.append(dataset_source)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"SELECT * FROM events {where} ORDER BY timestamp ASC;"

    with get_connection(db_path) as conn:
        df = pd.read_sql_query(query, conn, params=params)

    if not df.empty:
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df["detection_reasons"] = df["detection_reasons"].apply(
            lambda x: json.loads(x) if isinstance(x, str) and x.startswith("[") else []
        )
    return df


def save_user_profile(
    profile_dict: Dict[str, Any],
    db_path: Path = DEFAULT_DB_PATH,
    dataset_source: Optional[str] = None,
) -> None:
    """Persist a single user behavioral profile to SQLite."""
    init_db(db_path)
    now = _utc_now_iso()
    src = dataset_source or str(profile_dict.get("dataset_source", "synthetic") or "synthetic")
    sql = """
    INSERT INTO user_profiles (
        user_id, profile_json, event_count, distinct_days, is_mature, baseline_frozen, updated_at, dataset_source
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(user_id) DO UPDATE SET
        profile_json = excluded.profile_json,
        event_count = excluded.event_count,
        distinct_days = excluded.distinct_days,
        is_mature = excluded.is_mature,
        baseline_frozen = excluded.baseline_frozen,
        updated_at = excluded.updated_at,
        dataset_source = excluded.dataset_source;
    """
    with get_connection(db_path) as conn:
        conn.execute(
            sql,
            (
                str(profile_dict["user_id"]),
                json.dumps(profile_dict),
                int(profile_dict.get("event_count", 0)),
                int(profile_dict.get("distinct_days", 0)),
                int(bool(profile_dict.get("is_mature", False))),
                int(bool(profile_dict.get("baseline_frozen", False))),
                now,
                src,
            ),
        )


def load_user_profile(user_id: str, db_path: Path = DEFAULT_DB_PATH) -> Optional[Dict[str, Any]]:
    """Load a single user behavioral profile from SQLite."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT profile_json FROM user_profiles WHERE user_id = ?;", (user_id,)
        ).fetchone()
    if row is None:
        return None
    return json.loads(row["profile_json"])


def load_all_profiles(
    db_path: Path = DEFAULT_DB_PATH,
    dataset_source: Optional[str] = None,
) -> Dict[str, Dict[str, Any]]:
    """Load all persisted user behavioral profiles keyed by user_id."""
    init_db(db_path)
    clauses: List[str] = []
    params: List[Any] = []
    if dataset_source and dataset_source != "all":
        clauses.append("(dataset_source = ? OR user_id = '__global_fallback__')")
        params.append(dataset_source)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            f"SELECT user_id, profile_json FROM user_profiles {where} ORDER BY user_id;",
            params,
        ).fetchall()
    return {row["user_id"]: json.loads(row["profile_json"]) for row in rows}


def save_computer_profile(
    profile_dict: Dict[str, Any],
    db_path: Path = DEFAULT_DB_PATH,
    dataset_source: str = "synthetic",
) -> None:
    """Persist a single computer behavioral profile to SQLite."""
    init_db(db_path)
    now = _utc_now_iso()
    sql = """
    INSERT INTO computer_profiles (
        computer_id, profile_json, event_count, distinct_users, distinct_days, updated_at, dataset_source
    ) VALUES (?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(computer_id) DO UPDATE SET
        profile_json = excluded.profile_json,
        event_count = excluded.event_count,
        distinct_users = excluded.distinct_users,
        distinct_days = excluded.distinct_days,
        updated_at = excluded.updated_at,
        dataset_source = excluded.dataset_source;
    """
    with get_connection(db_path) as conn:
        conn.execute(
            sql,
            (
                str(profile_dict["computer_id"]),
                json.dumps(profile_dict),
                int(profile_dict.get("event_count", 0)),
                int(profile_dict.get("distinct_users", 0)),
                int(profile_dict.get("distinct_days", 0)),
                now,
                dataset_source,
            ),
        )


def load_computer_profile(
    computer_id: str, db_path: Path = DEFAULT_DB_PATH
) -> Optional[Dict[str, Any]]:
    """Load a single computer behavioral profile from SQLite."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT profile_json FROM computer_profiles WHERE computer_id = ?;",
            (computer_id,),
        ).fetchone()
    if row is None:
        return None
    return json.loads(row["profile_json"])


def load_all_computer_profiles(
    db_path: Path = DEFAULT_DB_PATH,
    dataset_source: Optional[str] = None,
) -> Dict[str, Dict[str, Any]]:
    """Load all persisted computer behavioral profiles keyed by computer_id."""
    init_db(db_path)
    clauses: List[str] = []
    params: List[Any] = []
    if dataset_source and dataset_source != "all":
        clauses.append("dataset_source = ?")
        params.append(dataset_source)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            f"SELECT computer_id, profile_json FROM computer_profiles {where} ORDER BY computer_id;",
            params,
        ).fetchall()
    return {row["computer_id"]: json.loads(row["profile_json"]) for row in rows}


def save_alerts(alerts: List[Dict[str, Any]], db_path: Path = DEFAULT_DB_PATH) -> int:
    """Persist generated alerts to SQLite, preserving existing analyst statuses if already present."""
    init_db(db_path)
    if not alerts:
        return 0
    now = _utc_now_iso()
    saved = 0
    with get_connection(db_path) as conn:
        for alert in alerts:
            existing = conn.execute(
                "SELECT status FROM alerts WHERE alert_id = ?;", (alert["alert_id"],)
            ).fetchone()
            status = existing["status"] if existing else alert.get("status", "New")

            conn.execute(
                """
                INSERT INTO alerts (
                    alert_id, created_at, event_timestamp, user_id, machine_id,
                    risk_score, severity, title, explanation,
                    supporting_events_json, detection_reasons_json, recommendations_json,
                    sequence_id, status, analyst_notes, updated_at, dataset_source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(alert_id) DO UPDATE SET
                    risk_score = excluded.risk_score,
                    severity = excluded.severity,
                    title = excluded.title,
                    explanation = excluded.explanation,
                    supporting_events_json = excluded.supporting_events_json,
                    detection_reasons_json = excluded.detection_reasons_json,
                    recommendations_json = excluded.recommendations_json,
                    sequence_id = excluded.sequence_id,
                    updated_at = excluded.updated_at,
                    dataset_source = excluded.dataset_source;
                """,
                (
                    alert["alert_id"],
                    alert.get("created_at", now),
                    str(alert["event_timestamp"]),
                    alert["user_id"],
                    alert["machine_id"],
                    float(alert["risk_score"]),
                    alert["severity"],
                    alert["title"],
                    alert["explanation"],
                    json.dumps(alert.get("supporting_events", [])),
                    json.dumps(alert.get("detection_reasons", [])),
                    json.dumps(alert.get("recommendations", [])),
                    alert.get("sequence_id", ""),
                    status,
                    alert.get("analyst_notes", ""),
                    now,
                    str(alert.get("dataset_source", "synthetic") or "synthetic"),
                ),
            )
            if existing is None:
                conn.execute(
                    """
                    INSERT INTO alert_history (alert_id, old_status, new_status, notes, changed_at)
                    VALUES (?, ?, ?, ?, ?);
                    """,
                    (alert["alert_id"], None, status, "Alert created by CYBER ECHO", now),
                )
            saved += 1
    return saved


def _row_to_alert_dict(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "alert_id": row["alert_id"],
        "created_at": row["created_at"],
        "event_timestamp": row["event_timestamp"],
        "user_id": row["user_id"],
        "machine_id": row["machine_id"],
        "risk_score": row["risk_score"],
        "severity": row["severity"],
        "title": row["title"],
        "explanation": row["explanation"],
        "supporting_events": json.loads(row["supporting_events_json"]),
        "detection_reasons": json.loads(row["detection_reasons_json"]),
        "recommendations": json.loads(row["recommendations_json"]),
        "sequence_id": row["sequence_id"],
        "status": row["status"],
        "analyst_notes": row["analyst_notes"],
        "updated_at": row["updated_at"],
        "dataset_source": row["dataset_source"] if "dataset_source" in row.keys() else "synthetic",
    }


def load_alerts(
    db_path: Path = DEFAULT_DB_PATH,
    status: Optional[str] = None,
    severity: Optional[str] = None,
    dataset_source: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Load alerts from SQLite ordered by risk_score descending."""
    init_db(db_path)
    clauses: List[str] = []
    params: List[Any] = []
    if status:
        clauses.append("status = ?")
        params.append(status)
    if severity:
        clauses.append("severity = ?")
        params.append(severity)
    if dataset_source and dataset_source != "all":
        clauses.append("dataset_source = ?")
        params.append(dataset_source)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"SELECT * FROM alerts {where} ORDER BY risk_score DESC, event_timestamp DESC;"
    with get_connection(db_path) as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_alert_dict(r) for r in rows]


def get_alert_by_id(alert_id: str, db_path: Path = DEFAULT_DB_PATH) -> Optional[Dict[str, Any]]:
    """Fetch a single alert by ID."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM alerts WHERE alert_id = ?;", (alert_id,)).fetchone()
    return _row_to_alert_dict(row) if row else None


def update_alert_status(
    alert_id: str,
    new_status: str,
    notes: str = "",
    db_path: Path = DEFAULT_DB_PATH,
) -> bool:
    """Update an alert's investigation status and record an audit trail entry."""
    if new_status not in ALERT_STATUSES:
        raise ValueError(f"Invalid status '{new_status}'. Must be one of {ALERT_STATUSES}.")
    init_db(db_path)
    now = _utc_now_iso()
    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT status FROM alerts WHERE alert_id = ?;", (alert_id,)
        ).fetchone()
        if existing is None:
            return False
        old_status = existing["status"]
        conn.execute(
            """
            UPDATE alerts
            SET status = ?, analyst_notes = ?, updated_at = ?
            WHERE alert_id = ?;
            """,
            (new_status, notes, now, alert_id),
        )
        conn.execute(
            """
            INSERT INTO alert_history (alert_id, old_status, new_status, notes, changed_at)
            VALUES (?, ?, ?, ?, ?);
            """,
            (alert_id, old_status, new_status, notes, now),
        )
    return True


def get_alert_history(alert_id: str, db_path: Path = DEFAULT_DB_PATH) -> List[Dict[str, Any]]:
    """Retrieve investigation status history for a specific alert."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM alert_history WHERE alert_id = ? ORDER BY id ASC;", (alert_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def record_pipeline_run(
    run_id: str,
    events_processed: int,
    anomalies_detected: int,
    alerts_generated: int,
    mode: str,
    notes: str = "",
    db_path: Path = DEFAULT_DB_PATH,
    dataset_source: str = "synthetic",
) -> None:
    """Log a pipeline execution summary."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO pipeline_runs (
                run_id, timestamp, events_processed, anomalies_detected,
                alerts_generated, mode, notes, dataset_source
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                run_id,
                _utc_now_iso(),
                int(events_processed),
                int(anomalies_detected),
                int(alerts_generated),
                mode,
                notes,
                dataset_source,
            ),
        )


def get_pipeline_runs(
    db_path: Path = DEFAULT_DB_PATH,
    dataset_source: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Return recent pipeline runs ordered newest first."""
    init_db(db_path)
    clauses: List[str] = []
    params: List[Any] = []
    if dataset_source and dataset_source != "all":
        clauses.append("dataset_source = ?")
        params.append(dataset_source)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            f"SELECT * FROM pipeline_runs {where} ORDER BY timestamp DESC LIMIT 20;",
            params,
        ).fetchall()
    return [dict(r) for r in rows]


def query_events_paginated(
    db_path: Path = DEFAULT_DB_PATH,
    dataset_source: Optional[str] = None,
    user_id: Optional[str] = None,
    machine_id: Optional[str] = None,
    risk_level: Optional[str] = None,
    only_anomalies: Optional[bool] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: str = "risk_score",
    sort_dir: str = "desc",
    page: int = 1,
    page_size: int = 50,
) -> Dict[str, Any]:
    """Query events with SQL-level filtering, sorting, and pagination."""
    init_db(db_path)
    clauses: List[str] = []
    params: List[Any] = []

    if dataset_source and dataset_source != "all":
        clauses.append("dataset_source = ?")
        params.append(dataset_source)
    if user_id:
        clauses.append("user_id = ?")
        params.append(user_id)
    if machine_id:
        clauses.append("machine_id = ?")
        params.append(machine_id)
    if risk_level:
        clauses.append("risk_level = ?")
        params.append(risk_level)
    if only_anomalies is True:
        clauses.append("is_anomaly = 1")
    elif only_anomalies is False:
        clauses.append("is_anomaly = 0")
    if start_date:
        clauses.append("substr(timestamp, 1, 10) >= ?")
        params.append(start_date)
    if end_date:
        clauses.append("substr(timestamp, 1, 10) <= ?")
        params.append(end_date)
    if search:
        like = f"%{search}%"
        clauses.append(
            "(event_id LIKE ? OR user_id LIKE ? OR machine_id LIKE ? OR resource LIKE ? OR event_type LIKE ?)"
        )
        params.extend([like, like, like, like, like])

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    allowed_sort = {"timestamp", "risk_score", "ml_score", "rule_score", "user_id", "machine_id"}
    col = sort_by if sort_by in allowed_sort else "risk_score"
    direction = "ASC" if sort_dir.lower() == "asc" else "DESC"

    offset = max(0, (page - 1) * page_size)

    with get_connection(db_path) as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM events {where};", params).fetchone()[0]
        anomalous_count = conn.execute(
            f"SELECT COUNT(*) FROM events {where} {'AND' if where else 'WHERE'} is_anomaly = 1;",
            params,
        ).fetchone()[0]
        rows = conn.execute(
            f"SELECT * FROM events {where} ORDER BY {col} {direction}, timestamp DESC LIMIT ? OFFSET ?;",
            [*params, page_size, offset],
        ).fetchall()

    items: List[Dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        raw_reasons = d.get("detection_reasons", "[]")
        try:
            d["detection_reasons"] = json.loads(raw_reasons) if isinstance(raw_reasons, str) else []
        except json.JSONDecodeError:
            d["detection_reasons"] = []
        d["is_anomaly"] = bool(d.get("is_anomaly", 0))
        items.append(d)

    return {
        "items": items,
        "total": int(total),
        "anomalous_count": int(anomalous_count),
        "normal_count": int(total) - int(anomalous_count),
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (int(total) + page_size - 1) // page_size),
    }


def get_dataset_summary(db_path: Path = DEFAULT_DB_PATH) -> Dict[str, Dict[str, Any]]:
    """Return event, anomaly, user, machine, and alert counts grouped by dataset_source."""
    init_db(db_path)
    summary: Dict[str, Dict[str, Any]] = {}
    with get_connection(db_path) as conn:
        event_rows = conn.execute(
            """
            SELECT
                COALESCE(dataset_source, 'synthetic') AS src,
                COUNT(*) AS events,
                SUM(CASE WHEN is_anomaly = 1 THEN 1 ELSE 0 END) AS anomalies,
                COUNT(DISTINCT user_id) AS users,
                COUNT(DISTINCT machine_id) AS machines,
                MIN(timestamp) AS min_ts,
                MAX(timestamp) AS max_ts
            FROM events
            GROUP BY COALESCE(dataset_source, 'synthetic');
            """
        ).fetchall()
        for r in event_rows:
            src = r["src"]
            summary[src] = {
                "dataset_source": src,
                "events": int(r["events"] or 0),
                "anomalies": int(r["anomalies"] or 0),
                "users": int(r["users"] or 0),
                "machines": int(r["machines"] or 0),
                "alerts": 0,
                "active_alerts": 0,
                "high_critical_alerts": 0,
                "min_timestamp": r["min_ts"],
                "max_timestamp": r["max_ts"],
            }

        alert_rows = conn.execute(
            """
            SELECT
                COALESCE(dataset_source, 'synthetic') AS src,
                COUNT(*) AS total_alerts,
                SUM(CASE WHEN status IN ('New', 'Under investigation') THEN 1 ELSE 0 END) AS active_alerts,
                SUM(CASE WHEN status IN ('New', 'Under investigation') AND severity IN ('High', 'Critical') THEN 1 ELSE 0 END) AS hc_alerts
            FROM alerts
            GROUP BY COALESCE(dataset_source, 'synthetic');
            """
        ).fetchall()
        for r in alert_rows:
            src = r["src"]
            if src not in summary:
                summary[src] = {
                    "dataset_source": src,
                    "events": 0,
                    "anomalies": 0,
                    "users": 0,
                    "machines": 0,
                    "alerts": 0,
                    "active_alerts": 0,
                    "high_critical_alerts": 0,
                    "min_timestamp": None,
                    "max_timestamp": None,
                }
            summary[src]["alerts"] = int(r["total_alerts"] or 0)
            summary[src]["active_alerts"] = int(r["active_alerts"] or 0)
            summary[src]["high_critical_alerts"] = int(r["hc_alerts"] or 0)

    return summary
