"""Event loader combining CSV/JSON parsing, public adapters, validation, and normalization."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import pandas as pd

from modules.ingestion.adapters import AdapterResult, apply_adapter_if_needed
from modules.ingestion.normalizer import normalize_events
from modules.ingestion.validator import ValidationResult, validate_dataframe


PathOrBuffer = Union[str, Path, io.IOBase, bytes]


def _resolve_safe_path(path: Union[str, Path]) -> Path:
    """Resolve a filesystem path safely and verify it exists."""
    p = Path(path).resolve()
    if not p.exists() or not p.is_file():
        raise FileNotFoundError(f"Event file not found: {p}")
    return p


def load_csv(source: PathOrBuffer) -> pd.DataFrame:
    """Load events from a CSV file path, file-like object, or raw bytes."""
    if isinstance(source, (str, Path)):
        safe_path = _resolve_safe_path(source)
        return pd.read_csv(safe_path)
    if isinstance(source, bytes):
        return pd.read_csv(io.BytesIO(source))
    return pd.read_csv(source)


def load_json(source: PathOrBuffer) -> pd.DataFrame:
    """
    Load events from JSON (list of objects, {'events': [...]}, or JSON lines).
    """
    if isinstance(source, (str, Path)):
        safe_path = _resolve_safe_path(source)
        raw_text = safe_path.read_text(encoding="utf-8")
    elif isinstance(source, bytes):
        raw_text = source.decode("utf-8")
    else:
        content = source.read()
        raw_text = content.decode("utf-8") if isinstance(content, bytes) else str(content)

    stripped = raw_text.strip()
    if not stripped:
        return pd.DataFrame()

    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            if "events" in parsed and isinstance(parsed["events"], list):
                return pd.DataFrame(parsed["events"])
            return pd.DataFrame([parsed])
        if isinstance(parsed, list):
            return pd.DataFrame(parsed)
    except json.JSONDecodeError:
        # Try JSON Lines (NDJSON)
        records: List[Dict[str, Any]] = []
        for line in stripped.splitlines():
            line = line.strip()
            if line:
                records.append(json.loads(line))
        return pd.DataFrame(records)

    return pd.DataFrame()


def ingest_events(
    source: PathOrBuffer,
    file_format: str = "csv",
    format_hint: Optional[str] = None,
) -> Tuple[pd.DataFrame, ValidationResult, List[str], AdapterResult]:
    """
    Full ingestion pipeline: load -> adapt (if public dataset) -> validate -> normalize.

    Returns:
        (normalized_df, validation_result, all_warnings, adapter_result)
    """
    fmt = file_format.lower().strip().lstrip(".")
    if fmt == "csv":
        raw_df = load_csv(source)
    elif fmt == "json":
        raw_df = load_json(source)
    else:
        raise ValueError(f"Unsupported format '{file_format}'. Use 'csv' or 'json'.")

    adapter_res = apply_adapter_if_needed(raw_df, format_hint=format_hint)
    val_res = validate_dataframe(adapter_res.df)
    all_warnings = list(adapter_res.limitations) + list(val_res.warnings)

    if not val_res.is_valid:
        return pd.DataFrame(), val_res, all_warnings, adapter_res

    clean_df, norm_warnings = normalize_events(adapter_res.df)
    all_warnings.extend(norm_warnings)
    return clean_df, val_res, all_warnings, adapter_res
