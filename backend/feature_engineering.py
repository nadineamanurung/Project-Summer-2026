"""
backend/feature_engineering.py

Turns raw sensor readings (from data_loader) into the derived features the
risk and forecast engines need: current max/avg CO, which zone is worst,
how fast CO is changing, how long it's been elevated, and how well the fan
is actually working.

All functions take a DataFrame of readings (oldest -> newest, as returned by
data_loader.get_latest_readings) plus config values, and are pure/stateless
so they're easy to unit test.
"""

from __future__ import annotations

from typing import Optional

import numpy as np
import pandas as pd

from backend.data_loader import ZONE_COLUMNS, detect_active_zones


def compute_max_co(df: pd.DataFrame, active_zones: Optional[list[str]] = None) -> pd.Series:
    """
    Row-wise maximum CO reading across active zones.

    Returns a Series aligned to df's index. Missing/inactive zones are
    ignored automatically since they'll be NaN and pandas' max skips NaN.
    """
    zones = active_zones or detect_active_zones(df)
    if not zones:
        return pd.Series([np.nan] * len(df), index=df.index)
    return df[zones].max(axis=1)


def compute_avg_co(df: pd.DataFrame, active_zones: Optional[list[str]] = None) -> pd.Series:
    """Row-wise average CO reading across active zones."""
    zones = active_zones or detect_active_zones(df)
    if not zones:
        return pd.Series([np.nan] * len(df), index=df.index)
    return df[zones].mean(axis=1)


def compute_highest_risk_zone(latest_row: pd.Series, active_zones: Optional[list[str]] = None) -> Optional[str]:
    """
    Given the single latest reading (a Series, e.g. df.iloc[-1]), return the
    name of the zone column with the highest CO value, or None if no active
    zone has data.
    """
    zones = active_zones or [z for z in ZONE_COLUMNS if pd.notna(latest_row.get(z))]
    if not zones:
        return None
    values = {z: latest_row[z] for z in zones if pd.notna(latest_row[z])}
    if not values:
        return None
    return max(values, key=values.get)


def compute_smoothed_slope(
    max_co_series: pd.Series,
    window: int = 5,
    interval_minutes: float = 1.0,
) -> float:
    """
    Estimate the current CO growth rate (ppm/min) using a smoothed slope
    over the last `window` readings.

    Method: simple linear regression (least squares) of max_co against time
    index over the last `window` points. This smooths out single-reading
    sensor noise better than a naive two-point difference.

    Falls back to a simple two-point difference if there aren't enough
    readings for a stable window regression.
    """
    series = max_co_series.dropna()
    if len(series) < 2:
        return 0.0

    if len(series) < window:
        # Not enough data for a full window: use latest - previous.
        delta = series.iloc[-1] - series.iloc[-2]
        return float(delta / interval_minutes)

    recent = series.iloc[-window:].to_numpy()
    x = np.arange(len(recent), dtype=float) * interval_minutes  # time in minutes
    # np.polyfit returns [slope, intercept] for a degree-1 fit.
    slope, _intercept = np.polyfit(x, recent, deg=1)
    return float(slope)


def compute_rolling_avg(max_co_series: pd.Series, window: int) -> float:
    """
    Rolling average of max CO over the last `window` readings.
    Returns NaN-safe average using whatever data is available if there are
    fewer than `window` readings (does not fail on short history).
    """
    series = max_co_series.dropna()
    if series.empty:
        return float("nan")
    return float(series.iloc[-window:].mean())


def compute_elevated_duration(
    max_co_series: pd.Series,
    timestamps: pd.Series,
    elevated_threshold_ppm: float,
) -> float:
    """
    How many minutes max CO has been continuously at/above
    `elevated_threshold_ppm`, counting backward from the most recent reading.

    Stops counting as soon as it hits a reading below the threshold (or a
    gap in data). Returns 0.0 if the latest reading itself is below
    threshold.
    """
    series = max_co_series.dropna()
    ts = timestamps.loc[series.index]

    if series.empty or series.iloc[-1] < elevated_threshold_ppm:
        return 0.0

    # Walk backward from the last reading while CO stays >= threshold.
    count_start_idx = len(series) - 1
    for i in range(len(series) - 1, -1, -1):
        if series.iloc[i] < elevated_threshold_ppm:
            break
        count_start_idx = i

    duration = (ts.iloc[-1] - ts.iloc[count_start_idx]).total_seconds() / 60.0
    return float(max(duration, 0.0))


