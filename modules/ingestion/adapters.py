"""Adapters for optional public cybersecurity datasets (CIC-IDS2017, TON_IoT)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import pandas as pd


@dataclass
class AdapterResult:
    """Result of adapting a public dataset to the CYBER ECHO schema."""

    df: pd.DataFrame
    dataset_name: str
    applied: bool
    limitations: List[str] = field(default_factory=list)


def detect_dataset_format(df: pd.DataFrame) -> str:
    """Detect whether a DataFrame matches standard, LANL, CIC-IDS2017, or TON_IoT columns."""
    cols = {str(c).strip().lower() for c in df.columns}
    if {"timestamp", "user_id", "event_type"}.issubset(cols):
        return "standard"
    if (
        {"src_user", "src_computer", "dst_computer"}.issubset(cols)
        or {"source user@domain", "source computer", "destination computer"}.issubset(cols)
        or {"time", "src_user", "dst_computer"}.issubset(cols)
        or {"time", "src_computer", "dst_computer", "auth_type"}.issubset(cols)
    ):
        return "lanl"
    if {"src ip", "dst ip", "timestamp"}.issubset(cols) or {
        "source ip",
        "destination ip",
        "timestamp",
    }.issubset(cols):
        return "cic_ids2017"
    if {"ts", "src_ip", "dst_ip"}.issubset(cols) or {"ts", "type"}.issubset(cols):
        return "ton_iot"
    return "unknown"


def adapt_cic_ids2017(df: pd.DataFrame) -> AdapterResult:
    """
    Map CIC-IDS2017 network flow CSV columns to CYBER ECHO's event schema.

    Important limitation: CIC-IDS2017 is a network-flow dataset and does NOT
    contain user identities, file access, or permission-change events. Source IP
    is mapped as a synthetic host identity (`host_<src_ip>`).
    """
    work = df.copy()
    work.columns = [str(c).strip() for c in work.columns]
    cols_lower = {c.lower(): c for c in work.columns}

    src_ip_col = cols_lower.get("src ip") or cols_lower.get("source ip")
    dst_ip_col = cols_lower.get("dst ip") or cols_lower.get("destination ip")
    dst_port_col = cols_lower.get("dst port") or cols_lower.get("destination port")
    ts_col = cols_lower.get("timestamp")
    label_col = cols_lower.get("label")

    if not src_ip_col or not ts_col:
        return AdapterResult(
            df=df,
            dataset_name="CIC-IDS2017",
            applied=False,
            limitations=["Required CIC-IDS2017 columns (Timestamp, Src IP) were not found."],
        )

    out = pd.DataFrame()
    out["timestamp"] = work[ts_col]
    src_ips = work[src_ip_col].astype(str).str.strip()
    out["user_id"] = "host_" + src_ips
    out["machine_id"] = "ip_" + src_ips
    out["source_ip"] = src_ips
    out["event_type"] = "resource_access"
    if dst_ip_col and dst_port_col:
        out["resource"] = (
            work[dst_ip_col].astype(str).str.strip()
            + ":"
            + work[dst_port_col].astype(str).str.strip()
        )
    elif dst_ip_col:
        out["resource"] = work[dst_ip_col].astype(str).str.strip()
    else:
        out["resource"] = "network_flow"
    out["action"] = "network_connection"
    out["status"] = "observed"
    if label_col:
        out["ground_truth_label"] = work[label_col].astype(str).str.strip()

    limitations = [
        "CIC-IDS2017 contains network-flow records, not user-level OS/application logs.",
        "user_id is synthesized from Source IP (host_<ip>); file_access and permission_change events are absent.",
    ]
    return AdapterResult(df=out, dataset_name="CIC-IDS2017", applied=True, limitations=limitations)


def adapt_ton_iot(df: pd.DataFrame) -> AdapterResult:
    """
    Map TON_IoT network/process telemetry columns to CYBER ECHO's event schema.

    Important limitation: TON_IoT datasets vary by subsystem (network, Linux, Windows).
    Missing user or resource fields are filled with host/process identifiers where available.
    """
    work = df.copy()
    work.columns = [str(c).strip().lower() for c in work.columns]

    if "ts" not in work.columns:
        return AdapterResult(
            df=df,
            dataset_name="TON_IoT",
            applied=False,
            limitations=["Required TON_IoT timestamp column ('ts') was not found."],
        )

    out = pd.DataFrame()
    # TON_IoT ts is often Unix epoch seconds
    ts_numeric = pd.to_numeric(work["ts"], errors="coerce")
    if ts_numeric.notna().sum() > len(work) * 0.5:
        out["timestamp"] = pd.to_datetime(ts_numeric, unit="s", utc=True)
    else:
        out["timestamp"] = work["ts"]

    if "user" in work.columns:
        out["user_id"] = work["user"].astype(str).str.strip()
    elif "src_ip" in work.columns:
        out["user_id"] = "host_" + work["src_ip"].astype(str).str.strip()
    else:
        out["user_id"] = "iot_device"

    out["machine_id"] = (
        work["src_ip"].astype(str).str.strip()
        if "src_ip" in work.columns
        else "ton_iot_node"
    )
    out["source_ip"] = (
        work["src_ip"].astype(str).str.strip()
        if "src_ip" in work.columns
        else "0.0.0.0"
    )
    out["event_type"] = (
        "process_activity" if "process_name" in work.columns else "resource_access"
    )
    if "process_name" in work.columns:
        out["resource"] = work["process_name"].astype(str).str.strip()
    elif "dst_ip" in work.columns:
        out["resource"] = work["dst_ip"].astype(str).str.strip()
    else:
        out["resource"] = "ton_iot_resource"

    out["action"] = (
        work["type"].astype(str).str.strip().str.lower()
        if "type" in work.columns
        else "telemetry"
    )
    out["status"] = "observed"
    if "label" in work.columns:
        out["ground_truth_label"] = work["label"]

    limitations = [
        "TON_IoT adapter maps available network/telemetry columns; user_id may be synthesized from src_ip when user column is absent.",
    ]
    return AdapterResult(df=out, dataset_name="TON_IoT", applied=True, limitations=limitations)


def adapt_lanl(df: pd.DataFrame) -> AdapterResult:
    """
    Map Los Alamos National Laboratory (LANL) authentication/host logs to CYBER ECHO's event schema.

    Supports standard LANL auth.txt/CSV columns such as:
    time, src_user, dst_user, src_computer, dst_computer, auth_type, logon_type,
    auth_orientation, success_failure (and headerless/variant column names).
    """
    work = df.copy()
    work.columns = [str(c).strip().lower() for c in work.columns]
    cols = set(work.columns)

    time_col = "time" if "time" in cols else ("timestamp" if "timestamp" in cols else None)
    user_col = (
        "src_user"
        if "src_user" in cols
        else ("source user@domain" if "source user@domain" in cols else ("user" if "user" in cols else None))
    )
    src_comp_col = (
        "src_computer"
        if "src_computer" in cols
        else ("source computer" if "source computer" in cols else None)
    )
    dst_comp_col = (
        "dst_computer"
        if "dst_computer" in cols
        else ("destination computer" if "destination computer" in cols else None)
    )

    if not time_col or not user_col:
        return AdapterResult(
            df=df,
            dataset_name="LANL",
            applied=False,
            limitations=["Required LANL columns (time/timestamp, src_user) were not found."],
        )

    out = pd.DataFrame()
    # LANL 'time' is typically integer seconds offset from dataset start (e.g. 1..5011199)
    ts_numeric = pd.to_numeric(work[time_col], errors="coerce")
    if ts_numeric.notna().sum() > len(work) * 0.5:
        # Anchor LANL relative epoch seconds to a deterministic reference date if < 1e9
        base_epoch = pd.Timestamp("2025-01-01 00:00:00", tz="UTC")
        is_relative = ts_numeric.median() < 1_000_000_000
        if is_relative:
            out["timestamp"] = base_epoch + pd.to_timedelta(ts_numeric, unit="s")
        else:
            out["timestamp"] = pd.to_datetime(ts_numeric, unit="s", utc=True)
    else:
        out["timestamp"] = work[time_col]

    out["user_id"] = work[user_col].astype(str).str.strip()
    out["machine_id"] = (
        work[src_comp_col].astype(str).str.strip() if src_comp_col else "lanl_host"
    )
    out["resource"] = (
        work[dst_comp_col].astype(str).str.strip() if dst_comp_col else "lanl_target"
    )

    auth_orient_col = "auth_orientation" if "auth_orientation" in cols else None
    logon_col = "logon_type" if "logon_type" in cols else None
    auth_type_col = "auth_type" if "auth_type" in cols else None
    status_col = (
        "success_failure"
        if "success_failure" in cols
        else ("success/failure" if "success/failure" in cols else ("status" if "status" in cols else None))
    )

    if auth_orient_col:
        orient = work[auth_orient_col].astype(str).str.strip().str.lower()
        out["event_type"] = orient.map(lambda v: "logout" if "logoff" in v else "login")
    else:
        out["event_type"] = "login"

    if auth_type_col and logon_col:
        out["action"] = (
            work[auth_type_col].astype(str).str.strip()
            + ":"
            + work[logon_col].astype(str).str.strip()
        ).str.lower()
    elif auth_type_col:
        out["action"] = work[auth_type_col].astype(str).str.strip().str.lower()
    else:
        out["action"] = "authentication"

    out["source_ip"] = "0.0.0.0"
    if status_col:
        out["status"] = (
            work[status_col]
            .astype(str)
            .str.strip()
            .str.lower()
            .map(lambda s: "failure" if "fail" in s else "success")
        )
    else:
        out["status"] = "success"

    if "label" in cols:
        out["ground_truth_label"] = work["label"]
    elif "redteam" in cols:
        out["ground_truth_label"] = work["redteam"]

    limitations = [
        "LANL dataset uses anonymized identifiers (e.g., U123@DOM1, C123) and relative integer timestamps.",
        "Authentication logs are mapped primarily to login/logout events with destination computer as resource.",
    ]
    return AdapterResult(df=out, dataset_name="LANL", applied=True, limitations=limitations)


def apply_adapter_if_needed(
    df: pd.DataFrame, format_hint: Optional[str] = None
) -> AdapterResult:
    """Detect dataset format (or use format_hint) and apply appropriate adapter."""
    fmt = format_hint or detect_dataset_format(df)
    if fmt == "lanl":
        return adapt_lanl(df)
    if fmt == "cic_ids2017":
        return adapt_cic_ids2017(df)
    if fmt == "ton_iot":
        return adapt_ton_iot(df)
    return AdapterResult(df=df, dataset_name="Standard CYBER ECHO", applied=False)
