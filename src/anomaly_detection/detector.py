"""Statistical anomaly detection using NumPy (Z-score, IQR, and Std-Dev thresholds)."""

from __future__ import annotations

from typing import Any, Dict, Tuple

import numpy as np
import pandas as pd

from src.data_ingestion.loader import load_all_datasets
from src.utils.logger import get_logger

logger = get_logger(__name__)


def compute_zscore_flags(values: np.ndarray, threshold: float = 3.0) -> Tuple[np.ndarray, np.ndarray]:
    """Return boolean anomaly mask and computed Z-scores for a 1D NumPy array."""
    arr = np.asarray(values, dtype=float)
    mean = float(np.mean(arr))
    std = float(np.std(arr, ddof=1)) if arr.size > 1 else 0.0
    if std == 0.0:
        return np.zeros(arr.shape, dtype=bool), np.zeros(arr.shape, dtype=float)
    z_scores = (arr - mean) / std
    return np.abs(z_scores) > threshold, z_scores


def compute_iqr_flags(
    values: np.ndarray,
    multiplier: float = 1.5,
) -> Tuple[np.ndarray, float, float]:
    """Return boolean outlier mask plus lower and upper IQR fence bounds."""
    arr = np.asarray(values, dtype=float)
    q1, q3 = np.percentile(arr, [25.0, 75.0])
    iqr = float(q3 - q1)
    lower_fence = float(q1 - multiplier * iqr)
    upper_fence = float(q3 + multiplier * iqr)
    flags = (arr < lower_fence) | (arr > upper_fence)
    return flags, lower_fence, upper_fence


def compute_std_threshold_flags(
    values: np.ndarray,
    k: float = 2.5,
    upper_only: bool = True,
) -> Tuple[np.ndarray, float, float]:
    """Flag readings exceeding mean + k*std (or outside mean +/- k*std)."""
    arr = np.asarray(values, dtype=float)
    mean = float(np.mean(arr))
    std = float(np.std(arr, ddof=1)) if arr.size > 1 else 0.0
    lower = mean - k * std
    upper = mean + k * std
    if upper_only:
        return arr > upper, lower, upper
    return (arr < lower) | (arr > upper), lower, upper


def detect_production_anomalies(production_df: pd.DataFrame) -> pd.DataFrame:
    """Identify abnormal production batches across defect rate, volume, and cycle duration."""
    if production_df.empty:
        return pd.DataFrame()

    df = production_df.copy()
    df["defect_rate_pct"] = (df["units_failed"] / df["units_produced"] * 100.0).round(2)

    dr_vals = df["defect_rate_pct"].to_numpy(dtype=float)
    vol_vals = df["units_produced"].to_numpy(dtype=float)
    dur_vals = df["production_duration"].to_numpy(dtype=float)

    dr_z_flag, dr_z = compute_zscore_flags(dr_vals, threshold=3.0)
    dr_iqr_flag, _, dr_upper = compute_iqr_flags(dr_vals, multiplier=1.5)
    vol_z_flag, vol_z = compute_zscore_flags(vol_vals, threshold=3.0)
    dur_std_flag, _, dur_upper = compute_std_threshold_flags(dur_vals, k=2.5, upper_only=True)

    df["defect_rate_zscore"] = np.round(dr_z, 2)
    df["volume_zscore"] = np.round(vol_z, 2)

    # Focus on high-side defect/duration anomalies and extreme batch volume spikes
    high_dr = (dr_z_flag & (dr_z > 0)) | (dr_iqr_flag & (dr_vals > dr_upper))
    any_flag = high_dr | vol_z_flag | dur_std_flag

    anomalies = df.loc[any_flag].copy()
    if anomalies.empty:
        return anomalies

    reasons = []
    for idx in anomalies.index:
        parts = []
        if high_dr[df.index.get_loc(idx)]:
            parts.append(
                f"Defect rate {df.at[idx, 'defect_rate_pct']:.2f}% exceeds IQR upper fence ({dr_upper:.2f}%) "
                f"with Z-score={df.at[idx, 'defect_rate_zscore']:.2f}"
            )
        if vol_z_flag[df.index.get_loc(idx)]:
            parts.append(
                f"Batch volume {df.at[idx, 'units_produced']} units is a Z-score outlier (Z={df.at[idx, 'volume_zscore']:.2f})"
            )
        if dur_std_flag[df.index.get_loc(idx)]:
            parts.append(
                f"Duration {df.at[idx, 'production_duration']:.2f}h exceeds mean+2.5*std threshold ({dur_upper:.2f}h)"
            )
        reasons.append("; ".join(parts))

    anomalies["anomaly_reason"] = reasons
    logger.info("Detected %d production anomalies out of %d batches", len(anomalies), len(df))
    return anomalies.sort_values("defect_rate_zscore", ascending=False).reset_index(drop=True)


