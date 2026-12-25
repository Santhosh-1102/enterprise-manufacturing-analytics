# Enterprise Manufacturing Intelligence & Data Quality Analytics Platform

A production-style enterprise manufacturing analytics system built with Python, Pandas, NumPy, PostgreSQL, SQL, Plotly, Streamlit, OpenPyXL, ReportLab, and Pytest.

---

## 1. Project Overview & Business Problem

A multinational electronics component manufacturer operating six factories across North America, Europe, and Asia-Pacific requires a centralized operational analytics platform to replace fragmented plant spreadsheets.

Management needs unified visibility into:
- **Manufacturing performance & efficiency** (batch throughput, cycle duration, capacity utilization)
- **Product quality & defect hotspots** (First Pass Yield, rejection rates, defect categories by line and shift)
- **Equipment reliability** (machine availability, downtime, thermal and vibration anomalies)
- **Supplier reliability** (on-time delivery, component shortages, quality rating shifts)
- **Data quality governance** (automated detection of missing, duplicated, malformed, or referentially broken records)
- **Evidence-based root cause investigation** (separating statistically observed patterns from confirmed physical root causes)

> **Note:** All datasets are 100% synthetic and generated purely for engineering demonstration.

---

## 2. Technical Architecture

```text
enterprise-manufacturing-analytics/
├── config/                  # Centralized paths, seeds, and PostgreSQL environment settings
├── data/
│   ├── raw/                 # Corrupted plant feeds with tracked anomalies
│   ├── processed/           # Validated, cleaned CSV datasets + validation_history.csv
│   └── reference/           # Clean ground-truth baselines + injection_manifest.json
├── notebooks/               # Jupyter notebooks (exploration, cleaning, stats, KPIs)
├── src/
│   ├── data_ingestion/      # Synthetic dataset generator & safe CSV loader
│   ├── data_processing/     # Exploratory profiler & Pandas cleaning pipeline
│   ├── data_validation/     # 10-rule Data Quality Monitoring engine & score calculator
│   ├── analytics/           # Production, Quality, Machine, and Supplier KPI engine
│   ├── anomaly_detection/   # NumPy Z-score, IQR, and Std-Dev anomaly detector
│   ├── root_cause_analysis/ # Evidence-based RCA separating correlation from causation
│   ├── database/            # SQLAlchemy + psycopg2 PostgreSQL schema & query manager
│   ├── reporting/           # Automated Excel (.xlsx), PDF (.pdf), and CSV reports
│   └── utils/               # Structured console + file logging
├── dashboard/               # 7-page interactive Streamlit enterprise dashboard
├── sql/                     # Normalized PostgreSQL DDL (schema.sql) + 22 analytical queries
├── tests/                   # Pytest unit and data validation test suite
└── reports/                 # Generated JSON audits, Matplotlib charts, Excel, PDF, CSV outputs
```

---

## 3. Technology Stack

- **Data Engineering & Numerical Analysis:** Python 3.12, Pandas, NumPy
- **Database:** PostgreSQL 18, SQLAlchemy, psycopg2, SQL (CTEs, Window Functions, Joins, Subqueries)
- **Visualization & Dashboard:** Streamlit, Plotly, Matplotlib, Seaborn
- **Automated Reporting:** OpenPyXL (Excel with embedded charts), ReportLab (PDF), CSV
- **Testing & Tooling:** Pytest, `pytest-cov`, Jupyter Notebook, Git

---

## 4. Dataset Description

| Dataset | Clean Reference Rows | Raw Corrupted Rows | Processed Valid Rows | Key Columns |
|---|---:|---:|---:|---|
| `factories` | 6 | 6 | 6 | `factory_id`, `factory_name`, `country`, `region`, `production_capacity` |
| `production` | 52,000 | 52,450 | 50,450 | `production_id`, `factory_id`, `production_line`, `product_id`, `production_date`, `shift`, `units_produced`, `units_passed`, `units_failed`, `production_duration`, `machine_id`, `operator_id` |
| `quality_inspections` | 51,927 | 52,127 | 50,043 | `inspection_id`, `production_id`, `product_id`, `inspection_date`, `defect_type`, `defect_severity`, `inspection_status`, `defect_count` |
| `suppliers` | 5,000 | 5,075 | 4,850 | `supplier_id`, `supplier_name`, `component_name`, `delivery_date`, `expected_delivery_date`, `quantity_ordered`, `quantity_received`, `quality_rating` |
| `machine_performance` | 18,000 | 18,120 | 17,670 | `machine_id`, `factory_id`, `operating_hours`, `downtime_hours`, `maintenance_date`, `temperature`, `vibration_level`, `machine_status` |

Controlled issues injected into `data/raw/` include missing values, exact/key duplicates, `"INVALID_NUM"` type errors, malformed/non-ISO dates, negative quantities, `units_passed > units_produced`, impossible durations/downtimes (`> 24h`), inconsistent factory IDs (`fac-01`, `FAC_02`), unknown foreign keys (`FAC-99`, `MCH-999`, `PROD-999999`), supplier name aliases, and extreme sensor spikes (`245°C`).

---

## 5. Installation & Setup

```powershell
# 1. Navigate to project directory
cd D:\enterprise-manufacturing-analytics

# 2. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt
```

---

## 6. Database Configuration (PostgreSQL)

1. Copy `.env.example` to `.env` and set your PostgreSQL credentials:

```env
PGHOST=localhost
PGPORT=5432
PGDATABASE=manufacturing_analytics
PGUSER=postgres
PGPASSWORD=your_postgres_password
```

2. Create the database (`manufacturing_analytics`) and initialize the normalized schema + load cleaned data:

