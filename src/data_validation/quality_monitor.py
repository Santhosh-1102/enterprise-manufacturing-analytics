"""Data quality monitoring and validation rule engine."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, Iterable, Set

import pandas as pd

from config.settings import PROCESSED_DATA_DIR, REPORTS_DIR
from src.utils.logger import get_logger

logger = get_logger(__name__)

CANONICAL_SUPPLIER_NAMES: Dict[str, str] = {
    "SUP-001": "Pacific Wafer Technologies",
    "SUP-002": "Nordic Semiconductor Supply",
    "SUP-003": "Keystone Analog Systems",
    "SUP-004": "Apex Silicon Corp",
    "SUP-005": "Meridian RF Components",
    "SUP-006": "Helios Photonics & MEMS",
    "SUP-007": "Summit Precision Packaging",
    "SUP-008": "Boreal Display Substrates",
    "SUP-009": "Vanguard Microdevices",
    "SUP-010": "Atlas Sensor Foundry",
    "SUP-011": "Trident Power Modules",
    "SUP-012": "Optima Display Circuits",
}


def _count_invalid_dates(series: pd.Series) -> pd.Series:
    """Return boolean mask of values that are missing or fail strict YYYY-MM-DD parsing."""
    text = series.astype(str).str.strip()
    parsed = pd.to_datetime(text, format="%Y-%m-%d", errors="coerce")
    return series.isna() | parsed.isna()


def validate_production_records(
    df: pd.DataFrame,
    valid_factory_ids: Set[str],
    valid_machine_ids: Set[str] | None = None,
) -> Dict[str, Any]:
    """Validate production rows across completeness, types, dates, logic, and integrity."""
    if df.empty:
        raise ValueError("Cannot validate an empty production DataFrame.")

    n = len(df)
    dup_mask = df.duplicated(keep="first") | df["production_id"].duplicated(keep="first")
    missing_mask = df[["production_id", "factory_id", "production_date", "shift", "units_produced"]].isna().any(axis=1)

    units_prod = pd.to_numeric(df["units_produced"], errors="coerce")
    units_pass = pd.to_numeric(df["units_passed"], errors="coerce")
    units_fail = pd.to_numeric(df["units_failed"], errors="coerce")
    duration = pd.to_numeric(df["production_duration"], errors="coerce")

    bad_dtype_mask = (
        (df["units_produced"].notna() & units_prod.isna())
        | (df["units_passed"].notna() & units_pass.isna())
        | (df["units_failed"].notna() & units_fail.isna())
        | (df["production_duration"].notna() & duration.isna())
    )
    bad_date_mask = _count_invalid_dates(df["production_date"])
    negative_qty_mask = (units_prod < 0) | (units_pass < 0) | (units_fail < 0) | (duration <= 0)
    passed_gt_prod_mask = (units_pass > units_prod) | ((units_pass + units_fail) != units_prod)
    impossible_dur_mask = duration > 24.0

    fac_raw = df["factory_id"].fillna("").astype(str).str.strip()
    invalid_factory_mask = ~fac_raw.isin(valid_factory_ids)

    invalid_machine_mask = pd.Series(False, index=df.index)
    if valid_machine_ids is not None and "machine_id" in df.columns:
        invalid_machine_mask = ~df["machine_id"].fillna("").astype(str).str.strip().isin(valid_machine_ids)

    any_invalid = (
        dup_mask
        | missing_mask
        | bad_dtype_mask
        | bad_date_mask
        | negative_qty_mask.fillna(False)
        | passed_gt_prod_mask.fillna(False)
        | impossible_dur_mask.fillna(False)
        | invalid_factory_mask
        | invalid_machine_mask
    )

    invalid_count = int(any_invalid.sum())
    valid_count = int(n - invalid_count)
    score = round((valid_count / n) * 100.0, 2)

    return {
        "dataset": "production",
        "total_records": n,
        "valid_records": valid_count,
        "invalid_records": invalid_count,
        "data_quality_score": score,
        "checks": {
            "missing_values": int(missing_mask.sum()),
            "duplicate_records": int(dup_mask.sum()),
            "invalid_data_types": int(bad_dtype_mask.sum()),
            "incorrect_date_formats": int(bad_date_mask.sum()),
            "negative_quantities": int(negative_qty_mask.fillna(False).sum()),
            "units_passed_exceeds_produced": int(passed_gt_prod_mask.fillna(False).sum()),
            "impossible_duration_gt_24h": int(impossible_dur_mask.fillna(False).sum()),
            "invalid_factory_ids": int(invalid_factory_mask.sum()),
            "referential_integrity_machine": int(invalid_machine_mask.sum()),
        },
        "invalid_row_mask": any_invalid,
    }


def validate_quality_inspections(
    df: pd.DataFrame,
    valid_production_ids: Set[str],
) -> Dict[str, Any]:
    """Validate inspection rows for nulls, duplicates, dates, negatives, and orphan FKs."""
    n = len(df)
    dup_mask = df.duplicated(keep="first") | df["inspection_id"].duplicated(keep="first")
    missing_mask = df[["inspection_id", "production_id", "defect_type", "inspection_date"]].isna().any(axis=1)
    defect_cnt = pd.to_numeric(df["defect_count"], errors="coerce")
    bad_dtype_mask = df["defect_count"].notna() & defect_cnt.isna()
    negative_mask = defect_cnt < 0
    bad_date_mask = _count_invalid_dates(df["inspection_date"])
    orphan_fk_mask = ~df["production_id"].fillna("").astype(str).str.strip().isin(valid_production_ids)

    any_invalid = (
        dup_mask
        | missing_mask
        | bad_dtype_mask
        | negative_mask.fillna(False)
        | bad_date_mask
        | orphan_fk_mask
    )
    invalid_count = int(any_invalid.sum())
    valid_count = int(n - invalid_count)

    return {
        "dataset": "quality_inspections",
        "total_records": n,
        "valid_records": valid_count,
        "invalid_records": invalid_count,
        "data_quality_score": round((valid_count / max(n, 1)) * 100.0, 2),
        "checks": {
            "missing_values": int(missing_mask.sum()),
            "duplicate_records": int(dup_mask.sum()),
            "invalid_data_types": int(bad_dtype_mask.sum()),
            "negative_defect_counts": int(negative_mask.fillna(False).sum()),
            "incorrect_date_formats": int(bad_date_mask.sum()),
            "referential_integrity_production": int(orphan_fk_mask.sum()),
        },
        "invalid_row_mask": any_invalid,
    }


def validate_suppliers(df: pd.DataFrame) -> Dict[str, Any]:
    """Validate supplier deliveries for missing names, negatives, dates, types, and aliases."""
    n = len(df)
    dup_mask = df.duplicated(keep="first")
    missing_mask = df[["supplier_id", "supplier_name", "delivery_date"]].isna().any(axis=1)

    qty_ord = pd.to_numeric(df["quantity_ordered"], errors="coerce")
    qty_rec = pd.to_numeric(df["quantity_received"], errors="coerce")
    rating = pd.to_numeric(df["quality_rating"], errors="coerce")

    # Note: pandas read_csv maps 'N/A' to NaN by default, so missing rating also flags type corruption
    bad_dtype_mask = (
        (df["quantity_ordered"].notna() & qty_ord.isna())
        | (df["quantity_received"].notna() & qty_rec.isna())
        | df["quality_rating"].isna()
        | (df["quality_rating"].notna() & rating.isna())
    )
    negative_mask = (qty_ord <= 0) | (qty_rec < 0) | (rating < 0) | (rating > 100)
    bad_date_mask = _count_invalid_dates(df["delivery_date"]) | _count_invalid_dates(df["expected_delivery_date"])

    expected_name = df["supplier_id"].map(CANONICAL_SUPPLIER_NAMES)
    inconsistent_name_mask = (
        df["supplier_name"].notna()
        & expected_name.notna()
        & (df["supplier_name"].astype(str).str.strip() != expected_name)
    )

    any_invalid = (
        dup_mask
        | missing_mask
        | bad_dtype_mask
        | negative_mask.fillna(False)
        | bad_date_mask
        | inconsistent_name_mask
    )
    invalid_count = int(any_invalid.sum())
    valid_count = int(n - invalid_count)

    return {
        "dataset": "suppliers",
        "total_records": n,
        "valid_records": valid_count,
        "invalid_records": invalid_count,
        "data_quality_score": round((valid_count / max(n, 1)) * 100.0, 2),
        "checks": {
            "missing_values": int(missing_mask.sum()),
            "duplicate_records": int(dup_mask.sum()),
            "invalid_data_types_or_rating": int(bad_dtype_mask.sum()),
            "negative_or_out_of_range_values": int(negative_mask.fillna(False).sum()),
            "incorrect_date_formats": int(bad_date_mask.sum()),
            "inconsistent_supplier_info": int(inconsistent_name_mask.sum()),
        },
        "invalid_row_mask": any_invalid,
    }


def validate_machine_performance(
    df: pd.DataFrame,
    valid_factory_ids: Set[str],
) -> Dict[str, Any]:
    """Validate machine telemetry for nulls, negatives, impossible downtime, FKs, and spikes."""
    n = len(df)
    dup_mask = df.duplicated(keep="first")
    missing_mask = df[["machine_id", "factory_id", "temperature", "operating_hours"]].isna().any(axis=1)

    op_hrs = pd.to_numeric(df["operating_hours"], errors="coerce")
    down_hrs = pd.to_numeric(df["downtime_hours"], errors="coerce")
    temp = pd.to_numeric(df["temperature"], errors="coerce")
    vib = pd.to_numeric(df["vibration_level"], errors="coerce")

    bad_dtype_mask = (
        (df["operating_hours"].notna() & op_hrs.isna())
        | (df["downtime_hours"].notna() & down_hrs.isna())
        | (df["temperature"].notna() & temp.isna())
        | (df["vibration_level"].notna() & vib.isna())
    )
    negative_mask = (op_hrs < 0) | (down_hrs < 0) | (temp < 0) | (vib < 0)
    impossible_hours_mask = (op_hrs > 24.0) | (down_hrs > 24.0)
    abnormal_reading_mask = (temp > 130.0) | (vib > 15.0)
    invalid_factory_mask = ~df["factory_id"].fillna("").astype(str).str.strip().isin(valid_factory_ids)
    bad_date_mask = _count_invalid_dates(df["maintenance_date"])

    any_invalid = (
        dup_mask
        | missing_mask
        | bad_dtype_mask
        | negative_mask.fillna(False)
        | impossible_hours_mask.fillna(False)
        | abnormal_reading_mask.fillna(False)
        | invalid_factory_mask
        | bad_date_mask
    )
    invalid_count = int(any_invalid.sum())
    valid_count = int(n - invalid_count)

    return {
        "dataset": "machine_performance",
        "total_records": n,
        "valid_records": valid_count,
        "invalid_records": invalid_count,
        "data_quality_score": round((valid_count / max(n, 1)) * 100.0, 2),
        "checks": {
            "missing_values": int(missing_mask.sum()),
            "duplicate_records": int(dup_mask.sum()),
            "invalid_data_types": int(bad_dtype_mask.sum()),
            "negative_readings": int(negative_mask.fillna(False).sum()),
            "impossible_hours_gt_24": int(impossible_hours_mask.fillna(False).sum()),
            "abnormal_machine_readings": int(abnormal_reading_mask.fillna(False).sum()),
            "invalid_factory_ids": int(invalid_factory_mask.sum()),
            "incorrect_date_formats": int(bad_date_mask.sum()),
        },
        "invalid_row_mask": any_invalid,
    }


def run_quality_audit(
    datasets: Dict[str, pd.DataFrame],
    stage: str = "raw",
    save_report: bool = True,
) -> Dict[str, Any]:
    """Run all validation suites and compute overall platform Data Quality Score."""
    factories = datasets["factories"]
    valid_factory_ids = set(factories["factory_id"].dropna().astype(str).str.strip())
    valid_machine_ids = set(
        datasets["machine_performance"]["machine_id"].dropna().astype(str).str.strip()
    )
    valid_prod_ids = set(datasets["production"]["production_id"].dropna().astype(str).str.strip())

    results = [
        validate_production_records(datasets["production"], valid_factory_ids, valid_machine_ids),
        validate_quality_inspections(datasets["quality_inspections"], valid_prod_ids),
        validate_suppliers(datasets["suppliers"]),
        validate_machine_performance(datasets["machine_performance"], valid_factory_ids),
    ]

    total_records = sum(r["total_records"] for r in results)
    valid_records = sum(r["valid_records"] for r in results)
    invalid_records = sum(r["invalid_records"] for r in results)
    overall_score = round((valid_records / max(total_records, 1)) * 100.0, 2)

    # Strip pandas masks before JSON serialization
    serializable_datasets = {
        r["dataset"]: {k: v for k, v in r.items() if k != "invalid_row_mask"}
        for r in results
    }

    report: Dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "stage": stage,
        "summary": {
            "total_records": total_records,
            "valid_records": valid_records,
            "invalid_records": invalid_records,
            "data_quality_score": overall_score,
        },
        "datasets": serializable_datasets,
    }

    if save_report:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        report_path = REPORTS_DIR / f"data_quality_{stage}_report.json"
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        _append_validation_history(report)
        logger.info(
            "Data quality audit (%s): %d/%d valid (score=%.2f%%) -> %s",
            stage,
            valid_records,
            total_records,
            overall_score,
            report_path,
        )

    return report


def _append_validation_history(report: Dict[str, Any]) -> Path:
    """Append a run summary row to validation_history.csv for trend tracking."""
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    history_path = PROCESSED_DATA_DIR / "validation_history.csv"
    row = {
        "timestamp_utc": report["timestamp_utc"],
        "stage": report["stage"],
        **report["summary"],
    }
    row_df = pd.DataFrame([row])
    if history_path.exists():
        existing = pd.read_csv(history_path)
        combined = pd.concat([existing, row_df], ignore_index=True)
    else:
        combined = row_df
    combined.to_csv(history_path, index=False)
    return history_path
