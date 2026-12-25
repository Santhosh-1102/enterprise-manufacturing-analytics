"""Reusable Pandas data cleaning and standardization functions."""

from __future__ import annotations

from typing import Any, Dict, List, Set, Tuple

import numpy as np
import pandas as pd

from config.settings import DATASET_FILENAMES, PROCESSED_DATA_DIR
from src.data_ingestion.loader import load_all_datasets
from src.data_validation.quality_monitor import CANONICAL_SUPPLIER_NAMES, run_quality_audit
from src.utils.logger import get_logger

logger = get_logger(__name__)


def remove_duplicate_records(df: pd.DataFrame, subset: List[str] | None = None) -> Tuple[pd.DataFrame, int]:
    """Drop duplicate rows (optionally keyed on primary columns) and return removed count."""
    before = len(df)
    cleaned = df.drop_duplicates(subset=subset, keep="first").reset_index(drop=True)
    removed = before - len(cleaned)
    if removed:
        logger.info("Removed %d duplicate records (subset=%s)", removed, subset)
    return cleaned, removed


def standardize_factory_id(series: pd.Series) -> pd.Series:
    """Normalize factory identifiers like 'fac-01' or 'FAC_02' into 'FAC-01'."""
    return (
        series.astype(str)
        .str.strip()
        .str.upper()
        .str.replace("_", "-", regex=False)
    )


def _parse_mixed_dates(series: pd.Series) -> pd.Series:
    """Parse ISO dates first, falling back to day-first mixed strings."""
    text = series.astype(str).str.strip()
    iso = pd.to_datetime(text, format="%Y-%m-%d", errors="coerce")
    needs_fallback = iso.isna() & series.notna()
    if needs_fallback.any():
        fallback = pd.to_datetime(text[needs_fallback], format="mixed", dayfirst=True, errors="coerce")
        iso.loc[needs_fallback] = fallback
    return iso


def clean_production_data(
    df: pd.DataFrame,
    valid_factory_ids: Set[str],
    valid_machine_ids: Set[str] | None = None,
) -> pd.DataFrame:
    """Clean raw production records and enforce domain invariants."""
    cleaned = df.copy()
    cleaned, _ = remove_duplicate_records(cleaned)
    cleaned, _ = remove_duplicate_records(cleaned, subset=["production_id"])

    cleaned["factory_id"] = standardize_factory_id(cleaned["factory_id"])
    cleaned = cleaned[cleaned["factory_id"].isin(valid_factory_ids)].copy()

    if valid_machine_ids is not None:
        cleaned["machine_id"] = cleaned["machine_id"].astype(str).str.strip().str.upper()
        cleaned = cleaned[cleaned["machine_id"].isin(valid_machine_ids)].copy()

    # Standardize and filter dates
    parsed_dates = _parse_mixed_dates(cleaned["production_date"])
    cleaned = cleaned[parsed_dates.notna()].copy()
    cleaned["production_date"] = parsed_dates.loc[cleaned.index].dt.strftime("%Y-%m-%d")

    # Fill missing shift with factory-level mode rather than discarding valid output
    if cleaned["shift"].isna().any():
        mode_shift = cleaned["shift"].mode(dropna=True)
        fill_val = mode_shift.iloc[0] if not mode_shift.empty else "Morning"
        cleaned["shift"] = cleaned["shift"].fillna(fill_val)

    for col in ("units_produced", "units_passed", "units_failed", "production_duration"):
        cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")

    cleaned = cleaned.dropna(subset=["units_produced", "units_passed", "units_failed", "production_duration"])
    cleaned = cleaned[
        (cleaned["units_produced"] > 0)
        & (cleaned["units_passed"] >= 0)
        & (cleaned["units_failed"] >= 0)
        & (cleaned["units_passed"] <= cleaned["units_produced"])
        & (cleaned["production_duration"] > 0)
        & (cleaned["production_duration"] <= 24.0)
    ].copy()

    # Reconcile minor passed+failed mismatch where passed <= produced
    cleaned["units_failed"] = cleaned["units_produced"] - cleaned["units_passed"]

    for int_col in ("units_produced", "units_passed", "units_failed"):
        cleaned[int_col] = cleaned[int_col].astype(int)
    cleaned["production_duration"] = cleaned["production_duration"].round(2)

    cleaned = cleaned.reset_index(drop=True)
    logger.info("Cleaned production dataset: %d -> %d valid rows", len(df), len(cleaned))
    return cleaned