def estimate_fan_effectiveness(
    df: pd.DataFrame,
    max_co_series: pd.Series,
    default_ppm_per_min: float,
    min_readings_required: int = 5,
    interval_minutes: float = 1.0,
) -> float:
    """
    Estimate how many ppm/min the fan reduces CO by, based on historical
    periods where fan_state == "ON" and CO was falling.

    If there isn't enough historical ON-fan data yet, falls back to the
    configured default (e.g. 1.5 ppm/min) -- this is expected early in a
    deployment's life, and Nadine can revise the default in risk_config.yaml
    as real data accumulates.

    Returns a POSITIVE number representing ppm/min of reduction (i.e. the
    magnitude of the negative slope during fan-ON decreasing periods).
    """
    fan_on_mask = df["fan_state"].astype(str).str.upper() == "ON"
    co_on = max_co_series[fan_on_mask].dropna()

    if len(co_on) < min_readings_required:
        return float(default_ppm_per_min)

    # Look at consecutive-index differences while fan is ON; keep only the
    # negative ones (CO actually decreasing), take the median magnitude.
    diffs = co_on.diff().dropna()
    decreasing = diffs[diffs < 0]

    if len(decreasing) < min_readings_required:
        return float(default_ppm_per_min)

    median_decrease_per_reading = decreasing.median()
    ppm_per_min = abs(median_decrease_per_reading) / interval_minutes
    return float(ppm_per_min)


def fan_is_working(current_slope: float, fan_state: str) -> bool:
    """
    True if fan is ON and CO slope is negative (i.e. actually decreasing).
    False if fan is OFF, or fan is ON but CO is still rising/flat.
    """
    return str(fan_state).upper() == "ON" and current_slope < 0


def compute_features(df: pd.DataFrame, config: dict, interval_minutes: float = 1.0) -> dict:
    """
    Main entry point: given the recent readings DataFrame (oldest -> newest)
    and the loaded risk_config dict, compute the full feature set used by
    the forecast and risk engines.

    Returns a plain dict (JSON-serializable-friendly) so it's easy to pass
    around, log, or return from an API endpoint.
    """
    if df.empty:
        raise ValueError("Cannot compute features on an empty readings DataFrame.")

    active_zones = detect_active_zones(df)
    max_co_series = compute_max_co(df, active_zones)
    avg_co_series = compute_avg_co(df, active_zones)

    latest_row = df.iloc[-1]
    current_max_co = float(max_co_series.iloc[-1]) if pd.notna(max_co_series.iloc[-1]) else 0.0
    current_avg_co = float(avg_co_series.iloc[-1]) if pd.notna(avg_co_series.iloc[-1]) else 0.0

    highest_risk_zone = compute_highest_risk_zone(latest_row, active_zones)

    forecast_cfg = config.get("forecast", {})
    slope_window = forecast_cfg.get("rolling_slope_window_readings", 5)
    short_window = forecast_cfg.get("rolling_avg_short_window_readings", 5)
    long_window = forecast_cfg.get("rolling_avg_long_window_readings", 15)
    default_fan_eff = forecast_cfg.get("default_fan_effectiveness_ppm_per_min", 1.5)
    min_readings_for_fan_eff = forecast_cfg.get("min_readings_for_fan_effectiveness_estimate", 5)

    elevated_threshold = config.get("exposure_component", {}).get("elevated_threshold_ppm", 10)

    co_slope = compute_smoothed_slope(max_co_series, window=slope_window, interval_minutes=interval_minutes)
    rolling_avg_5min = compute_rolling_avg(max_co_series, window=short_window)
    rolling_avg_15min = compute_rolling_avg(max_co_series, window=long_window)
    elevated_duration = compute_elevated_duration(max_co_series, df["timestamp"], elevated_threshold)
    fan_effectiveness = estimate_fan_effectiveness(
        df, max_co_series, default_fan_eff, min_readings_for_fan_eff, interval_minutes
    )
    fan_working = fan_is_working(co_slope, latest_row["fan_state"])

    return {
        "timestamp": latest_row["timestamp"],
        "device_id": latest_row["device_id"],
        "active_zones": active_zones,
        "max_co_ppm": round(current_max_co, 2),
        "avg_co_ppm": round(current_avg_co, 2),
        "highest_risk_zone": highest_risk_zone,
        "co_slope_ppm_per_min": round(co_slope, 3),
        "rolling_avg_5min": round(rolling_avg_5min, 2) if pd.notna(rolling_avg_5min) else None,
        "rolling_avg_15min": round(rolling_avg_15min, 2) if pd.notna(rolling_avg_15min) else None,
        "elevated_duration_min": round(elevated_duration, 2),
        "fan_state": str(latest_row["fan_state"]),
        "fan_effectiveness_ppm_per_min": round(fan_effectiveness, 3),
        "fan_is_working": fan_working,
    }


if __name__ == "__main__":
    # Manual smoke test: python -m backend.feature_engineering (run from repo root)
    import yaml
    from backend.data_loader import load_readings, get_latest_readings

    df_all = load_readings("data/sample_readings.csv")
    recent = get_latest_readings(df_all, n=15)

    with open("config/risk_config.yaml") as f:
        risk_cfg = yaml.safe_load(f)

    features = compute_features(recent, risk_cfg)
    for k, v in features.items():
        print(f"{k}: {v}")
