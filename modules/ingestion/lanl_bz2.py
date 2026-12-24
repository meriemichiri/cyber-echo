"""Streaming BZ2 ingestion for the real LANL User-Computer Authentication Dataset.

Official dataset: https://lanl.ma.ic.ac.uk/data/auth/
Expected file: lanl-auth-dataset-1-00.bz2
Fields: time, user, computer (header optional; time is integer seconds from epoch 0).
"""

from __future__ import annotations

import bz2
import csv
import hashlib
import io
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, List, Optional, Tuple, Union

import pandas as pd

from config.settings import LANL_REFERENCE_EPOCH_UTC


@dataclass
class LANLIngestionStats:
    """Detailed statistics reported after streaming a LANL BZ2 file."""

    source_name: str
    total_lines_read: int
    valid_records: int
    invalid_records: int
    chunks_processed: int
    min_time_seconds: Optional[int]
    max_time_seconds: Optional[int]
    distinct_users: int
    distinct_computers: int
    chronological_order_verified: bool
    warnings: List[str]


def _make_lanl_event_id(time_sec: int, user: str, computer: str, row_idx: int) -> str:
    raw = f"{time_sec}|{user}|{computer}|{row_idx}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12].upper()
    return f"LANL-{digest}"


def _convert_lanl_seconds_to_utc(series_sec: pd.Series) -> pd.Series:
    """Convert official LANL relative integer seconds to deterministic UTC timestamps."""
    base = pd.Timestamp(LANL_REFERENCE_EPOCH_UTC, tz="UTC")
    return (base + pd.to_timedelta(series_sec.astype("int64"), unit="s")).dt.tz_localize(None)


def _open_bz2_text(source: Union[str, Path, bytes]) -> io.TextIOWrapper:
    if isinstance(source, bytes):
        return io.TextIOWrapper(bz2.BZ2File(io.BytesIO(source), mode="rb"), encoding="utf-8", errors="replace")
    p = Path(source).resolve()
    if not p.exists() or not p.is_file():
        raise FileNotFoundError(f"LANL BZ2 file not found: {p}")
    return bz2.open(p, mode="rt", encoding="utf-8", errors="replace")


