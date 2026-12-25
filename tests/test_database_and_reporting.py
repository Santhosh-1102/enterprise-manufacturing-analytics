"""Phase 4 & 9 unit tests for SQL data retrieval and Excel/PDF report exports."""

from pathlib import Path

import pandas as pd
import pytest

from src.database.db_manager import (
    fetch_dataframe,
    get_engine,
    get_factory_drilldown,
    get_factory_performance_summary,
)
from src.reporting.report_generator import export_excel_report, export_pdf_report


def test_sql_parameterized_queries_on_relational_db(tmp_path) -> None:
    """Verify schema relationships, SQL joins, and parameterized query retrieval."""
    db_file = tmp_path / "test_mfg.db"
    engine = get_engine(f"sqlite:///{db_file}")

    pd.DataFrame(
        {
            "factory_id": ["FAC-01", "FAC-02"],
            "factory_name": ["Austin", "Guadalajara"],
            "country": ["USA", "Mexico"],
            "region": ["North America", "North America"],
            "production_capacity": [45000, 38000],
        }
    ).to_sql("factories", engine, if_exists="replace", index=False)

    pd.DataFrame(
        {
            "production_id": ["P1", "P2"],
            "factory_id": ["FAC-01", "FAC-02"],
            "production_line": ["LINE-A", "LINE-B"],
            "product_id": ["PRD-MCU-100", "PRD-PMIC-200"],
            "production_date": ["2025-05-01", "2025-05-02"],
            "shift": ["Morning", "Night"],
            "units_produced": [500, 400],
            "units_passed": [490, 360],
            "units_failed": [10, 40],
            "production_duration": [8.0, 8.5],
            "machine_id": ["MCH-001", "MCH-013"],
            "operator_id": ["OPR-001", "OPR-002"],
        }
    ).to_sql("production", engine, if_exists="replace", index=False)

    summary_df = get_factory_performance_summary(engine)
    assert len(summary_df) == 2
    assert summary_df.iloc[0]["factory_id"] == "FAC-01"

    drill = get_factory_drilldown(engine, factory_id="FAC-01", start_date="2025-01-01", end_date="2025-12-31")
    assert len(drill) == 1
    assert int(drill.iloc[0]["units_produced"]) == 500


def test_sql_invalid_query_raises_runtime_error(tmp_path) -> None:
    """Negative test: querying a nonexistent table should raise RuntimeError."""
    engine = get_engine(f"sqlite:///{tmp_path / 'empty.db'}")
    with pytest.raises(RuntimeError, match="SQL query failed"):
        fetch_dataframe(engine, "SELECT * FROM nonexistent_table")


def test_excel_and_pdf_report_exports(tmp_path) -> None:
    """Verify Excel (.xlsx) and PDF (.pdf) reports are created and non-empty."""
    df = pd.DataFrame(
        {
            "factory_id": ["FAC-01", "FAC-02"],
            "units_produced": [10000, 8500],
            "first_pass_yield_pct": [97.5, 96.2],
        }
    )
    summary = {"Total Produced": 18500, "Avg Yield (%)": 96.85}

    xlsx_path = export_excel_report("unit_test_report", "Unit Test Report", summary, df, output_dir=tmp_path)
    pdf_path = export_pdf_report("unit_test_report", "Unit Test Report", summary, df, output_dir=tmp_path)

    assert Path(xlsx_path).exists() and Path(xlsx_path).stat().st_size > 1000
    assert Path(pdf_path).exists() and Path(pdf_path).stat().st_size > 1000
