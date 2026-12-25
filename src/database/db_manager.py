"""PostgreSQL database integration layer using SQLAlchemy."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from config.settings import DB_HOST, DB_NAME, DB_PASSWORD, DB_PORT, DB_USER, SQL_DIR
from src.data_ingestion.loader import load_all_datasets
from src.utils.logger import get_logger

logger = get_logger(__name__)


def build_postgres_url(
    user: str = DB_USER,
    password: str = DB_PASSWORD,
    host: str = DB_HOST,
    port: int = DB_PORT,
    db_name: str = DB_NAME,
) -> str:
    """Build a SQLAlchemy PostgreSQL connection URL."""
    auth = f"{user}:{password}" if password else user
    return f"postgresql+psycopg2://{auth}@{host}:{port}/{db_name}"


def get_engine(connection_url: Optional[str] = None) -> Engine:
    """Create a SQLAlchemy engine (defaults to PostgreSQL from config)."""
    url = connection_url or build_postgres_url()
    return create_engine(url, pool_pre_ping=True, future=True)


def init_database_schema(engine: Engine, schema_path: Path | None = None) -> None:
    """Execute DDL statements from sql/schema.sql on the target database."""
    target_path = schema_path or (SQL_DIR / "schema.sql")
    if not target_path.exists():
        raise FileNotFoundError(f"Schema SQL file not found: {target_path}")

    ddl_sql = target_path.read_text(encoding="utf-8")
    statements = [stmt.strip() for stmt in ddl_sql.split(";") if stmt.strip()]

    try:
        with engine.begin() as conn:
            for stmt in statements:
                conn.execute(text(stmt))
        logger.info("Initialized database schema (%d DDL statements) from %s", len(statements), target_path)
    except SQLAlchemyError as exc:
        logger.error("Failed initializing database schema: %s", exc)
        raise RuntimeError(f"Database schema initialization failed: {exc}") from exc


def load_processed_data_to_db(engine: Engine, chunksize: int = 2000) -> Dict[str, int]:
    """Load all five cleaned datasets into the database in parent-before-child order."""
    datasets = load_all_datasets(source="processed")
    load_order = ["factories", "suppliers", "machine_performance", "production", "quality_inspections"]
    row_counts: Dict[str, int] = {}

    try:
        # Clear tables in reverse FK order before reloading idempotently
        with engine.begin() as conn:
            for table in reversed(load_order):
                conn.execute(text(f"DELETE FROM {table}"))

        for table in load_order:
            df = datasets[table]
            df.to_sql(table, engine, if_exists="append", index=False, chunksize=chunksize, method="multi")
            row_counts[table] = len(df)
            logger.info("Loaded %d rows into table '%s'", len(df), table)
    except SQLAlchemyError as exc:
        logger.error("Database load failed: %s", exc)
        raise RuntimeError(f"Failed loading processed datasets to database: {exc}") from exc

    return row_counts


def fetch_dataframe(engine: Engine, query: str, params: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
    """Execute a parameterized SELECT query and return results as a DataFrame."""
    try:
        with engine.connect() as conn:
            df = pd.read_sql_query(text(query), conn, params=params or {})
        logger.info("Executed SQL query (%d rows returned)", len(df))
        return df
    except (SQLAlchemyError, pd.errors.DatabaseError) as exc:
        logger.error("SQL query execution failed: %s", exc)
        raise RuntimeError(f"SQL query failed: {exc}") from exc


def get_factory_drilldown(
    engine: Engine,
    factory_id: str,
    start_date: str = "2025-01-01",
    end_date: str = "2025-12-31",
) -> pd.DataFrame:
    """Run parameterized factory-level production performance query."""
    sql = """
        SELECT
            p.production_line,
            p.product_id,
            COUNT(*) AS batches,
            SUM(p.units_produced) AS units_produced,
            SUM(p.units_failed) AS units_failed,
            ROUND(CAST(SUM(p.units_passed) AS NUMERIC) / NULLIF(SUM(p.units_produced), 0) * 100, 2) AS yield_pct
        FROM production p
        WHERE p.factory_id = :factory_id
          AND p.production_date BETWEEN :start_date AND :end_date
        GROUP BY p.production_line, p.product_id
        ORDER BY yield_pct ASC
    """
    return fetch_dataframe(
        engine,
        sql,
        params={"factory_id": factory_id, "start_date": start_date, "end_date": end_date},
    )


def get_factory_performance_summary(engine: Engine) -> pd.DataFrame:
    """Fetch factory-level production, yield, and defect rate directly via SQL."""
    sql = """
        SELECT
            f.factory_id,
            f.factory_name,
            f.region,
            COUNT(p.production_id) AS total_batches,
            SUM(p.units_produced) AS total_units_produced,
            SUM(p.units_passed) AS total_units_passed,
            SUM(p.units_failed) AS total_units_failed,
            ROUND(CAST(SUM(p.units_passed) AS NUMERIC) / NULLIF(SUM(p.units_produced), 0) * 100, 2) AS first_pass_yield_pct,
            ROUND(CAST(SUM(p.units_failed) AS NUMERIC) / NULLIF(SUM(p.units_produced), 0) * 100, 2) AS defect_rate_pct
        FROM factories f
        JOIN production p ON f.factory_id = p.factory_id
        GROUP BY f.factory_id, f.factory_name, f.region
        ORDER BY first_pass_yield_pct DESC
    """
    return fetch_dataframe(engine, sql)
