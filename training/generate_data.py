"""Realistic, reproducible synthetic cybersecurity event generator for CYBER ECHO."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from config.settings import (
    DEFAULT_SYNTHETIC_CSV,
    DEFAULT_SYNTHETIC_GROUND_TRUTH,
    STANDARD_EVENT_COLUMNS,
)


@dataclass(frozen=True)
class UserPersona:
    """Defines normal behavioral habits for a synthetic user."""

    user_id: str
    role: str
    usual_hours: Tuple[int, int]  # (start_hour, end_hour)
    machines: Tuple[str, ...]
    resources: Tuple[str, ...]
    event_weights: Dict[str, float]
    avg_daily_events: int
    base_ip: str


PERSONAS: Tuple[UserPersona, ...] = (
    UserPersona(
        user_id="alice.chen",
        role="Finance Analyst",
        usual_hours=(8, 17),
        machines=("WS-FIN-01", "LAP-FIN-01"),
        resources=("erp_portal", "budget_sheets", "quarterly_reports", "invoice_app"),
        event_weights={
            "login": 0.14,
            "logout": 0.12,
            "file_access": 0.36,
            "resource_access": 0.28,
            "file_download": 0.08,
            "process_activity": 0.02,
        },
        avg_daily_events=18,
        base_ip="10.10.1.15",
    ),
    UserPersona(
        user_id="bob.martinez",
        role="DevOps Engineer",
        usual_hours=(9, 19),
        machines=("WS-DEV-02", "SRV-BUILD-01", "SRV-CI-02"),
        resources=("git_repos", "ci_pipeline", "docker_registry", "k8s_dashboard", "build_logs"),
        event_weights={
            "login": 0.12,
            "logout": 0.10,
            "file_access": 0.22,
            "resource_access": 0.28,
            "process_activity": 0.22,
            "file_download": 0.04,
            "permission_change": 0.02,
        },
        avg_daily_events=24,
        base_ip="10.20.2.42",
    ),
    UserPersona(
        user_id="carol.singh",
        role="HR Manager",
        usual_hours=(8, 16),
        machines=("WS-HR-03",),
        resources=("workday_portal", "onboarding_docs", "benefits_portal", "policy_wiki"),
        event_weights={
            "login": 0.16,
            "logout": 0.14,
            "file_access": 0.34,
            "resource_access": 0.30,
            "file_download": 0.06,
        },
        avg_daily_events=15,
        base_ip="10.30.3.18",
    ),
    UserPersona(
        user_id="dave.kim",
        role="Data Scientist",
        usual_hours=(10, 18),
        machines=("WS-DS-04", "GPU-NODE-01"),
        resources=("jupyter_hub", "ml_datasets", "feature_store", "model_registry"),
        event_weights={
            "login": 0.12,
            "logout": 0.10,
            "file_access": 0.28,
            "resource_access": 0.22,
            "process_activity": 0.20,
            "file_download": 0.08,
        },
        avg_daily_events=22,
        base_ip="10.40.4.77",
    ),
    UserPersona(
        user_id="eve.patel",
        role="Security Analyst",
        usual_hours=(7, 16),
        machines=("WS-SEC-05", "SOC-CONSOLE-01"),
        resources=("siem_console", "threat_intel_feed", "vuln_scanner", "ticket_queue"),
        event_weights={
            "login": 0.14,
            "logout": 0.12,
            "file_access": 0.20,
            "resource_access": 0.36,
            "process_activity": 0.14,
            "file_download": 0.04,
        },
        avg_daily_events=20,
        base_ip="10.50.5.90",
    ),
)


def _action_for_event_type(event_type: str) -> str:
    mapping = {
        "login": "authenticate",
        "logout": "session_end",
        "file_access": "read",
        "file_download": "download",
        "permission_change": "modify_acl",
        "resource_access": "query",
        "process_activity": "execute",
    }
    return mapping.get(event_type, "access")


def generate_synthetic_dataset(
    num_days: int = 10,
    train_days: int = 7,
    seed: int = 42,
    start_date: str = "2026-12-01",
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Generate synthetic security events and separate ground-truth labels.

    Days 0..(train_days-1) contain normal baseline behavior only (`split='train'`).
    Days train_days..(num_days-1) contain normal behavior plus controlled suspicious
    behavioral sequences (`split='test'`).

    Returns:
        (events_df_without_labels, ground_truth_df)
    """
    rng = np.random.default_rng(seed)
    base_dt = datetime.strptime(start_date, "%Y-%m-%d")

    records: List[dict] = []
    labels: List[dict] = []
    evt_counter = 1

    def add_event(
        ts: datetime,
        user_id: str,
        machine_id: str,
        event_type: str,
        resource: str,
        action: str,
        source_ip: str,
        status: str,
        is_anomaly: int,
        scenario_id: str,
        scenario_desc: str,
        split: str,
    ) -> None:
        nonlocal evt_counter
        eid = f"SYN-{evt_counter:05d}"
        evt_counter += 1
        records.append(
            {
                "event_id": eid,
                "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                "user_id": user_id,
                "machine_id": machine_id,
                "event_type": event_type,
                "resource": resource,
                "action": action,
                "source_ip": source_ip,
                "status": status,
            }
        )
        labels.append(
            {
                "event_id": eid,
                "is_anomaly": is_anomaly,
                "scenario_id": scenario_id,
                "scenario_description": scenario_desc,
                "split": split,
            }
        )

    # 1. Generate normal baseline + normal test-period events
    for day_idx in range(num_days):
        day_dt = base_dt + timedelta(days=day_idx)
        split = "train" if day_idx < train_days else "test"

        for persona in PERSONAS:
            n_events = max(6, int(rng.poisson(persona.avg_daily_events)))
            start_h, end_h = persona.usual_hours

            # Start of day login
            login_min = int(rng.integers(0, 45))
            login_ts = day_dt + timedelta(hours=start_h, minutes=login_min, seconds=int(rng.integers(0, 59)))
            primary_machine = persona.machines[0]
            add_event(
                ts=login_ts,
                user_id=persona.user_id,
                machine_id=primary_machine,
                event_type="login",
                resource="sso_gateway",
                action="authenticate",
                source_ip=persona.base_ip,
                status="success",
                is_anomaly=0,
                scenario_id="normal",
                scenario_desc="Normal daily activity",
                split=split,
            )

            # Mid-day events
            event_types = list(persona.event_weights.keys())
            probs = np.array(list(persona.event_weights.values()), dtype=float)
            probs = probs / probs.sum()

            span_minutes = max(60, (end_h - start_h) * 60 - 45)
            offsets = sorted(rng.integers(15, span_minutes, size=max(1, n_events - 2)).tolist())

            for offset in offsets:
                ts = login_ts + timedelta(minutes=int(offset), seconds=int(rng.integers(0, 59)))
                etype = str(rng.choice(event_types, p=probs))
                machine = str(rng.choice(persona.machines))
                resource = str(rng.choice(persona.resources))
                action = _action_for_event_type(etype)
                add_event(
                    ts=ts,
                    user_id=persona.user_id,
                    machine_id=machine,
                    event_type=etype,
                    resource=resource,
                    action=action,
                    source_ip=persona.base_ip,
                    status="success",
                    is_anomaly=0,
                    scenario_id="normal",
                    scenario_desc="Normal daily activity",
                    split=split,
                )

            # End of day logout
            logout_ts = day_dt + timedelta(hours=end_h, minutes=int(rng.integers(0, 40)), seconds=int(rng.integers(0, 59)))
            add_event(
                ts=logout_ts,
                user_id=persona.user_id,
                machine_id=primary_machine,
                event_type="logout",
                resource="sso_gateway",
                action="session_end",
                source_ip=persona.base_ip,
                status="success",
                is_anomaly=0,
                scenario_id="normal",
                scenario_desc="Normal daily activity",
                split=split,
            )

    # 2. Inject controlled suspicious behavioral sequences in the test period
    if num_days > train_days:
        # Scenario A (Primary Demo): Off-hours login -> rare IAM access -> permission change -> payroll burst download
        seq_a_day = base_dt + timedelta(days=min(train_days + 1, num_days - 1))
        seq_a_events = [
            (seq_a_day + timedelta(hours=2, minutes=14, seconds=10), "WS-OPS-99", "login", "sso_gateway", "authenticate", "10.99.4.21"),
            (seq_a_day + timedelta(hours=2, minutes=17, seconds=42), "WS-OPS-99", "resource_access", "iam_policies", "query", "10.99.4.21"),
            (seq_a_day + timedelta(hours=2, minutes=20, seconds=15), "WS-OPS-99", "permission_change", "payroll_db", "grant_role", "10.99.4.21"),
            (seq_a_day + timedelta(hours=2, minutes=22, seconds=50), "WS-OPS-99", "file_access", "payroll_db", "read", "10.99.4.21"),
            (seq_a_day + timedelta(hours=2, minutes=24, seconds=12), "WS-OPS-99", "file_download", "payroll_db", "download", "10.99.4.21"),
            (seq_a_day + timedelta(hours=2, minutes=25, seconds=33), "WS-OPS-99", "file_download", "hr_records", "download", "10.99.4.21"),
        ]
        for ts, mach, etype, res, act, ip in seq_a_events:
            add_event(
                ts=ts,
                user_id="alice.chen",
                machine_id=mach,
                event_type=etype,
                resource=res,
                action=act,
                source_ip=ip,
                status="success",
                is_anomaly=1,
                scenario_id="SEQ-A",
                scenario_desc="Off-hours login from unfamiliar host followed by IAM/payroll privilege escalation and bulk download",
                split="test",
            )

        # Scenario B: Bob Martinez unusual HR workstation access & archive download at 03:40 AM
        seq_b_day = base_dt + timedelta(days=min(train_days + 2, num_days - 1))
        seq_b_events = [
            (seq_b_day + timedelta(hours=3, minutes=40, seconds=5), "WS-HR-03", "login", "sso_gateway", "authenticate", "10.30.3.99"),
            (seq_b_day + timedelta(hours=3, minutes=43, seconds=22), "WS-HR-03", "file_access", "hr_records", "read", "10.30.3.99"),
            (seq_b_day + timedelta(hours=3, minutes=46, seconds=11), "WS-HR-03", "resource_access", "finance_ledger", "query", "10.30.3.99"),
            (seq_b_day + timedelta(hours=3, minutes=48, seconds=45), "WS-HR-03", "file_download", "backup_archive", "download", "10.30.3.99"),
        ]
        for ts, mach, etype, res, act, ip in seq_b_events:
            add_event(
                ts=ts,
                user_id="bob.martinez",
                machine_id=mach,
                event_type=etype,
                resource=res,
                action=act,
                source_ip=ip,
                status="success",
                is_anomaly=1,
                scenario_id="SEQ-B",
                scenario_desc="Late-night DevOps login on HR workstation accessing HR/finance records and backup archive",
                split="test",
            )

        # Scenario C: Carol Singh late-night build server access + permission change + secrets vault download
        seq_c_day = base_dt + timedelta(days=min(train_days, num_days - 1))
        seq_c_events = [
            (seq_c_day + timedelta(hours=23, minutes=12, seconds=8), "SRV-BUILD-01", "login", "sso_gateway", "authenticate", "10.20.9.55"),
            (seq_c_day + timedelta(hours=23, minutes=15, seconds=30), "SRV-BUILD-01", "permission_change", "admin_panel", "modify_acl", "10.20.9.55"),
            (seq_c_day + timedelta(hours=23, minutes=18, seconds=19), "SRV-BUILD-01", "process_activity", "secrets_vault", "execute", "10.20.9.55"),
            (seq_c_day + timedelta(hours=23, minutes=20, seconds=44), "SRV-BUILD-01", "file_download", "secrets_vault", "download", "10.20.9.55"),
        ]
        for ts, mach, etype, res, act, ip in seq_c_events:
            add_event(
                ts=ts,
                user_id="carol.singh",
                machine_id=mach,
                event_type=etype,
                resource=res,
                action=act,
                source_ip=ip,
                status="success",
                is_anomaly=1,
                scenario_id="SEQ-C",
                scenario_desc="HR user late-night login on build server modifying admin ACL and downloading secrets vault",
                split="test",
            )

    events_df = pd.DataFrame(records, columns=STANDARD_EVENT_COLUMNS)
    truth_df = pd.DataFrame(labels)

    # Sort both chronologically by timestamp while keeping alignment via event_id
    events_df["_ts_sort"] = pd.to_datetime(events_df["timestamp"])
    events_df = events_df.sort_values("_ts_sort").drop(columns=["_ts_sort"]).reset_index(drop=True)
    truth_df = events_df[["event_id"]].merge(truth_df, on="event_id", how="left")

    return events_df, truth_df


