"""Phase 3 unit tests for the Data Quality Monitoring module."""

import pandas as pd
import pytest

from src.data_validation.quality_monitor import (
    run_quality_audit,
    validate_machine_performance,
    validate_production_records,
    validate_quality_inspections,
    validate_suppliers,
)


def test_validate_production_records_calculates_exact_score() -> None:
    """Data Quality Score should reflect exact valid / total record ratio."""
    df = pd.DataFrame(
        {
            "production_id": ["P1", "P2", "P3", "P4"],
            "factory_id": ["FAC-01", "FAC-99", "FAC-01", "FAC-01"],
            "production_date": ["2025-01-10", "2025-01-10", "bad-date", "2025-01-10"],
            "shift": ["Morning", "Morning", "Morning", "Night"],
            "units_produced": ["100", "100", "100", "100"],
            "units_passed": ["95", "95", "95", "120"],  # P4 passed > produced
            "units_failed": ["5", "5", "5", "0"],
            "production_duration": ["8.0", "8.0", "8.0", "8.0"],
            "machine_id": ["MCH-001", "MCH-001", "MCH-001", "MCH-001"],
        }
    )

    res = validate_production_records(df, {"FAC-01"}, {"MCH-001"})
    assert res["total_records"] == 4
    assert res["valid_records"] == 1
    assert res["invalid_records"] == 3
    assert res["data_quality_score"] == 25.0
    assert res["checks"]["invalid_factory_ids"] == 1
    assert res["checks"]["incorrect_date_formats"] == 1
    assert res["checks"]["units_passed_exceeds_produced"] == 1


def test_validate_empty_production_raises() -> None:
    """Empty DataFrame should raise ValueError rather than silently returning 0%."""
    with pytest.raises(ValueError, match="empty production"):
        validate_production_records(pd.DataFrame(), {"FAC-01"})


def test_validate_suppliers_and_inspections_and_machines() -> None:
    """Verify supplier alias checks, orphan FKs, and abnormal sensor detection."""
    insp = pd.DataFrame(
        {
            "inspection_id": ["I1", "I2"],
            "production_id": ["P1", "PROD-MISSING"],
            "inspection_date": ["2025-01-10", "2025-01-10"],
            "defect_type": ["None", "Solder Bridge"],
            "defect_count": [0, -3],
        }
    )
    insp_res = validate_quality_inspections(insp, {"P1"})
    assert insp_res["valid_records"] == 1
    assert insp_res["checks"]["referential_integrity_production"] == 1
    assert insp_res["checks"]["negative_defect_counts"] == 1

    sup = pd.DataFrame(
        {
            "supplier_id": ["SUP-001", "SUP-002"],
            "supplier_name": ["Wrong Alias", "Nordic Semiconductor Supply"],
            "delivery_date": ["2025-01-10", "2025-01-10"],
            "expected_delivery_date": ["2025-01-10", "2025-01-10"],
            "quantity_ordered": [100, 100],
            "quantity_received": [100, 100],
            "quality_rating": [95.0, 96.0],
        }
    )
    sup_res = validate_suppliers(sup)
    assert sup_res["valid_records"] == 1
    assert sup_res["checks"]["inconsistent_supplier_info"] == 1

    mch = pd.DataFrame(
        {
            "machine_id": ["MCH-001", "MCH-001"],
            "factory_id": ["FAC-01", "FAC-01"],
            "operating_hours": [20.0, 20.0],
            "downtime_hours": [1.0, 1.0],
            "maintenance_date": ["2025-01-10", "2025-01-10"],
            "temperature": [65.0, 240.0],
            "vibration_level": [2.0, 2.0],
        }
    )
    mch_res = validate_machine_performance(mch, {"FAC-01"})
    assert mch_res["valid_records"] == 1
    assert mch_res["checks"]["abnormal_machine_readings"] == 1


def test_run_quality_audit_aggregates_score(tmp_path, monkeypatch) -> None:
    """Overall platform score should aggregate valid/total across all audited tables."""
    monkeypatch.setattr("src.data_validation.quality_monitor.REPORTS_DIR", tmp_path)
    monkeypatch.setattr("src.data_validation.quality_monitor.PROCESSED_DATA_DIR", tmp_path)

    datasets = {
        "factories": pd.DataFrame({"factory_id": ["FAC-01"]}),
        "production": pd.DataFrame(
            {
                "production_id": ["P1"],
                "factory_id": ["FAC-01"],
                "production_date": ["2025-01-01"],
                "shift": ["Morning"],
                "units_produced": [100],
                "units_passed": [95],
                "units_failed": [5],
                "production_duration": [8.0],
                "machine_id": ["MCH-001"],
            }
        ),
        "quality_inspections": pd.DataFrame(
            {
                "inspection_id": ["I1"],
                "production_id": ["P1"],
                "inspection_date": ["2025-01-01"],
                "defect_type": ["Solder Bridge"],
                "defect_count": [5],
            }
        ),
        "suppliers": pd.DataFrame(
            {
                "supplier_id": ["SUP-001"],
                "supplier_name": ["Pacific Wafer Technologies"],
                "delivery_date": ["2025-01-01"],
                "expected_delivery_date": ["2025-01-01"],
                "quantity_ordered": [100],
                "quantity_received": [100],
                "quality_rating": [95.0],
            }
        ),
        "machine_performance": pd.DataFrame(
            {
                "machine_id": ["MCH-001"],
                "factory_id": ["FAC-01"],
                "operating_hours": [20.0],
                "downtime_hours": [1.0],
                "maintenance_date": ["2025-01-01"],
                "temperature": [65.0],
                "vibration_level": [2.0],
            }
        ),
    }

    report = run_quality_audit(datasets, stage="test", save_report=True)
    assert report["summary"]["data_quality_score"] == 100.0
    assert (tmp_path / "data_quality_test_report.json").exists()
    assert (tmp_path / "validation_history.csv").exists()
