"""Phase 6 unit tests for statistical anomaly detection (Z-score, IQR, Std-Dev)."""

import numpy as np
import pandas as pd

from src.anomaly_detection.detector import (
    compute_iqr_flags,
    compute_std_threshold_flags,
    compute_zscore_flags,
    detect_machine_anomalies,
    detect_production_anomalies,
)


def test_numpy_statistical_detectors() -> None:
    """Verify Z-score, IQR, and Std-Dev methods flag synthetic outliers accurately."""
    vals = np.array([10.0, 10.5, 9.8, 10.2, 10.1, 9.9, 10.3, 10.0, 10.1, 10.2, 50.0])

    z_flags, z_scores = compute_zscore_flags(vals, threshold=2.5)
    assert z_flags[-1]
    assert not z_flags[0]
    assert z_scores[-1] > 2.5

    iqr_flags, lower, upper = compute_iqr_flags(vals, multiplier=1.5)
    assert iqr_flags[-1]
    assert upper < 50.0

    std_flags, _, std_upper = compute_std_threshold_flags(vals, k=2.0, upper_only=True)
    assert std_flags[-1]
    assert std_upper < 50.0


def test_constant_array_returns_no_zscore_anomalies() -> None:
    """Zero-variance input should not divide by zero."""
    vals = np.array([5.0, 5.0, 5.0, 5.0])
    flags, scores = compute_zscore_flags(vals)
    assert not flags.any()
    assert np.all(scores == 0.0)


def test_detect_production_and_machine_anomalies_include_reasons() -> None:
    """Flagged production and machine records must carry human-readable explanations."""
    prod = pd.DataFrame(
        {
            "production_id": [f"P{i}" for i in range(12)],
            "factory_id": ["FAC-01"] * 12,
            "production_line": ["LINE-A"] * 12,
            "units_produced": [500] * 11 + [2500],
            "units_passed": [485] * 10 + [350, 2425],
            "units_failed": [15] * 10 + [150, 75],
            "production_duration": [7.8] * 11 + [12.0],
        }
    )
    prod_anom = detect_production_anomalies(prod)
    assert len(prod_anom) >= 2
    assert "anomaly_reason" in prod_anom.columns
    assert prod_anom["anomaly_reason"].str.len().gt(10).all()

    mch = pd.DataFrame(
        {
            "machine_id": [f"M{i}" for i in range(12)],
            "factory_id": ["FAC-03"] * 12,
            "temperature": [65.0] * 11 + [112.0],
            "vibration_level": [2.2] * 11 + [9.5],
            "downtime_hours": [0.8] * 11 + [8.5],
        }
    )
    mch_anom = detect_machine_anomalies(mch)
    assert len(mch_anom) == 1
    assert "112.0C" in mch_anom.iloc[0]["anomaly_reason"]
    assert "9.50 mm/s" in mch_anom.iloc[0]["anomaly_reason"]