def clean_quality_inspections_data(
    df: pd.DataFrame,
    valid_production_ids: Set[str],
) -> pd.DataFrame:
    """Clean quality inspection rows and enforce production foreign-key integrity."""
    cleaned = df.copy()
    cleaned, _ = remove_duplicate_records(cleaned)
    cleaned, _ = remove_duplicate_records(cleaned, subset=["inspection_id"])

    cleaned["production_id"] = cleaned["production_id"].astype(str).str.strip()
    cleaned = cleaned[cleaned["production_id"].isin(valid_production_ids)].copy()

    parsed_dates = _parse_mixed_dates(cleaned["inspection_date"])
    cleaned = cleaned[parsed_dates.notna()].copy()
    cleaned["inspection_date"] = parsed_dates.loc[cleaned.index].dt.strftime("%Y-%m-%d")

    cleaned["defect_count"] = pd.to_numeric(cleaned["defect_count"], errors="coerce")
    cleaned = cleaned[cleaned["defect_count"].notna() & (cleaned["defect_count"] >= 0)].copy()
    cleaned["defect_count"] = cleaned["defect_count"].astype(int)

    # Restore missing defect_type: 'None' when defect_count == 0, else 'Unknown'
    missing_type = cleaned["defect_type"].isna()
    if missing_type.any():
        cleaned.loc[missing_type & (cleaned["defect_count"] == 0), "defect_type"] = "None"
        cleaned.loc[missing_type & (cleaned["defect_count"] > 0), "defect_type"] = "Unspecified"

    cleaned = cleaned.reset_index(drop=True)
    logger.info("Cleaned quality_inspections dataset: %d -> %d valid rows", len(df), len(cleaned))
    return cleaned


def clean_suppliers_data(df: pd.DataFrame) -> pd.DataFrame:
    """Clean supplier delivery records and normalize supplier names by supplier_id."""
    cleaned = df.copy()
    cleaned, _ = remove_duplicate_records(cleaned)

    # Restore missing/aliased supplier names from master lookup
    cleaned["supplier_id"] = cleaned["supplier_id"].astype(str).str.strip()
    mapped_names = cleaned["supplier_id"].map(CANONICAL_SUPPLIER_NAMES)
    cleaned["supplier_name"] = mapped_names.fillna(cleaned["supplier_name"])
    cleaned = cleaned.dropna(subset=["supplier_name"]).copy()

    for col in ("delivery_date", "expected_delivery_date"):
        parsed = _parse_mixed_dates(cleaned[col])
        cleaned = cleaned[parsed.notna()].copy()
        cleaned[col] = parsed.loc[cleaned.index].dt.strftime("%Y-%m-%d")

    for col in ("quantity_ordered", "quantity_received", "quality_rating"):
        cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")

    cleaned = cleaned[
        (cleaned["quantity_ordered"] > 0)
        & (cleaned["quantity_received"] >= 0)
        & (cleaned["quality_rating"].between(0, 100, inclusive="both"))
    ].copy()

    cleaned["quantity_ordered"] = cleaned["quantity_ordered"].astype(int)
    cleaned["quantity_received"] = cleaned["quantity_received"].astype(int)
    cleaned["quality_rating"] = cleaned["quality_rating"].round(2)

    cleaned = cleaned.reset_index(drop=True)
    logger.info("Cleaned suppliers dataset: %d -> %d valid rows", len(df), len(cleaned))
    return cleaned


