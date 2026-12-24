"""Data validation utilities for CYBER ECHO event ingestion."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List

import pandas as pd

from config.settings import (
    ALLOWED_UPLOAD_EXTENSIONS,
    MAX_UPLOAD_SIZE_MB,
    REQUIRED_EVENT_COLUMNS,
    STANDARD_EVENT_COLUMNS,
    SUPPORTED_EVENT_TYPES,
)


@dataclass
class ValidationResult:
    """Structured result of validating an incoming event dataset."""

    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    row_count: int = 0
    valid_row_count: int = 0

    def to_dict(self) -> dict:
        """Convert validation result to a serializable dictionary."""
        return {
            "is_valid": self.is_valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "row_count": self.row_count,
            "valid_row_count": self.valid_row_count,
        }


def validate_upload_file(filename: str, size_bytes: int) -> ValidationResult:
    """Validate uploaded filename extension and size before parsing."""
    errors: List[str] = []
    warnings: List[str] = []

    if not filename:
        errors.append("Uploaded file has an empty filename.")
        return ValidationResult(is_valid=False, errors=errors)

    safe_name = Path(filename).name
    if safe_name != filename and (".." in filename or "/" in filename or "\\" in filename):
        warnings.append(f"Filename '{filename}' was sanitized to '{safe_name}'.")

    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        errors.append(
            f"Unsupported file extension '{ext}'. Allowed extensions: {', '.join(ALLOWED_UPLOAD_EXTENSIONS)}."
        )

    max_bytes = MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if size_bytes <= 0:
        errors.append("Uploaded file is empty (0 bytes).")
    elif size_bytes > max_bytes:
        errors.append(
            f"Uploaded file exceeds maximum allowed size of {MAX_UPLOAD_SIZE_MB} MB."
        )

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
    )


def validate_dataframe(df: pd.DataFrame) -> ValidationResult:
    """Validate an incoming event DataFrame against the CYBER ECHO schema."""
    errors: List[str] = []
    warnings: List[str] = []

    if df is None or not isinstance(df, pd.DataFrame):
        errors.append("Input data could not be parsed into a tabular DataFrame.")
        return ValidationResult(is_valid=False, errors=errors)

    row_count = len(df)
    if row_count == 0:
        errors.append("Dataset contains 0 rows.")
        return ValidationResult(is_valid=False, errors=errors, row_count=0)

    # Normalize column names for checking
    cols_lower = {str(c).strip().lower(): c for c in df.columns}
    missing_required = [col for col in REQUIRED_EVENT_COLUMNS if col not in cols_lower]
    if missing_required:
        errors.append(
            f"Missing required columns: {', '.join(missing_required)}. "
            f"Required columns are: {', '.join(REQUIRED_EVENT_COLUMNS)}. "
            f"Full standard schema: {', '.join(STANDARD_EVENT_COLUMNS)}."
        )
        return ValidationResult(
            is_valid=False,
            errors=errors,
            warnings=warnings,
            row_count=row_count,
            valid_row_count=0,
        )

    missing_optional = [
        col for col in STANDARD_EVENT_COLUMNS
        if col not in REQUIRED_EVENT_COLUMNS and col not in cols_lower
    ]
    if missing_optional:
        warnings.append(
            f"Optional columns missing and will be filled with defaults: {', '.join(missing_optional)}."
        )

    # Check timestamp parseability
    ts_col = cols_lower["timestamp"]
    parsed_ts = pd.to_datetime(df[ts_col], errors="coerce", utc=True)
    invalid_ts_count = int(parsed_ts.isna().sum())
    if invalid_ts_count == row_count:
        errors.append(
            f"All {row_count} rows have invalid or unparseable values in '{ts_col}'."
        )
    elif invalid_ts_count > 0:
        warnings.append(
            f"{invalid_ts_count} of {row_count} rows have invalid timestamps and will be dropped."
        )

    # Check user_id non-null
    user_col = cols_lower["user_id"]
    empty_users = int(df[user_col].isna().sum() + (df[user_col].astype(str).str.strip() == "").sum())
    if empty_users == row_count:
        errors.append(f"All {row_count} rows have empty '{user_col}'.")
    elif empty_users > 0:
        warnings.append(
            f"{empty_users} rows have missing '{user_col}' and will be dropped."
        )

    # Check event_type values
    etype_col = cols_lower["event_type"]
    observed_types = set(df[etype_col].dropna().astype(str).str.strip().str.lower().unique())
    unknown_types = sorted(observed_types - set(SUPPORTED_EVENT_TYPES))
    if unknown_types:
        warnings.append(
            f"Unrecognized event_type values ({', '.join(unknown_types[:5])}). "
            f"Standard types: {', '.join(SUPPORTED_EVENT_TYPES)}."
        )

    valid_mask = parsed_ts.notna() & df[user_col].notna() & (df[user_col].astype(str).str.strip() != "")
    valid_row_count = int(valid_mask.sum())

    if valid_row_count == 0 and not errors:
        errors.append("No valid rows remain after checking timestamp and user_id.")

    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        row_count=row_count,
        valid_row_count=valid_row_count,
    )
