"""Phase 3 unit tests for Pandas data cleaning functions."""

import pandas as pd

from src.data_processing.cleaner import (
    clean_machine_performance_data,
    clean_production_data,
    clean_quality_inspections_data,
    clean_suppliers_data,
    remove_duplicate_records,
    standardize_factory_id,
)


def test_remove_duplicate_records() -> None:
    """Duplicate rows and duplicate primary keys should be dropped cleanly."""
    df = pd.DataFrame({"id": ["A", "A", "B"], "val": [10, 10, 20]})
    cleaned, removed = remove_duplicate_records(df)
    assert removed == 1
    assert len(cleaned) == 2


def test_standardize_factory_id() -> None:
    """Lowercase and underscore factory ID variants should normalize to FAC-XX."""
    series = pd.Series(["fac-01", "FAC_02", " FAC-03 "])
    assert standardize_factory_id(series).tolist() == ["FAC-01", "FAC-02", "FAC-03"]


def test_clean_production_data_filters_invalid_and_keeps_valid() -> None:
    """Verify cleaning repairs formats and drops impossible/invalid rows."""
    raw = pd.DataFrame(
        {
            "production_id": ["P1", "P1", "P2", "P3", "P4", "P5"],
            "factory_id": ["fac-01", "fac-01", "FAC-99", "FAC-01", "FAC-01", "FAC-01"],
            "production_date": ["15-05-2025", "15-05-2025", "2025-05-15", "2025/13/45", "2025-05-16", "2025-05-17"],
            "shift": [None, None, "Morning", "Morning", "Night", "Morning"],
            "units_produced": ["100", "100", "100", "100", "-20", "200"],
            "units_passed": ["95", "95", "95", "95", "10", "250"],  # P5 impossible
            "units_failed": ["5", "5", "5", "5", "0", "0"],
            "production_duration": ["8.0", "8.0", "8.0", "8.0", "8.0", "8.0"],
            "machine_id": ["MCH-001", "MCH-001", "MCH-001", "MCH-001", "MCH-001", "MCH-001"],
        }
    )

    cleaned = clean_production_data(raw, {"FAC-01"}, {"MCH-001"})
    assert len(cleaned) == 1
    assert cleaned.iloc[0]["production_id"] == "P1"
    assert cleaned.iloc[0]["factory_id"] == "FAC-01"
    assert cleaned.iloc[0]["production_date"] == "2025-05-15"
    assert cleaned.iloc[0]["units_produced"] == 100


def test_clean_inspections_suppliers_and_machines() -> None:
    """Verify cleaning across inspections, suppliers, and machine telemetry."""
    insp = pd.DataFrame(
        {
            "inspection_id": ["I1", "I2"],
            "production_id": ["P1", "PROD-999999"],
            "inspection_date": ["2025-02-01", "2025-02-01"],
            "defect_type": [None, "Solder Bridge"],
            "defect_count": ["0", "3"],
        }
    )
    cleaned_insp = clean_quality_inspections_data(insp, {"P1"})
    assert len(cleaned_insp) == 1
    assert cleaned_insp.iloc[0]["defect_type"] == "None"

    sup = pd.DataFrame(
        {
            "supplier_id": ["SUP-001", "SUP-001"],
            "supplier_name": ["Pacific Wafer Tech (Alias)", None],
            "delivery_date": ["2025-03-01", "2025-99-99"],
            "expected_delivery_date": ["2025-03-01", "2025-03-01"],
            "quantity_ordered": ["1000", "1000"],
            "quantity_received": ["980", "-10"],
            "quality_rating": ["94.5", "90.0"],
        }
    )
    cleaned_sup = clean_suppliers_data(sup)
    assert len(cleaned_sup) == 1
    assert cleaned_sup.iloc[0]["supplier_name"] == "Pacific Wafer Technologies"

    mch = pd.DataFrame(
        {
            "machine_id": ["MCH-001", "MCH-001"],
            "factory_id": ["FAC-01", "FAC-01"],
            "operating_hours": ["20.0", "20.0"],
            "downtime_hours": ["1.0", "29.5"],
            "maintenance_date": ["2025-04-01", "2025-04-01"],
            "temperature": [None, "245.0"],
            "vibration_level": ["2.1", "2.1"],
        }
    )
    # Single remaining machine row has NaN temp, so median is NaN and dropped unless another row exists
    mch.loc[2] = ["MCH-001", "FAC-01", "19.0", "1.5", "2025-04-02", "65.0", "2.0"]
    cleaned_mch = clean_machine_performance_data(mch, {"FAC-01"})
    assert len(cleaned_mch) == 2
    assert (cleaned_mch["temperature"] == 65.0).all()