def save_synthetic_dataset(
    events_path: Path = DEFAULT_SYNTHETIC_CSV,
    labels_path: Path = DEFAULT_SYNTHETIC_GROUND_TRUTH,
    num_days: int = 10,
    train_days: int = 7,
    seed: int = 42,
) -> Tuple[Path, Path, int, int]:
    """Generate and save the synthetic dataset and ground-truth labels to CSV."""
    events_path.parent.mkdir(parents=True, exist_ok=True)
    labels_path.parent.mkdir(parents=True, exist_ok=True)

    events_df, truth_df = generate_synthetic_dataset(
        num_days=num_days, train_days=train_days, seed=seed
    )
    events_df.to_csv(events_path, index=False)
    truth_df.to_csv(labels_path, index=False)
    n_anomalies = int(truth_df["is_anomaly"].sum())
    return events_path, labels_path, len(events_df), n_anomalies


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic CYBER ECHO dataset.")
    parser.add_argument("--days", type=int, default=10, help="Total days to simulate.")
    parser.add_argument("--train-days", type=int, default=7, help="Clean baseline days.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    args = parser.parse_args()

    ev_path, lbl_path, total, anomalies = save_synthetic_dataset(
        num_days=args.days, train_days=args.train_days, seed=args.seed
    )
    print(f"Generated {total} events ({anomalies} labeled anomalous) -> {ev_path}")
    print(f"Ground-truth labels saved -> {lbl_path}")


if __name__ == "__main__":
    main()
