"""Centralized configuration settings for the platform."""

from pathlib import Path
import os

# Project root directory
BASE_DIR: Path = Path(__file__).resolve().parent.parent

# Data directories
DATA_DIR: Path = BASE_DIR / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"
PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"
REFERENCE_DATA_DIR: Path = DATA_DIR / "reference"

# Output directories
LOGS_DIR: Path = BASE_DIR / "logs"
REPORTS_DIR: Path = BASE_DIR / "reports"
SQL_DIR: Path = BASE_DIR / "sql"

# Ensure critical directories exist at runtime
for directory in (RAW_DATA_DIR, PROCESSED_DATA_DIR, REFERENCE_DATA_DIR, LOGS_DIR, REPORTS_DIR):
    directory.mkdir(parents=True, exist_ok=True)

# Synthetic dataset generation parameters
RANDOM_SEED: int = 42
NUM_PRODUCTION_RECORDS: int = 52_000
NUM_MACHINE_TELEMETRY_RECORDS: int = 18_000
NUM_SUPPLIER_RECORDS: int = 5_000
START_DATE: str = "2025-01-01"
END_DATE: str = "2025-12-31"

# Database configuration (loaded from environment variables with safe defaults)
DB_HOST: str = os.getenv("PGHOST", "localhost")
DB_PORT: int = int(os.getenv("PGPORT", "5432"))
DB_NAME: str = os.getenv("PGDATABASE", "manufacturing_analytics")
DB_USER: str = os.getenv("PGUSER", "postgres")
DB_PASSWORD: str = os.getenv("PGPASSWORD", "")

# Dataset filenames
DATASET_FILENAMES = {
    "factories": "factories.csv",
    "production": "production.csv",
    "quality_inspections": "quality_inspections.csv",
    "suppliers": "suppliers.csv",
    "machine_performance": "machine_performance.csv",
}
