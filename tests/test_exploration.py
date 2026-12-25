"""Phase 2 unit tests for dataset loading and exploratory profiling."""

import numpy as np
import pandas as pd
import pytest

from src.data_ingestion.loader import load_dataset
from src.data_processing.exploration import (
    detect_non_numeric_values,
    explore_production_overview,
    inspect_date_formats,
    profile_dataframe,
    summarize_numeric_stats,
)


def test_load_dataset_missing_file_raises(tmp_path) -> None:
    """Missing CSVs should raise a clear FileNotFoundError."""
    with pytest.raises(FileNotFoundError, match="Dataset file not found"):
        load_dataset("production", base_dir=tmp_path)


def test_load_dataset_invalid_name_raises() -> None:
    """Unknown dataset names should fail fast with ValueError."""
    with pytest.raises(ValueError, match="Unknown dataset"):
        load_dataset("unknown_table")


def test_profile_and_numeric_stats() -> None:
    """Verify profiling and NumPy percentile calculations handle mixed/missing data."""
    df = pd.DataFrame(
        {
            "id": [1, 2, 2, 3, 4],
            "units_produced": ["100", "200", "200", "INVALID_NUM", "300"],
            "production_date": ["2025-01-01", "15-05-2025", "15-05-2025", "2025/13/45", None],
        }
    )

    profile = profile_dataframe(df, "sample")
    assert profile["rows"] == 5
    assert profile["duplicate_rows"] == 1
    assert profile["total_missing_cells"] == 1

    stats = summarize_numeric_stats(df, ["units_produced"])
    assert len(stats) == 1
    row = stats.iloc[0]
    assert row["valid_count"] == 4
    assert np.isclose(row["median"], 200.0)
    assert np.isclose(row["mean"], 200.0)

    bad_nums = detect_non_numeric_values(df, ["units_produced"])
    assert bad_nums["units_produced"]["invalid_count"] == 1

    date_check = inspect_date_formats(df, ["production_date"])
    assert date_check["production_date"]["valid_iso"] == 1
    assert date_check["production_date"]["non_iso_parseable"] == 2
    assert date_check["production_date"]["unparseable_invalid"] == 1


def test_explore_production_overview_filters_impossible_rows() -> None:
    """Directional exploration should exclude negative/impossible batches cleanly."""
    df = pd.DataFrame(
        {
            "production_id": ["P1", "P2", "P3"],
            "factory_id": ["FAC-01", "FAC-01", "FAC-02"],
            "shift": ["Morning", "Night", "Morning"],
            "product_id": ["PRD-1", "PRD-1", "PRD-2"],
            "units_produced": [100, -50, 200],
            "units_passed": [95, 10, 250],  # P3 is impossible (passed > produced)
            "units_failed": [5, 0, 0],
            "production_duration": [8.0, 8.0, 8.0],
        }
    )

    overview = explore_production_overview(df)
    by_fac = overview["by_factory"]
    assert len(by_fac) == 1
    assert by_fac.iloc[0]["factory_id"] == "FAC-01"
    assert by_fac.iloc[0]["total_produced"] == 100