def stream_lanl_bz2_chunks(
    source: Union[str, Path, bytes],
    chunk_size: int = 25_000,
    max_records: Optional[int] = None,
) -> Tuple[Iterator[pd.DataFrame], LANLIngestionStats]:
    """
    Create a streaming chunk iterator over a LANL .bz2 authentication file.

    Does NOT load the entire compressed file into RAM. Each yielded DataFrame is
    already validated, chronologically ordered within the chunk, and mapped to
    CYBER ECHO's standard schema without inventing timestamps or extra fields.
    """
    source_name = str(source) if not isinstance(source, bytes) else "uploaded_lanl.bz2"
    stats = LANLIngestionStats(
        source_name=source_name,
        total_lines_read=0,
        valid_records=0,
        invalid_records=0,
        chunks_processed=0,
        min_time_seconds=None,
        max_time_seconds=None,
        distinct_users=0,
        distinct_computers=0,
        chronological_order_verified=True,
        warnings=[],
    )

    seen_users: set[str] = set()
    seen_computers: set[str] = set()

    def _iterator() -> Iterator[pd.DataFrame]:
        last_time_seen: Optional[int] = None
        global_row_idx = 0

        with _open_bz2_text(source) as fh:
            reader = csv.reader(fh)
            time_idx, user_idx, comp_idx = 0, 1, 2
            header_checked = False

            batch_times: List[int] = []
            batch_users: List[str] = []
            batch_comps: List[str] = []
            batch_ids: List[str] = []

            def _flush_batch() -> pd.DataFrame:
                df = pd.DataFrame(
                    {
                        "event_id": batch_ids,
                        "timestamp": _convert_lanl_seconds_to_utc(pd.Series(batch_times, dtype="int64")),
                        "user_id": pd.Series(batch_users, dtype="string"),
                        "machine_id": pd.Series(batch_comps, dtype="string"),
                        "event_type": "login",
                        "resource": pd.Series(batch_comps, dtype="string"),
                        "action": "authentication",
                        "source_ip": "0.0.0.0",
                        "status": "observed",
                        "dataset_source": "lanl",
                        "_lanl_time_sec": pd.Series(batch_times, dtype="int64"),
                    }
                )
                df = df.sort_values(["_lanl_time_sec", "event_id"], kind="mergesort").reset_index(drop=True)
                df = df.drop(columns=["_lanl_time_sec"])
                stats.chunks_processed += 1
                return df

            for row in reader:
                if max_records is not None and stats.valid_records >= max_records:
                    break

                if not row or all(not cell.strip() for cell in row):
                    continue

                stats.total_lines_read += 1

                # Detect optional header row on first non-empty line
                if not header_checked:
                    header_checked = True
                    lowered = [c.strip().lower() for c in row]
                    if "time" in lowered and ("user" in lowered or "src_user" in lowered):
                        time_idx = lowered.index("time")
                        user_idx = lowered.index("user") if "user" in lowered else lowered.index("src_user")
                        if "computer" in lowered:
                            comp_idx = lowered.index("computer")
                        elif "dst_computer" in lowered:
                            comp_idx = lowered.index("dst_computer")
                        elif "src_computer" in lowered:
                            comp_idx = lowered.index("src_computer")
                        else:
                            raise ValueError(
                                "Invalid LANL header: expected 'time', 'user', and 'computer' columns."
                            )
                        continue

                if len(row) <= max(time_idx, user_idx, comp_idx):
                    stats.invalid_records += 1
                    continue

                raw_t = row[time_idx].strip()
                raw_u = row[user_idx].strip()
                raw_c = row[comp_idx].strip()

                if not raw_t or not raw_u or not raw_c or raw_u == "?" or raw_c == "?":
                    stats.invalid_records += 1
                    continue

                try:
                    t_sec = int(float(raw_t))
                    if t_sec < 0:
                        stats.invalid_records += 1
                        continue
                except ValueError:
                    stats.invalid_records += 1
                    continue

                if last_time_seen is not None and t_sec < last_time_seen:
                    stats.chronological_order_verified = False
                last_time_seen = t_sec

                if stats.min_time_seconds is None or t_sec < stats.min_time_seconds:
                    stats.min_time_seconds = t_sec
                if stats.max_time_seconds is None or t_sec > stats.max_time_seconds:
                    stats.max_time_seconds = t_sec

                seen_users.add(raw_u)
                seen_computers.add(raw_c)

                batch_times.append(t_sec)
                batch_users.append(raw_u)
                batch_comps.append(raw_c)
                batch_ids.append(_make_lanl_event_id(t_sec, raw_u, raw_c, global_row_idx))
                global_row_idx += 1
                stats.valid_records += 1

                if len(batch_times) >= chunk_size:
                    yield _flush_batch()
                    batch_times.clear()
                    batch_users.clear()
                    batch_comps.clear()
                    batch_ids.clear()

            if batch_times:
                yield _flush_batch()

            stats.distinct_users = len(seen_users)
            stats.distinct_computers = len(seen_computers)
            if not stats.chronological_order_verified:
                stats.warnings.append(
                    "Out-of-order timestamps detected in source stream; records were sorted chronologically per chunk."
                )

    return _iterator(), stats


def ingest_lanl_bz2(
    source: Union[str, Path, bytes],
    chunk_size: int = 25_000,
    max_records: Optional[int] = 100_000,
) -> Tuple[pd.DataFrame, LANLIngestionStats]:
    """
    Stream-read a LANL .bz2 file in chunks up to max_records and return a combined
    chronologically ordered DataFrame along with ingestion statistics.
    """
    iterator, stats = stream_lanl_bz2_chunks(
        source=source,
        chunk_size=chunk_size,
        max_records=max_records,
    )
    chunks = list(iterator)
    if not chunks:
        return pd.DataFrame(), stats

    combined = pd.concat(chunks, ignore_index=True)
    combined = combined.sort_values(["timestamp", "event_id"], kind="mergesort").reset_index(drop=True)
    # Convert string dtypes to standard object/str for downstream scikit-learn/sqlite compatibility
    for col in ("user_id", "machine_id", "resource"):
        combined[col] = combined[col].astype(str)
    return combined, stats