```powershell
psql -U postgres -c "CREATE DATABASE manufacturing_analytics;"
.\.venv\Scripts\python.exe -c "from src.database.db_manager import get_engine, init_database_schema, load_processed_data_to_db; eng = get_engine(); init_database_schema(eng); load_processed_data_to_db(eng)"
```

---

## 7. Running the Platform

```powershell
# Generate raw & reference datasets (52,000+ production records)
.\.venv\Scripts\python.exe -m src.data_ingestion.generate_datasets

# Run exploratory profiling
.\.venv\Scripts\python.exe -m src.data_processing.exploration

# Audit raw quality, clean datasets, and export data/processed/
.\.venv\Scripts\python.exe -m src.data_processing.cleaner

# Run KPIs, statistical anomaly detection, RCA, and automated Excel/PDF/CSV reports
.\.venv\Scripts\python.exe -m src.run_pipeline

# Launch the 7-page Streamlit dashboard
.\.venv\Scripts\streamlit.exe run dashboard/app.py
```

---

## 8. Dashboard Pages

The Streamlit application (`dashboard/app.py`) provides Dark/Light theme switching, global Factory / Date Range / Product filters, interactive Plotly visuals, and CSV downloads across 7 pages:
1. **Executive Overview** — Total output, production efficiency, first pass yield, defect rate, raw data quality score, and factory scorecard.
2. **Production Analytics** — Daily volume, monthly yield trends, and factory/line comparisons.
3. **Quality Analytics** — Defect categories, factory defect rates, first pass yield, and monthly rejection trends.
4. **Machine Analytics** — Machine availability, downtime by plant, thermal trends, and statistical anomaly logs.
5. **Supplier Analytics** — On-time delivery rate, quality ratings, and component shortages.
6. **Data Quality Monitoring** — Missing/duplicate/invalid metrics, dataset quality scores, and validation run history.
7. **Root Cause Analysis** — Evidence-based investigation panels distinguishing observed correlations from confirmed causes.

---

## 9. Sample Verified Analytical Findings

From executing the pipeline on the generated 2025 enterprise dataset:

- **Data Quality Audit:**
  - Raw layer: `123,466` valid / `127,772` total records (**`96.63%`** Data Quality Score; `4,306` invalid records flagged).
  - Processed layer: `123,013` valid / `123,013` total records (**`100.00%`** Data Quality Score).
- **Executive Manufacturing KPIs:**
  - Total Units Produced: **`27,397,459`** | Passed: **`26,497,809`** | Failed: **`899,650`**
  - First Pass Yield: **`96.72%`** | Defect Rate: **`3.28%`** | Production Efficiency: **`93.05%`**
  - Machine Availability: **`94.21%`** (`21,995.89` total downtime hours; `437` threshold alerts)
  - Supplier On-Time Delivery: **`73.65%`** | Avg Quality Rating: **`92.21 / 100`** | Total Shortages: **`1,125,671`** units
- **Statistical Anomaly Detection (NumPy Z-Score, IQR, Std-Dev):**
  - Flagged **`2,604`** production batch anomalies out of `50,450` batches (e.g., `PROD-039598` on `FAC-03 LINE-A` at `15.55%` defect rate, `Z = 7.48`).
  - Flagged **`1,196`** machine telemetry anomalies out of `17,670` logs (e.g., thermal spikes up to `113.7°C` and vibration spikes up to `9.81 mm/s`).
- **Root Cause Investigation Highlights (Observed Patterns vs. Confirmed Causes):**
  - *Line Defect Surge (`FAC-03 LINE-A`):* Defect rate increased from **`3.13%`** (H1) to **`8.09%`** (H2) vs **`3.26%`** peer baseline, co-occurring with higher H2 machine temperature/vibration and concentrated in `PRD-PMIC-200` and `Night` shift. *Confirmed root cause requires physical reflow calibration and incoming IC lot testing.*
  - *Factory Efficiency Drop (`FAC-05`):* Averages **`9.11h`** cycle duration (vs `7.90h` peers) and **`3.58h`** downtime/log (vs `0.77h` peers), sharpest on `Night` shift.
  - *Supplier Degradation:* `SUP-004` (`Apex Silicon Corp`) and `SUP-009` (`Vanguard Microdevices`) showed major H2 quality rating and delivery drops alongside `SUP-001`.

---

## 10. SQL Query Examples

All 22 analytical queries are stored in [analytical_queries.sql](file:///D:/enterprise-manufacturing-analytics/sql/analytical_queries.sql). Example using a CTE and window `LAG()`:

```sql
WITH monthly_stats AS (
    SELECT
        DATE_TRUNC('month', production_date)::DATE AS month_start,
        SUM(units_produced) AS units_produced,
        SUM(units_failed) AS units_failed,
        ROUND(SUM(units_failed)::NUMERIC / NULLIF(SUM(units_produced), 0) * 100, 3) AS defect_rate_pct
    FROM production
    GROUP BY DATE_TRUNC('month', production_date)
)
SELECT
    month_start,
    units_produced,
    defect_rate_pct,
    ROUND(defect_rate_pct - LAG(defect_rate_pct) OVER (ORDER BY month_start), 3) AS defect_rate_mom_change
FROM monthly_stats
ORDER BY month_start;
```

---

## 11. Testing Instructions

```powershell
.\.venv\Scripts\pytest.exe -v --cov=src
```

---

## 12. Future Improvements

- Add streaming ingestion (Kafka / Debezium) for real-time machine sensor anomaly alerts.
- Integrate lot-level supplier barcode genealogy (`lot_id` foreign key) to enable causal material traceability.
- Containerize the PostgreSQL instance, ETL pipeline, and Streamlit dashboard using Docker Compose and CI/CD via GitHub Actions.
