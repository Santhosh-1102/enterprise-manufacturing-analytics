"""Synthetic enterprise manufacturing dataset generator.

Generates five interrelated manufacturing datasets (factories, suppliers,
machine performance, production, and quality inspections) with >= 50,000
production records, saves clean ground-truth reference CSVs, and produces
raw CSVs containing controlled, documented data quality issues.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np
import pandas as pd

from config.settings import (
    DATASET_FILENAMES,
    END_DATE,
    NUM_MACHINE_TELEMETRY_RECORDS,
    NUM_PRODUCTION_RECORDS,
    NUM_SUPPLIER_RECORDS,
    RANDOM_SEED,
    RAW_DATA_DIR,
    REFERENCE_DATA_DIR,
    START_DATE,
)
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Domain constants for multinational electronics manufacturing
PRODUCT_CATALOG: Dict[str, Dict[str, Any]] = {
    "PRD-MCU-100": {"component": "Microcontroller Unit", "base_yield": 0.975, "avg_batch": 520},
    "PRD-PMIC-200": {"component": "Power Management IC", "base_yield": 0.968, "avg_batch": 600},
    "PRD-RFM-300": {"component": "RF Transceiver Module", "base_yield": 0.962, "avg_batch": 450},
    "PRD-SEN-400": {"component": "MEMS Sensor Array", "base_yield": 0.980, "avg_batch": 700},
    "PRD-BMS-500": {"component": "Battery Management Module", "base_yield": 0.970, "avg_batch": 480},
    "PRD-DSP-600": {"component": "Display Driver IC", "base_yield": 0.973, "avg_batch": 550},
}

PRODUCTION_LINES = ("LINE-A", "LINE-B", "LINE-C", "LINE-D")
SHIFTS = ("Morning", "Afternoon", "Night")
DEFECT_TYPES = (
    "Solder Bridge",
    "Voltage Drift",
    "Thermal Failure",
    "Micro-Crack",
    "Pin Misalignment",
    "Firmware Fault",
)


def generate_factories() -> pd.DataFrame:
    """Create the clean reference Factory dataset."""
    records = [
        {
            "factory_id": "FAC-01",
            "factory_name": "Austin Precision Electronics",
            "country": "United States",
            "region": "North America",
            "production_capacity": 45000,
        },
        {
            "factory_id": "FAC-02",
            "factory_name": "Guadalajara Assembly Hub",
            "country": "Mexico",
            "region": "North America",
            "production_capacity": 38000,
        },
        {
            "factory_id": "FAC-03",
            "factory_name": "Dresden Semiconductor Systems",
            "country": "Germany",
            "region": "Europe",
            "production_capacity": 42000,
        },
        {
            "factory_id": "FAC-04",
            "factory_name": "Eindhoven Microelectronics",
            "country": "Netherlands",
            "region": "Europe",
            "production_capacity": 35000,
        },
        {
            "factory_id": "FAC-05",
            "factory_name": "Penang Advanced Manufacturing",
            "country": "Malaysia",
            "region": "Asia-Pacific",
            "production_capacity": 52000,
        },
        {
            "factory_id": "FAC-06",
            "factory_name": "Suwon Component Works",
            "country": "South Korea",
            "region": "Asia-Pacific",
            "production_capacity": 48000,
        },
    ]
    return pd.DataFrame(records)


def generate_suppliers(
    rng: np.random.Generator,
    num_records: int = NUM_SUPPLIER_RECORDS,
) -> pd.DataFrame:
    """Create the clean reference Supplier delivery dataset."""
    supplier_master = [
        ("SUP-001", "Pacific Wafer Technologies", "Microcontroller Unit", 94.5),
        ("SUP-002", "Nordic Semiconductor Supply", "Microcontroller Unit", 95.8),
        ("SUP-003", "Keystone Analog Systems", "Power Management IC", 93.2),
        ("SUP-004", "Apex Silicon Corp", "Power Management IC", 88.5),  # Degrades in H2
        ("SUP-005", "Meridian RF Components", "RF Transceiver Module", 92.4),
        ("SUP-006", "Helios Photonics & MEMS", "MEMS Sensor Array", 96.1),
        ("SUP-007", "Summit Precision Packaging", "Battery Management Module", 93.7),
        ("SUP-008", "Boreal Display Substrates", "Display Driver IC", 94.9),
        ("SUP-009", "Vanguard Microdevices", "RF Transceiver Module", 87.8),  # Degrades in H2
        ("SUP-010", "Atlas Sensor Foundry", "MEMS Sensor Array", 95.2),
        ("SUP-011", "Trident Power Modules", "Battery Management Module", 91.8),
        ("SUP-012", "Optima Display Circuits", "Display Driver IC", 93.5),
    ]

    date_range = pd.date_range(START_DATE, END_DATE, freq="D")
    sup_indices = rng.integers(0, len(supplier_master), size=num_records)
    exp_dates = pd.to_datetime(rng.choice(date_range, size=num_records))

    supplier_ids = []
    supplier_names = []
    component_names = []
    delivery_dates = []
    expected_dates = []
    qty_ordered = rng.integers(1000, 15000, size=num_records)
    qty_received = np.empty(num_records, dtype=int)
    quality_ratings = np.empty(num_records, dtype=float)

    for idx in range(num_records):
        sup_id, sup_name, comp_name, base_rating = supplier_master[sup_indices[idx]]
        exp_dt = exp_dates[idx]
        is_h2 = exp_dt.month >= 7

        # Default delivery offset (days early/late)
        delay_days = int(rng.choice([-1, 0, 0, 0, 1, 2], p=[0.1, 0.45, 0.15, 0.1, 0.12, 0.08]))
        shortage_ratio = float(rng.uniform(0.98, 1.0)) if rng.random() > 0.15 else float(rng.uniform(0.88, 0.97))
        rating = base_rating + float(rng.normal(0.0, 2.0))

        # Embedded H2 supplier degradation pattern for Root Cause Analysis
        if is_h2 and sup_id in ("SUP-004", "SUP-009"):
            delay_days = int(rng.integers(2, 9))
            shortage_ratio = float(rng.uniform(0.78, 0.94))
            rating = base_rating - float(rng.uniform(8.0, 16.0))

        del_dt = exp_dt + pd.Timedelta(days=delay_days)
        received = int(round(qty_ordered[idx] * shortage_ratio))
        rating = float(np.clip(round(rating, 2), 50.0, 100.0))

        supplier_ids.append(sup_id)
        supplier_names.append(sup_name)
        component_names.append(comp_name)
        delivery_dates.append(del_dt.strftime("%Y-%m-%d"))
        expected_dates.append(exp_dt.strftime("%Y-%m-%d"))
        qty_received[idx] = received
        quality_ratings[idx] = rating

    return pd.DataFrame(
        {
            "supplier_id": supplier_ids,
            "supplier_name": supplier_names,
            "component_name": component_names,
            "delivery_date": delivery_dates,
            "expected_delivery_date": expected_dates,
            "quantity_ordered": qty_ordered,
            "quantity_received": qty_received,
            "quality_rating": quality_ratings,
        }
    )


def _build_machine_registry(factories_df: pd.DataFrame) -> pd.DataFrame:
    """Create a deterministic mapping of 72 machines to factories and lines."""
    rows = []
    machine_num = 1
    for fac_id in factories_df["factory_id"]:
        for line in PRODUCTION_LINES:
            for _ in range(3):  # 3 machines per line -> 12 per factory -> 72 total
                rows.append(
                    {
                        "machine_id": f"MCH-{machine_num:03d}",
                        "factory_id": fac_id,
                        "production_line": line,
                    }
                )
                machine_num += 1
    return pd.DataFrame(rows)


def generate_machine_performance(
    rng: np.random.Generator,
    machine_registry: pd.DataFrame,
    num_records: int = NUM_MACHINE_TELEMETRY_RECORDS,
) -> pd.DataFrame:
    """Create the clean reference Machine Performance telemetry dataset."""
    date_range = pd.date_range(START_DATE, END_DATE, freq="D")
    mch_indices = rng.integers(0, len(machine_registry), size=num_records)
    dates = pd.to_datetime(rng.choice(date_range, size=num_records))

    machine_ids = []
    factory_ids = []
    operating_hours = np.empty(num_records, dtype=float)
    downtime_hours = np.empty(num_records, dtype=float)
    maintenance_dates = []
    temperatures = np.empty(num_records, dtype=float)
    vibrations = np.empty(num_records, dtype=float)
    statuses = []

    for idx in range(num_records):
        row = machine_registry.iloc[mch_indices[idx]]
        mch_id = row["machine_id"]
        fac_id = row["factory_id"]
        line = row["production_line"]
        dt = dates[idx]

        # Normal telemetry distribution
        op_hrs = float(np.clip(rng.normal(20.5, 2.2), 8.0, 23.8))
        down_hrs = float(np.clip(rng.exponential(0.9), 0.0, 24.0 - op_hrs))
        temp = float(rng.normal(66.0, 4.2))
        vib = float(np.clip(rng.normal(2.3, 0.55), 0.5, 8.0))
        status = "Operational"

        # Embedded signal 1: FAC-03 LINE-A thermal & vibration degradation in H2
        if fac_id == "FAC-03" and line == "LINE-A" and dt.month >= 7:
            temp = float(rng.normal(86.5, 5.5))
            vib = float(np.clip(rng.normal(5.6, 0.9), 2.5, 10.5))
            if temp > 90.0 or vib > 6.2:
                status = "Degraded"

        # Embedded signal 2: FAC-05 elevated downtime
        if fac_id == "FAC-05":
            down_hrs = float(np.clip(rng.normal(3.6, 1.4), 0.5, 10.0))
            op_hrs = float(np.clip(24.0 - down_hrs - rng.uniform(0.2, 1.5), 6.0, 22.0))
            if down_hrs > 5.0:
                status = "Maintenance"

        # Occasional realistic statistical anomalies (~0.6%)
        if rng.random() < 0.006:
            temp = float(rng.uniform(96.0, 114.0))
            vib = float(rng.uniform(7.2, 11.5))
            status = "Degraded"

        machine_ids.append(mch_id)
        factory_ids.append(fac_id)
        operating_hours[idx] = round(op_hrs, 2)
        downtime_hours[idx] = round(down_hrs, 2)
        maintenance_dates.append(dt.strftime("%Y-%m-%d"))
        temperatures[idx] = round(temp, 2)
        vibrations[idx] = round(vib, 2)
        statuses.append(status)

    return pd.DataFrame(
        {
            "machine_id": machine_ids,
            "factory_id": factory_ids,
            "operating_hours": operating_hours,
            "downtime_hours": downtime_hours,
            "maintenance_date": maintenance_dates,
            "temperature": temperatures,
            "vibration_level": vibrations,
            "machine_status": statuses,
        }
    )


def generate_production(
    rng: np.random.Generator,
    machine_registry: pd.DataFrame,
    num_records: int = NUM_PRODUCTION_RECORDS,
) -> pd.DataFrame:
    """Create the clean reference Production dataset (>= 50,000 records)."""
    date_range = pd.date_range(START_DATE, END_DATE, freq="D")
    products = list(PRODUCT_CATALOG.keys())
    operators = [f"OPR-{i:03d}" for i in range(1, 181)]

    mch_indices = rng.integers(0, len(machine_registry), size=num_records)
    prod_dates = pd.to_datetime(rng.choice(date_range, size=num_records))
    product_choices = rng.choice(products, size=num_records)
    shift_choices = rng.choice(SHIFTS, size=num_records, p=[0.36, 0.34, 0.30])
    operator_choices = rng.choice(operators, size=num_records)

    production_ids = [f"PROD-{i:06d}" for i in range(1, num_records + 1)]
    factory_ids = machine_registry["factory_id"].to_numpy()[mch_indices]
    lines = machine_registry["production_line"].to_numpy()[mch_indices]
    machine_ids = machine_registry["machine_id"].to_numpy()[mch_indices]

    units_produced = np.empty(num_records, dtype=int)
    units_passed = np.empty(num_records, dtype=int)
    units_failed = np.empty(num_records, dtype=int)
    durations = np.empty(num_records, dtype=float)

    for idx in range(num_records):
        prod_id = product_choices[idx]
        fac_id = factory_ids[idx]
        line = lines[idx]
        shift = shift_choices[idx]
        dt = prod_dates[idx]
        meta = PRODUCT_CATALOG[prod_id]

        batch_mean = meta["avg_batch"]
        duration = float(np.clip(rng.normal(7.8, 0.45), 5.5, 9.5))
        yield_rate = meta["base_yield"] + float(rng.normal(0.0, 0.008))

        # Slight shift variation
        if shift == "Night":
            yield_rate -= 0.009
            duration += 0.35

        # Embedded Root Cause signals
        if fac_id == "FAC-03" and line == "LINE-A" and dt.month >= 7:
            yield_rate -= 0.045
            if prod_id == "PRD-PMIC-200":
                yield_rate -= 0.030

        if fac_id == "FAC-05":
            duration += float(rng.uniform(0.6, 1.8))
            batch_mean = int(batch_mean * 0.88)
            if shift == "Night":
                yield_rate -= 0.022

        # Occasional legitimate outlier production spike (~0.4%)
        if rng.random() < 0.004:
            produced = int(rng.integers(1400, 2200))
        else:
            produced = int(np.clip(rng.normal(batch_mean, batch_mean * 0.14), 120, 1200))

        yield_rate = float(np.clip(yield_rate, 0.65, 0.999))
        failed = int(rng.binomial(produced, 1.0 - yield_rate))
        passed = produced - failed

        units_produced[idx] = produced
        units_passed[idx] = passed
        units_failed[idx] = failed
        durations[idx] = round(duration, 2)

    return pd.DataFrame(
        {
            "production_id": production_ids,
            "factory_id": factory_ids,
            "production_line": lines,
            "product_id": product_choices,
            "production_date": prod_dates.strftime("%Y-%m-%d"),
            "shift": shift_choices,
            "units_produced": units_produced,
            "units_passed": units_passed,
            "units_failed": units_failed,
            "production_duration": durations,
            "machine_id": machine_ids,
            "operator_id": operator_choices,
        }
    )


def generate_quality_inspections(
    rng: np.random.Generator,
    production_df: pd.DataFrame,
) -> pd.DataFrame:
    """Create the clean reference Quality Inspection dataset linked to production."""
    has_failures = production_df["units_failed"] > 0
    # Inspect 100% of batches with defects, plus ~12% audit sample of clean batches
    audit_mask = (~has_failures) & (rng.random(len(production_df)) < 0.12)
    inspected = production_df.loc[has_failures | audit_mask].reset_index(drop=True)

    n = len(inspected)
    inspection_ids = [f"INSP-{i:06d}" for i in range(1, n + 1)]
    prod_ids = inspected["production_id"].tolist()
    product_ids = inspected["product_id"].tolist()
    insp_dates = inspected["production_date"].tolist()
    failed_counts = inspected["units_failed"].to_numpy()
    factories = inspected["factory_id"].to_numpy()
    lines = inspected["production_line"].to_numpy()

    defect_types = []
    severities = []
    statuses = []
    defect_counts = np.zeros(n, dtype=int)

    for idx in range(n):
        fails = int(failed_counts[idx])
        if fails == 0:
            defect_types.append("None")
            severities.append("None")
            statuses.append("Pass")
            defect_counts[idx] = 0
            continue

        # Assign defect type with realistic root-cause weighting
        if factories[idx] == "FAC-03" and lines[idx] == "LINE-A":
            dtype = str(
                rng.choice(
                    DEFECT_TYPES,
                    p=[0.35, 0.15, 0.30, 0.08, 0.07, 0.05],
                )
            )
        else:
            dtype = str(rng.choice(DEFECT_TYPES))

        if fails >= 35 or dtype in ("Thermal Failure", "Micro-Crack"):
            sev = str(rng.choice(["Critical", "Major", "Minor"], p=[0.45, 0.40, 0.15]))
        else:
            sev = str(rng.choice(["Critical", "Major", "Minor"], p=[0.12, 0.48, 0.40]))

        status = "Fail" if sev == "Critical" or fails > 20 else str(rng.choice(["Fail", "Rework"], p=[0.55, 0.45]))
        defect_types.append(dtype)
        severities.append(sev)
        statuses.append(status)
        defect_counts[idx] = fails

    return pd.DataFrame(
        {
            "inspection_id": inspection_ids,
            "production_id": prod_ids,
            "product_id": product_ids,
            "inspection_date": insp_dates,
            "defect_type": defect_types,
            "defect_severity": severities,
            "inspection_status": statuses,
            "defect_count": defect_counts,
        }
    )


def inject_data_quality_issues(
    rng: np.random.Generator,
    clean_datasets: Dict[str, pd.DataFrame],
) -> Tuple[Dict[str, pd.DataFrame], Dict[str, Any]]:
    """Inject controlled, measurable data quality anomalies into raw datasets.

    Returns:
        Tuple of (raw_datasets_dict, manifest_dict).
    """
    raw = {name: df.copy() for name, df in clean_datasets.items()}
    manifest: Dict[str, Any] = {"datasets": {}}

    # --- 1. Production raw issues ---
    prod = raw["production"].astype(object)
    n_prod = len(prod)
    all_idx = rng.permutation(n_prod)
    cursor = 0

    def take(count: int) -> np.ndarray:
        nonlocal cursor
        subset = all_idx[cursor : cursor + count]
        cursor += count
        return subset

    idx_missing_units = take(350)
    idx_missing_shift = take(250)
    idx_invalid_date = take(220)
    idx_bad_format_date = take(180)
    idx_negative_units = take(200)
    idx_bad_dtype = take(150)
    idx_inconsistent_fac = take(220)
    idx_invalid_fac = take(120)
    idx_impossible_passed = take(260)
    idx_impossible_duration = take(140)
    idx_invalid_machine_fk = take(110)

    prod.loc[idx_missing_units, "units_produced"] = np.nan
    prod.loc[idx_missing_shift, "shift"] = np.nan
    prod.loc[idx_invalid_date, "production_date"] = "2025/13/45"
    prod.loc[idx_bad_format_date, "production_date"] = "15-05-2025"
    prod.loc[idx_negative_units, "units_produced"] = -rng.integers(10, 400, size=len(idx_negative_units))
    prod.loc[idx_bad_dtype, "units_produced"] = "INVALID_NUM"
    prod.loc[idx_inconsistent_fac[:110], "factory_id"] = "fac-01"
    prod.loc[idx_inconsistent_fac[110:], "factory_id"] = "FAC_02"
    prod.loc[idx_invalid_fac, "factory_id"] = "FAC-99"
    prod.loc[idx_impossible_passed, "units_passed"] = (
        prod.loc[idx_impossible_passed, "units_produced"].astype(int) + 75
    )
    prod.loc[idx_impossible_duration, "production_duration"] = 31.5
    prod.loc[idx_invalid_machine_fk, "machine_id"] = "MCH-999"

    # Inject duplicate rows into production
    dup_prod_rows = prod.sample(n=450, random_state=RANDOM_SEED)
    prod = pd.concat([prod, dup_prod_rows], ignore_index=True)
    raw["production"] = prod

    manifest["datasets"]["production"] = {
        "clean_rows": n_prod,
        "raw_rows": len(prod),
        "injected_issues": {
            "missing_units_produced": len(idx_missing_units),
            "missing_shift": len(idx_missing_shift),
            "invalid_dates": len(idx_invalid_date),
            "non_iso_date_format": len(idx_bad_format_date),
            "negative_units_produced": len(idx_negative_units),
            "invalid_dtype_units_produced": len(idx_bad_dtype),
            "inconsistent_factory_id_format": len(idx_inconsistent_fac),
            "invalid_factory_id_fk": len(idx_invalid_fac),
            "units_passed_exceeds_produced": len(idx_impossible_passed),
            "impossible_duration_gt_24h": len(idx_impossible_duration),
            "invalid_machine_id_fk": len(idx_invalid_machine_fk),
            "duplicate_rows": len(dup_prod_rows),
        },
    }

    # --- 2. Quality Inspections raw issues ---
    insp = raw["quality_inspections"].astype(object)
    n_insp = len(insp)
    i_idx = rng.permutation(n_insp)
    i_cur = 0

    def take_insp(count: int) -> np.ndarray:
        nonlocal i_cur
        sub = i_idx[i_cur : i_cur + count]
        i_cur += count
        return sub

    i_missing_dtype = take_insp(180)
    i_negative_count = take_insp(120)
    i_invalid_date = take_insp(100)
    i_bad_fk = take_insp(130)

    insp.loc[i_missing_dtype, "defect_type"] = np.nan
    insp.loc[i_negative_count, "defect_count"] = -5
    insp.loc[i_invalid_date, "inspection_date"] = "not-a-date"
    insp.loc[i_bad_fk, "production_id"] = "PROD-999999"

    dup_insp_rows = insp.sample(n=200, random_state=RANDOM_SEED)
    insp = pd.concat([insp, dup_insp_rows], ignore_index=True)
    raw["quality_inspections"] = insp

    manifest["datasets"]["quality_inspections"] = {
        "clean_rows": n_insp,
        "raw_rows": len(insp),
        "injected_issues": {
            "missing_defect_type": len(i_missing_dtype),
            "negative_defect_count": len(i_negative_count),
            "invalid_inspection_date": len(i_invalid_date),
            "invalid_production_id_fk": len(i_bad_fk),
            "duplicate_rows": len(dup_insp_rows),
        },
    }

    # --- 3. Suppliers raw issues ---
    sup = raw["suppliers"].astype(object)
    n_sup = len(sup)
    s_idx = rng.permutation(n_sup)

    sup.loc[s_idx[0:60], "supplier_name"] = np.nan
    sup.loc[s_idx[60:110], "quantity_received"] = -250
    sup.loc[s_idx[110:155], "delivery_date"] = "2025-99-99"
    sup.loc[s_idx[155:210], "quality_rating"] = "N/A"
    # Inconsistent supplier_name for SUP-001
    sup.loc[s_idx[210:250], "supplier_id"] = "SUP-001"
    sup.loc[s_idx[210:250], "supplier_name"] = "Pacific Wafer Tech (Alias)"

    dup_sup_rows = sup.sample(n=75, random_state=RANDOM_SEED)
    sup = pd.concat([sup, dup_sup_rows], ignore_index=True)
    raw["suppliers"] = sup

    manifest["datasets"]["suppliers"] = {
        "clean_rows": n_sup,
        "raw_rows": len(sup),
        "injected_issues": {
            "missing_supplier_name": 60,
            "negative_quantity_received": 50,
            "invalid_delivery_date": 45,
            "invalid_dtype_quality_rating": 55,
            "inconsistent_supplier_name": 40,
            "duplicate_rows": len(dup_sup_rows),
        },
    }

    # --- 4. Machine Performance raw issues ---
    mch = raw["machine_performance"].astype(object)
    n_mch = len(mch)
    m_idx = rng.permutation(n_mch)

    mch.loc[m_idx[0:140], "temperature"] = np.nan
    mch.loc[m_idx[140:220], "operating_hours"] = -4.0
    mch.loc[m_idx[220:290], "downtime_hours"] = 29.5
    mch.loc[m_idx[290:360], "temperature"] = 245.0  # Extreme sensor outlier
    mch.loc[m_idx[360:420], "vibration_level"] = 28.0  # Extreme sensor outlier
    mch.loc[m_idx[420:470], "factory_id"] = "FAC-99"

    dup_mch_rows = mch.sample(n=120, random_state=RANDOM_SEED)
    mch = pd.concat([mch, dup_mch_rows], ignore_index=True)
    raw["machine_performance"] = mch

    manifest["datasets"]["machine_performance"] = {
        "clean_rows": n_mch,
        "raw_rows": len(mch),
        "injected_issues": {
            "missing_temperature": 140,
            "negative_operating_hours": 80,
            "impossible_downtime_gt_24h": 70,
            "extreme_temperature_outliers": 70,
            "extreme_vibration_outliers": 60,
            "invalid_factory_id_fk": 50,
            "duplicate_rows": len(dup_mch_rows),
        },
    }

    # --- 5. Factories raw issues (minor formatting inconsistency) ---
    fac = raw["factories"].copy()
    manifest["datasets"]["factories"] = {
        "clean_rows": len(fac),
        "raw_rows": len(fac),
        "injected_issues": {},
    }

    return raw, manifest


def save_datasets(
    datasets: Dict[str, pd.DataFrame],
    target_dir: Path,
) -> Dict[str, Path]:
    """Persist each dataset DataFrame to CSV in the target directory."""
    target_dir.mkdir(parents=True, exist_ok=True)
    saved_paths: Dict[str, Path] = {}
    for name, df in datasets.items():
        filename = DATASET_FILENAMES[name]
        path = target_dir / filename
        df.to_csv(path, index=False)
        saved_paths[name] = path
        logger.info("Saved %s dataset (%d rows) to %s", name, len(df), path)
    return saved_paths


def generate_all_datasets(
    seed: int = RANDOM_SEED,
    num_production: int | None = None,
    num_machine_telemetry: int | None = None,
    num_suppliers: int | None = None,
) -> Dict[str, Any]:
    """Orchestrate clean reference and corrupted raw dataset generation."""
    prod_count = num_production if num_production is not None else NUM_PRODUCTION_RECORDS
    mch_count = num_machine_telemetry if num_machine_telemetry is not None else NUM_MACHINE_TELEMETRY_RECORDS
    sup_count = num_suppliers if num_suppliers is not None else NUM_SUPPLIER_RECORDS

    logger.info("Starting synthetic dataset generation (seed=%d, production=%d)...", seed, prod_count)
    rng = np.random.default_rng(seed)

    factories_df = generate_factories()
    machine_registry = _build_machine_registry(factories_df)
    suppliers_df = generate_suppliers(rng, sup_count)
    machine_perf_df = generate_machine_performance(rng, machine_registry, mch_count)
    production_df = generate_production(rng, machine_registry, prod_count)
    inspections_df = generate_quality_inspections(rng, production_df)

    clean_datasets = {
        "factories": factories_df,
        "suppliers": suppliers_df,
        "machine_performance": machine_perf_df,
        "production": production_df,
        "quality_inspections": inspections_df,
    }

    raw_datasets, manifest = inject_data_quality_issues(rng, clean_datasets)

    ref_paths = save_datasets(clean_datasets, REFERENCE_DATA_DIR)
    raw_paths = save_datasets(raw_datasets, RAW_DATA_DIR)

    manifest_path = REFERENCE_DATA_DIR / "injection_manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
    logger.info("Saved data quality injection manifest to %s", manifest_path)

    return {
        "reference_paths": {k: str(v) for k, v in ref_paths.items()},
        "raw_paths": {k: str(v) for k, v in raw_paths.items()},
        "manifest_path": str(manifest_path),
        "manifest": manifest,
    }


if __name__ == "__main__":
    summary = generate_all_datasets()
    print(json.dumps(summary["manifest"], indent=2))
