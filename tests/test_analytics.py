"""Phase 5 & 7 unit tests for Manufacturing KPIs and Root Cause Analysis."""

import numpy as np
import pandas as pd
import pytest

from src.analytics.kpi_engine import (
    calculate_factory_performance,
    calculate_machine_kpis,
    calculate_production_kpis,
    calculate_supplier_kpis,
    generate_quality_summary,
)
from src.root_cause_analysis.investigator import run_root_cause_analysis


def _sample_datasets():
    factories = pd.DataFrame(
        {
            "factory_id": ["FAC-03", "FAC-05"],
            "factory_name": ["Dresden", "Penang"],
            "country": ["Germany", "Malaysia"],
            "region": ["Europe", "Asia-Pacific"],
            "production_capacity": [1000, 1000],
        }
    )
    production = pd.DataFrame(
        {
            "production_id": ["P1", "P2", "P3", "P4"],
            "factory_id": ["FAC-03", "FAC-03", "FAC-05", "FAC-05"],
            "production_line": ["LINE-A", "LINE-A", "LINE-B", "LINE-B"],
            "product_id": ["PRD-PMIC-200", "PRD-PMIC-200", "PRD-MCU-100", "PRD-MCU-100"],
            "production_date": ["2025-02-10", "2025-08-10", "2025-02-10", "2025-08-10"],
            "shift": ["Morning", "Night", "Morning", "Night"],
            "units_produced": [500, 500, 400, 400],
            "units_passed": [490, 440, 388, 376],
            "units_failed": [10, 60, 12, 24],
            "production_duration": [7.5, 8.0, 9.0, 9.5],
            "machine_id": ["MCH-025", "MCH-025", "MCH-050", "MCH-050"],
            "operator_id": ["OPR-001", "OPR-002", "OPR-003", "OPR-004"],
        }
    )
    inspections = pd.DataFrame(
        {
            "inspection_id": ["I1", "I2", "I3", "I4"],
            "production_id": ["P1", "P2", "P3", "P4"],
            "product_id": ["PRD-PMIC-200", "PRD-PMIC-200", "PRD-MCU-100", "PRD-MCU-100"],
            "inspection_date": ["2025-02-10", "2025-08-10", "2025-02-10", "2025-08-10"],
            "defect_type": ["Solder Bridge", "Thermal Failure", "Voltage Drift", "Voltage Drift"],
            "defect_severity": ["Major", "Critical", "Minor", "Major"],
            "inspection_status": ["Rework", "Fail", "Rework", "Fail"],
            "defect_count": [10, 60, 12, 24],
        }
    )
    machine = pd.DataFrame(
        {
            "machine_id": ["MCH-025", "MCH-025", "MCH-050", "MCH-050"],
            "factory_id": ["FAC-03", "FAC-03", "FAC-05", "FAC-05"],
            "operating_hours": [21.0, 19.0, 17.0, 16.0],
            "downtime_hours": [1.0, 2.0, 4.0, 5.0],
            "maintenance_date": ["2025-02-10", "2025-08-10", "2025-02-10", "2025-08-10"],
            "temperature": [65.0, 91.0, 66.0, 67.0],
            "vibration_level": [2.2, 6.4, 2.3, 2.4],
            "machine_status": ["Operational", "Degraded", "Operational", "Maintenance"],
        }
    )
    suppliers = pd.DataFrame(
        {
            "supplier_id": ["SUP-004", "SUP-004"],
            "supplier_name": ["Apex Silicon Corp", "Apex Silicon Corp"],
            "component_name": ["Power Management IC", "Power Management IC"],
            "delivery_date": ["2025-03-01", "2025-08-10"],
            "expected_delivery_date": ["2025-03-01", "2025-08-05"],
            "quantity_ordered": [1000, 1000],
            "quantity_received": [1000, 850],
            "quality_rating": [90.0, 74.0],
        }
    )
    return {
        "factories": factories,
        "production": production,
        "quality_inspections": inspections,
        "machine_performance": machine,
        "suppliers": suppliers,
    }


def test_kpi_calculations_exact_values() -> None:
    """Verify Production, Quality, Machine, and Supplier KPI math."""
    data = _sample_datasets()

    prod_kpis = calculate_production_kpis(data["production"], data["factories"])
    assert prod_kpis["summary"]["total_units_produced"] == 1800
    assert prod_kpis["summary"]["total_units_passed"] == 1694
    assert prod_kpis["summary"]["total_units_failed"] == 106

    qual_kpis = generate_quality_summary(data["production"], data["quality_inspections"])
    assert np.isclose(qual_kpis["summary"]["first_pass_yield_pct"], 1694 / 1800 * 100, atol=0.02)
    assert np.isclose(qual_kpis["summary"]["defect_rate_pct"], 106 / 1800 * 100, atol=0.02)
    assert qual_kpis["summary"]["rejection_rate_pct"] == 50.0

    fac_perf = calculate_factory_performance(data["production"], data["factories"])
    assert len(fac_perf) == 2

    mch_kpis = calculate_machine_kpis(data["machine_performance"])
    assert np.isclose(mch_kpis["summary"]["machine_availability_pct"], 73.0 / 85.0 * 100, atol=0.02)
    assert mch_kpis["summary"]["abnormal_machine_readings"] == 1

    sup_kpis = calculate_supplier_kpis(data["suppliers"])
    assert sup_kpis["summary"]["on_time_delivery_rate_pct"] == 50.0
    assert sup_kpis["summary"]["total_quantity_shortage"] == 150
    assert sup_kpis["summary"]["avg_supplier_quality_rating"] == 82.0


def test_empty_production_kpis_raises() -> None:
    """Negative test: empty production data should raise ValueError."""
    data = _sample_datasets()
    with pytest.raises(ValueError, match="empty DataFrame"):
        calculate_production_kpis(data["production"].iloc[0:0], data["factories"])


def test_root_cause_analysis_distinguishes_observed_vs_confirmed() -> None:
    """RCA should surface H2 shifts and avoid claiming unproven causation."""
    data = _sample_datasets()
    rca = run_root_cause_analysis(data)

    s1 = rca["scenario_1_line_defects"]
    assert s1["metrics"]["h2_defect_rate_pct"] > s1["metrics"]["h1_defect_rate_pct"]
    assert "does not prove causation" in s1["confirmed_root_cause_status"]

    s3 = rca["scenario_3_supplier_degradation"]
    assert "SUP-004" in s3["degraded_suppliers"]
