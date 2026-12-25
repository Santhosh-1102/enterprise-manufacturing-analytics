"""End-to-end orchestrator running generation, cleaning, KPIs, anomalies, RCA, and reporting."""

from __future__ import annotations

from src.analytics.kpi_engine import compute_all_kpis
from src.anomaly_detection.detector import run_anomaly_detection
from src.data_ingestion.generate_datasets import generate_all_datasets
from src.data_processing.cleaner import run_cleaning_pipeline
from src.reporting.report_generator import generate_all_reports
from src.root_cause_analysis.investigator import run_root_cause_analysis
from src.utils.logger import get_logger

logger = get_logger(__name__)


def run_full_pipeline(regenerate_data: bool = False) -> dict:
    """Execute the full manufacturing analytics pipeline from raw data to reports."""
    if regenerate_data:
        generate_all_datasets()

    cleaning_result = run_cleaning_pipeline(save_outputs=True)
    datasets = cleaning_result["cleaned_datasets"]

    kpis = compute_all_kpis(datasets)
    anomalies = run_anomaly_detection(datasets)
    rca = run_root_cause_analysis(datasets)
    reports = generate_all_reports()

    logger.info("Full pipeline execution completed successfully.")
    return {
        "cleaning": cleaning_result,
        "kpis": kpis,
        "anomalies": anomalies,
        "rca": rca,
        "reports": reports,
    }


if __name__ == "__main__":
    run_full_pipeline(regenerate_data=False)