def clean_machine_performance_data(
    df: pd.DataFrame,
    valid_factory_ids: Set[str],
) -> pd.DataFrame:
    """Clean machine sensor logs, removing impossible hours and sensor glitches."""
    cleaned = df.copy()
    cleaned, _ = remove_duplicate_records(cleaned)

    cleaned["factory_id"] = standardize_factory_id(cleaned["factory_id"])
    cleaned = cleaned[cleaned["factory_id"].isin(valid_factory_ids)].copy()

    parsed = _parse_mixed_dates(cleaned["maintenance_date"])
    cleaned = cleaned[parsed.notna()].copy()
    cleaned["maintenance_date"] = parsed.loc[cleaned.index].dt.strftime("%Y-%m-%d")

    for col in ("operating_hours", "downtime_hours", "temperature", "vibration_level"):
        cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")

    # Impute missing temperature from valid-range machine readings so sensor spikes don't skew the median
    if cleaned["temperature"].isna().any():
        valid_temps = cleaned["temperature"].where(cleaned["temperature"].between(0.0, 130.0))
        machine_medians = valid_temps.groupby(cleaned["machine_id"]).transform("median")
        cleaned["temperature"] = cleaned["temperature"].fillna(machine_medians)

    cleaned = cleaned.dropna(subset=["operating_hours", "downtime_hours", "temperature", "vibration_level"])
    cleaned = cleaned[
        (cleaned["operating_hours"] >= 0)
        & (cleaned["operating_hours"] <= 24.0)
        & (cleaned["downtime_hours"] >= 0)
        & (cleaned["downtime_hours"] <= 24.0)
        & (cleaned["temperature"].between(0.0, 130.0))
        & (cleaned["vibration_level"].between(0.0, 15.0))
    ].copy()

    cleaned = cleaned.reset_index(drop=True)
    logger.info("Cleaned machine_performance dataset: %d -> %d valid rows", len(df), len(cleaned))
    return cleaned


def run_cleaning_pipeline(save_outputs: bool = True) -> Dict[str, Any]:
    """Audit raw data, clean all five datasets, re-audit, and persist processed CSVs."""
    raw = load_all_datasets(source="raw")
    raw_audit = run_quality_audit(raw, stage="raw", save_report=save_outputs)

    factories = raw["factories"].copy()
    valid_factory_ids = set(factories["factory_id"].astype(str).str.strip())

    cleaned_machines = clean_machine_performance_data(raw["machine_performance"], valid_factory_ids)
    valid_machine_ids = set(cleaned_machines["machine_id"].astype(str).str.strip())

    cleaned_production = clean_production_data(raw["production"], valid_factory_ids, valid_machine_ids)
    valid_prod_ids = set(cleaned_production["production_id"].astype(str).str.strip())

    cleaned_inspections = clean_quality_inspections_data(raw["quality_inspections"], valid_prod_ids)
    cleaned_suppliers = clean_suppliers_data(raw["suppliers"])

    cleaned_datasets = {
        "factories": factories,
        "production": cleaned_production,
        "quality_inspections": cleaned_inspections,
        "suppliers": cleaned_suppliers,
        "machine_performance": cleaned_machines,
    }

    if save_outputs:
        PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
        for name, df in cleaned_datasets.items():
            out_path = PROCESSED_DATA_DIR / DATASET_FILENAMES[name]
            df.to_csv(out_path, index=False)
            logger.info("Saved processed %s (%d rows) -> %s", name, len(df), out_path)

    clean_audit = run_quality_audit(cleaned_datasets, stage="processed", save_report=save_outputs)

    return {
        "raw_audit": raw_audit,
        "clean_audit": clean_audit,
        "cleaned_datasets": cleaned_datasets,
    }


if __name__ == "__main__":
    result = run_cleaning_pipeline(save_outputs=True)
    print("=== RAW DATA QUALITY SUMMARY ===")
    print(result["raw_audit"]["summary"])
    for ds_name, info in result["raw_audit"]["datasets"].items():
        print(f"  {ds_name:22s}: score={info['data_quality_score']}% | invalid={info['invalid_records']}")

    print("\n=== PROCESSED DATA QUALITY SUMMARY ===")
    print(result["clean_audit"]["summary"])
    for ds_name, info in result["clean_audit"]["datasets"].items():
        print(f"  {ds_name:22s}: score={info['data_quality_score']}% | valid={info['valid_records']}")
