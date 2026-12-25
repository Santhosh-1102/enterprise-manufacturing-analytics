"""Exploratory data analysis utilities using Pandas and NumPy."""

from typing import Any, Dict, Iterable, List

import numpy as np
import pandas as pd

from src.data_ingestion.loader import load_all_datasets
from src.utils.logger import get_logger

logger = get_logger(__name__)


def profile_dataframe(df: pd.DataFrame, name: str) -> Dict[str, Any]:
    """Summarize shape, memory footprint, missing values, and duplicate rows."""
    null_counts = df.isna().sum()
    null_pct = (null_counts / max(len(df), 1) * 100).round(2)

    missing_summary = {
        col: {"count": int(null_counts[col]), "pct": float(null_pct[col])}
        for col in df.columns
        if null_counts[col] > 0
    }

    return {
        "dataset": name,
        "rows": int(len(df)),
        "columns": int(df.shape[1]),
        "duplicate_rows": int(df.duplicated().sum()),
        "total_missing_cells": int(null_counts.sum()),
        "missing_by_column": missing_summary,
        "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
        "memory_mb": round(float(df.memory_usage(deep=True).sum()) / (1024 * 1024), 2),
    }


def summarize_numeric_stats(df: pd.DataFrame, columns: Iterable[str]) -> pd.DataFrame:
    """Compute NumPy descriptive statistics and percentiles for numeric columns.

    Non-numeric strings (e.g., ``"INVALID_NUM"``) are coerced to NaN before
    calculating statistics so raw files can be profiled safely.
    """
    rows: List[Dict[str, Any]] = []

    for col in columns:
        if col not in df.columns:
            logger.warning("Skipping missing column '%s' during numeric profiling", col)
            continue

        numeric_series = pd.to_numeric(df[col], errors="coerce").dropna()
        values = numeric_series.to_numpy(dtype=float)

        if values.size == 0:
            logger.warning("Column '%s' has no valid numeric values", col)
            continue

        q25, q50, q75, p95, p99 = np.percentile(values, [25, 50, 75, 95, 99])
        rows.append(
            {
                "column": col,
                "valid_count": int(values.size),
                "mean": round(float(np.mean(values)), 3),
                "median": round(float(q50), 3),
                "std": round(float(np.std(values, ddof=1)) if values.size > 1 else 0.0, 3),
                "min": round(float(np.min(values)), 3),
                "q25": round(float(q25), 3),
                "q75": round(float(q75), 3),
                "iqr": round(float(q75 - q25), 3),
                "p95": round(float(p95), 3),
                "p99": round(float(p99), 3),
                "max": round(float(np.max(values)), 3),
            }
        )

    return pd.DataFrame(rows)


def detect_non_numeric_values(df: pd.DataFrame, expected_numeric_cols: Iterable[str]) -> Dict[str, Dict[str, Any]]:
    """Identify non-null values that fail numeric conversion in numeric columns."""
    findings: Dict[str, Dict[str, Any]] = {}

    for col in expected_numeric_cols:
        if col not in df.columns:
            continue
        non_null = df[col].dropna()
        coerced = pd.to_numeric(non_null, errors="coerce")
        bad_mask = coerced.isna()

        if bad_mask.any():
            bad_values = non_null[bad_mask].astype(str)
            findings[col] = {
                "invalid_count": int(bad_mask.sum()),
                "sample_values": bad_values.value_counts().head(5).to_dict(),
            }

    return findings


def inspect_date_formats(df: pd.DataFrame, date_cols: Iterable[str]) -> Dict[str, Dict[str, Any]]:
    """Check how many dates parse strictly as ISO ``YYYY-MM-DD`` vs non-ISO or invalid."""
    report: Dict[str, Dict[str, Any]] = {}

    for col in date_cols:
        if col not in df.columns:
            continue
        non_null = df[col].dropna().astype(str).str.strip()
        iso_parsed = pd.to_datetime(non_null, format="%Y-%m-%d", errors="coerce")
        flex_parsed = pd.to_datetime(non_null, format="mixed", dayfirst=True, errors="coerce")

        non_iso_valid = int((iso_parsed.isna() & flex_parsed.notna()).sum())
        completely_invalid = int(flex_parsed.isna().sum())

        report[col] = {
            "total_non_null": int(len(non_null)),
            "valid_iso": int(iso_parsed.notna().sum()),
            "non_iso_parseable": non_iso_valid,
            "unparseable_invalid": completely_invalid,
            "bad_samples": non_null[iso_parsed.isna()].value_counts().head(5).to_dict(),
        }

    return report


def inspect_categorical_distributions(
    df: pd.DataFrame,
    columns: Iterable[str],
    top_n: int = 10,
) -> Dict[str, Dict[str, int]]:
    """Return top category counts (including case/format variants) for quick inspection."""
    distributions: Dict[str, Dict[str, int]] = {}
    for col in columns:
        if col not in df.columns:
            continue
        counts = df[col].fillna("<MISSING>").astype(str).value_counts().head(top_n)
        distributions[col] = {str(k): int(v) for k, v in counts.items()}
    return distributions


