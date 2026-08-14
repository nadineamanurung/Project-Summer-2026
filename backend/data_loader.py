"""
backend/data_loader.py

Handles reading and writing SenseAir sensor CSV data.

This module is intentionally simple: CSV is the storage layer for the MVP.
Swap this out for a database later without touching the rest of the pipeline,
as long as the returned DataFrame keeps the same columns.

ROBUSTNESS NOTE:
Real-world CSVs -- especially ones exported from Excel with a non-US locale,
or hand-edited by different teammates -- often deviate slightly from the
canonical schema: semicolon delimiters instead of commas, inconsistent
column-name casing, or a separate `date` column instead of one combined
`timestamp`. load_readings() normalizes all of that automatically so every
teammate's CSV exports work without manual reformatting first. See
_normalize_columns() below for exactly what's handled.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import pandas as pd

# Canonical column order for the SenseAir data schema.
REQUIRED_COLUMNS = [
    "timestamp",
    "device_id",
    "zone_1_co_ppm",
    "zone_2_co_ppm",
    "zone_3_co_ppm",
    "temperature_c",
    "humidity_percent",
    "fan_state",
]

ZONE_COLUMNS = ["zone_1_co_ppm", "zone_2_co_ppm", "zone_3_co_ppm"]


def _read_csv_flexible(path: Path) -> pd.DataFrame:
    """
    Read a CSV trying to auto-sniff the delimiter (comma vs semicolon),
    since Excel exports on some locales default to semicolon-delimited
    "CSV" files.
    """
    df = pd.read_csv(path, sep=None, engine="python")
    # If sniffing still produced a single squashed column (can happen on a
    # very small file), retry explicitly with semicolon.
    if df.shape[1] == 1 and ";" in df.columns[0]:
        df = pd.read_csv(path, sep=";")
    return df


def _normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Lowercase column names, and combine a separate `date` + time-only
    `timestamp` column into one full datetime `timestamp` column if needed.
    """
    df = df.copy()
    df.columns = [c.strip().lower() for c in df.columns]

    if "date" in df.columns and "timestamp" in df.columns:
        # If `timestamp` looks like it's missing a date part (e.g. "18:00:00"),
        # combine it with `date`. If timestamp already has a date, leave it.
        sample = str(df["timestamp"].dropna().iloc[0]) if df["timestamp"].notna().any() else ""
        looks_time_only = len(sample) <= 8 and sample.count(":") == 2
        if looks_time_only:
            df["timestamp"] = df["date"].astype(str).str.strip() + " " + df["timestamp"].astype(str).str.strip()
        df = df.drop(columns=["date"])

    return df


def load_readings(csv_path: str) -> pd.DataFrame:
    """
    Load sensor readings from a CSV file into a DataFrame.

    - Auto-detects comma vs semicolon delimiters.
    - Normalizes column name casing and a split date/timestamp into the
      canonical schema (see _normalize_columns).
    - Ensures all REQUIRED_COLUMNS exist (missing ones, e.g. an absent
      zone_3, are added as NaN), so the rest of the pipeline never has to
      guess.
    - Sorts by timestamp ascending.

    Returns an empty (but correctly-columned) DataFrame if the file has
    no data rows yet.
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Readings file not found: {csv_path}")

    df = _read_csv_flexible(path)
    df = _normalize_columns(df)

    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            df[col] = pd.NA

    if not df.empty:
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce", format="mixed")
        df = df.sort_values("timestamp").reset_index(drop=True)

    numeric_cols = ZONE_COLUMNS + ["temperature_c", "humidity_percent"]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    return df[REQUIRED_COLUMNS]


def get_latest_readings(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """
    Return the most recent `n` readings, sorted oldest -> newest
    (so index -1 is always "now", which is what slope/rolling calcs expect).
    """
    if df.empty:
        return df
    return df.sort_values("timestamp").tail(n).reset_index(drop=True)


def append_reading(csv_path: str, reading_dict: dict) -> None:
    """
    Append a single new reading to the CSV file (used by POST /sensor-reading).

    - Validates that required fields are present (zone_3 and env fields may
      be missing/None -- those are optional).
    - Writes header only if the file doesn't exist yet.
    """
    path = Path(csv_path)

    required_fields = ["timestamp", "device_id", "zone_1_co_ppm", "zone_2_co_ppm", "fan_state"]
    missing = [f for f in required_fields if f not in reading_dict or reading_dict[f] in (None, "")]
    if missing:
        raise ValueError(f"Missing required fields for sensor reading: {missing}")

    row = {col: reading_dict.get(col, "") for col in REQUIRED_COLUMNS}
    row_df = pd.DataFrame([row])

    write_header = not path.exists() or os.path.getsize(path) == 0
    row_df.to_csv(path, mode="a", header=write_header, index=False)


def detect_active_zones(df: pd.DataFrame) -> list[str]:
    """
    Determine which zone columns actually have data (i.e. a sensor is
    physically present/reporting), so the system works with 2 or 3 zones.

    A zone is considered "active" if at least one non-null value exists.
    """
    if df.empty:
        return []
    active = [col for col in ZONE_COLUMNS if df[col].notna().any()]
    return active


if __name__ == "__main__":
    # Quick manual smoke test: run `python -m backend.data_loader` from repo root.
    sample_path = "data/sample_readings.csv"
    data = load_readings(sample_path)
    print(f"Loaded {len(data)} rows from {sample_path}")
    print("Active zones:", detect_active_zones(data))
    print(get_latest_readings(data, n=5))