def detect_machine_anomalies(machine_df: pd.DataFrame) -> pd.DataFrame:
    """Detect abnormal machine temperature, vibration, and downtime readings."""
    if machine_df.empty:
        return pd.DataFrame()

    df = machine_df.copy()
    temp_vals = df["temperature"].to_numpy(dtype=float)
    vib_vals = df["vibration_level"].to_numpy(dtype=float)
    down_vals = df["downtime_hours"].to_numpy(dtype=float)

    temp_z_flag, temp_z = compute_zscore_flags(temp_vals, threshold=3.0)
    temp_iqr_flag, _, temp_upper = compute_iqr_flags(temp_vals, multiplier=1.5)
    vib_z_flag, vib_z = compute_zscore_flags(vib_vals, threshold=3.0)
    vib_iqr_flag, _, vib_upper = compute_iqr_flags(vib_vals, multiplier=1.5)
    down_std_flag, _, down_upper = compute_std_threshold_flags(down_vals, k=2.5, upper_only=True)

    df["temp_zscore"] = np.round(temp_z, 2)
    df["vibration_zscore"] = np.round(vib_z, 2)

    high_temp = (temp_z_flag & (temp_z > 0)) | (temp_iqr_flag & (temp_vals > temp_upper))
    high_vib = (vib_z_flag & (vib_z > 0)) | (vib_iqr_flag & (vib_vals > vib_upper))
    any_flag = high_temp | high_vib | down_std_flag

    anomalies = df.loc[any_flag].copy()
    if anomalies.empty:
        return anomalies

    reasons = []
    for idx in anomalies.index:
        pos = df.index.get_loc(idx)
        parts = []
        if high_temp[pos]:
            parts.append(
                f"High temperature {df.at[idx, 'temperature']:.1f}C (> IQR fence {temp_upper:.1f}C, Z={df.at[idx, 'temp_zscore']:.2f})"
            )
        if high_vib[pos]:
            parts.append(
                f"High vibration {df.at[idx, 'vibration_level']:.2f} mm/s (> IQR fence {vib_upper:.2f}, Z={df.at[idx, 'vibration_zscore']:.2f})"
            )
        if down_std_flag[pos]:
            parts.append(
                f"Elevated downtime {df.at[idx, 'downtime_hours']:.2f}h (> mean+2.5*std={down_upper:.2f}h)"
            )
        reasons.append("; ".join(parts))

    anomalies["anomaly_reason"] = reasons
    logger.info("Detected %d machine anomalies out of %d telemetry logs", len(anomalies), len(df))
    return anomalies.sort_values(["temp_zscore", "vibration_zscore"], ascending=False).reset_index(drop=True)


def run_anomaly_detection(datasets: Dict[str, pd.DataFrame] | None = None) -> Dict[str, Any]:
    """Run statistical anomaly detection across production and machine telemetry."""
    data = datasets or load_all_datasets(source="processed")
    prod_anomalies = detect_production_anomalies(data["production"])
    machine_anomalies = detect_machine_anomalies(data["machine_performance"])

    return {
        "summary": {
            "production_anomalies_count": int(len(prod_anomalies)),
            "machine_anomalies_count": int(len(machine_anomalies)),
            "top_anomalous_factory_production": (
                str(prod_anomalies["factory_id"].mode().iloc[0]) if not prod_anomalies.empty else "N/A"
            ),
            "top_anomalous_factory_machine": (
                str(machine_anomalies["factory_id"].mode().iloc[0]) if not machine_anomalies.empty else "N/A"
            ),
        },
        "production_anomalies": prod_anomalies,
        "machine_anomalies": machine_anomalies,
    }


if __name__ == "__main__":
    out = run_anomaly_detection()
    print("=== ANOMALY DETECTION SUMMARY ===")
    print(out["summary"])
    print("\nTop 5 Production Anomalies:")
    print(out["production_anomalies"][["production_id", "factory_id", "production_line", "defect_rate_pct", "anomaly_reason"]].head(5).to_string(index=False))
    print("\nTop 5 Machine Anomalies:")
    print(out["machine_anomalies"][["machine_id", "factory_id", "temperature", "vibration_level", "anomaly_reason"]].head(5).to_string(index=False))