def explore_production_overview(prod_df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """Build quick exploratory aggregations by factory, shift, and product on raw production data."""
    working = prod_df.copy()
    for col in ("units_produced", "units_passed", "units_failed", "production_duration"):
        working[col] = pd.to_numeric(working[col], errors="coerce")

    # Filter out negative/impossible placeholders just for initial directional exploration
    sane = working[
        (working["units_produced"] > 0)
        & (working["units_passed"] >= 0)
        & (working["units_passed"] <= working["units_produced"])
    ].copy()
    sane["yield_pct"] = (sane["units_passed"] / sane["units_produced"]) * 100

    by_factory = (
        sane.groupby("factory_id", dropna=False)
        .agg(
            batches=("production_id", "count"),
            total_produced=("units_produced", "sum"),
            total_failed=("units_failed", "sum"),
            avg_yield_pct=("yield_pct", "mean"),
            avg_duration_hr=("production_duration", "mean"),
        )
        .round(2)
        .reset_index()
    )

    by_shift = (
        sane.groupby("shift", dropna=False)
        .agg(
            batches=("production_id", "count"),
            avg_produced=("units_produced", "mean"),
            avg_yield_pct=("yield_pct", "mean"),
            avg_duration_hr=("production_duration", "mean"),
        )
        .round(2)
        .reset_index()
    )

    by_product = (
        sane.groupby("product_id", dropna=False)
        .agg(
            batches=("production_id", "count"),
            total_produced=("units_produced", "sum"),
            avg_yield_pct=("yield_pct", "mean"),
        )
        .round(2)
        .reset_index()
    )

    return {"by_factory": by_factory, "by_shift": by_shift, "by_product": by_product}


def run_eda_summary(source: str = "raw") -> Dict[str, Any]:
    """Run exploratory profiling across all five manufacturing datasets."""
    datasets = load_all_datasets(source=source)

    numeric_cols_map = {
        "factories": ["production_capacity"],
        "production": ["units_produced", "units_passed", "units_failed", "production_duration"],
        "quality_inspections": ["defect_count"],
        "suppliers": ["quantity_ordered", "quantity_received", "quality_rating"],
        "machine_performance": ["operating_hours", "downtime_hours", "temperature", "vibration_level"],
    }
    date_cols_map = {
        "production": ["production_date"],
        "quality_inspections": ["inspection_date"],
        "suppliers": ["delivery_date", "expected_delivery_date"],
        "machine_performance": ["maintenance_date"],
    }

    profiles = {name: profile_dataframe(df, name) for name, df in datasets.items()}
    numeric_stats = {
        name: summarize_numeric_stats(datasets[name], cols)
        for name, cols in numeric_cols_map.items()
    }
    non_numeric_issues = {
        name: detect_non_numeric_values(datasets[name], cols)
        for name, cols in numeric_cols_map.items()
    }
    date_issues = {
        name: inspect_date_formats(datasets[name], cols)
        for name, cols in date_cols_map.items()
    }
    categorical_checks = {
        "production": inspect_categorical_distributions(
            datasets["production"], ["factory_id", "production_line", "shift", "product_id"]
        ),
        "quality_inspections": inspect_categorical_distributions(
            datasets["quality_inspections"], ["defect_type", "defect_severity", "inspection_status"]
        ),
        "machine_performance": inspect_categorical_distributions(
            datasets["machine_performance"], ["factory_id", "machine_status"]
        ),
    }
    production_overview = explore_production_overview(datasets["production"])

    return {
        "profiles": profiles,
        "numeric_stats": numeric_stats,
        "non_numeric_issues": non_numeric_issues,
        "date_issues": date_issues,
        "categorical_checks": categorical_checks,
        "production_overview": production_overview,
    }


if __name__ == "__main__":
    summary = run_eda_summary(source="raw")
    print("=== DATASET PROFILES (RAW) ===")
    for name, prof in summary["profiles"].items():
        print(
            f"{name:22s} | rows={prof['rows']:6d} | cols={prof['columns']:2d} | "
            f"dups={prof['duplicate_rows']:4d} | missing_cells={prof['total_missing_cells']:4d}"
        )

    print("\n=== PRODUCTION NUMERIC STATS ===")
    print(summary["numeric_stats"]["production"].to_string(index=False))

    print("\n=== MACHINE NUMERIC STATS ===")
    print(summary["numeric_stats"]["machine_performance"].to_string(index=False))

    print("\n=== NON-NUMERIC CORRUPTION ===")
    for ds_name, cols in summary["non_numeric_issues"].items():
        if cols:
            print(ds_name, "->", cols)

    print("\n=== DATE FORMAT ISSUES ===")
    for ds_name, cols in summary["date_issues"].items():
        for col, info in cols.items():
            if info["non_iso_parseable"] or info["unparseable_invalid"]:
                print(f"{ds_name}.{col} -> {info}")

    print("\n=== INITIAL PRODUCTION BY FACTORY ===")
    print(summary["production_overview"]["by_factory"].to_string(index=False))

    print("\n=== INITIAL PRODUCTION BY SHIFT ===")
    print(summary["production_overview"]["by_shift"].to_string(index=False))
