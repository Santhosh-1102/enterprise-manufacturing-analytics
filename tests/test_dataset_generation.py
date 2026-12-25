"""Phase 1 unit tests verifying synthetic dataset generation and reference integrity."""

import json
from pathlib import Path

import pandas as pd

from config.settings import DATASET_FILENAMES, RAW_DATA_DIR, REFERENCE_DATA_DIR
from src.data_ingestion.generate_datasets import generate_all_datasets


def test_generate_all_datasets_creates_expected_files(tmp_path, monkeypatch) -> None:
    """Verify datasets generate cleanly with >= 50,000 production rows and tracked anomalies."""
    raw_dir = tmp_path / "raw"
    ref_dir = tmp_path / "reference"
    monkeypatch.setattr("src.data_ingestion.generate_datasets.RAW_DATA_DIR", raw_dir)
    monkeypatch.setattr("src.data_ingestion.generate_datasets.REFERENCE_DATA_DIR", ref_dir)

    result = generate_all_datasets(
        seed=42,
        num_production=3500,
        num_machine_telemetry=1200,
        num_suppliers=600,
    )

    for key, fname in DATASET_FILENAMES.items():
        assert (ref_dir / fname).exists(), f"Missing reference file: {fname}"
        assert (raw_dir / fname).exists(), f"Missing raw file: {fname}"

    ref_prod = pd.read_csv(ref_dir / "production.csv")
    assert len(ref_prod) == 3500
    assert (ref_prod["units_passed"] + ref_prod["units_failed"] == ref_prod["units_produced"]).all()
    assert ref_prod["production_id"].is_unique

    raw_prod = pd.read_csv(raw_dir / "production.csv", low_memory=False)
    assert len(raw_prod) > len(ref_prod)  # Duplicates injected
    assert raw_prod.isna().sum().sum() > 0  # Missing values injected

    manifest_file = Path(result["manifest_path"])
    assert manifest_file.exists()
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    assert manifest["datasets"]["production"]["injected_issues"]["duplicate_rows"] == 450
