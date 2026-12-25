"""Shared data caching, sidebar filters, and styling helpers for Streamlit pages."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any, Dict, Tuple

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config.settings import PROCESSED_DATA_DIR, REPORTS_DIR
from src.analytics.kpi_engine import compute_all_kpis
from src.anomaly_detection.detector import run_anomaly_detection
from src.data_ingestion.loader import load_all_datasets
from src.root_cause_analysis.investigator import run_root_cause_analysis


@st.cache_data(show_spinner="Loading manufacturing datasets...")
def load_platform_data() -> Dict[str, pd.DataFrame]:
    """Load and cache processed datasets for dashboard rendering."""
    data = load_all_datasets(source="processed")
    data["production"]["production_date"] = pd.to_datetime(data["production"]["production_date"])
    data["quality_inspections"]["inspection_date"] = pd.to_datetime(data["quality_inspections"]["inspection_date"])
    data["machine_performance"]["maintenance_date"] = pd.to_datetime(data["machine_performance"]["maintenance_date"])
    data["suppliers"]["delivery_date"] = pd.to_datetime(data["suppliers"]["delivery_date"])
    data["suppliers"]["expected_delivery_date"] = pd.to_datetime(data["suppliers"]["expected_delivery_date"])
    return data


@st.cache_data(show_spinner=False)
def load_quality_reports() -> Dict[str, Any]:
    """Load raw & processed data quality audit JSONs plus validation history."""
    raw_path = REPORTS_DIR / "data_quality_raw_report.json"
    proc_path = REPORTS_DIR / "data_quality_processed_report.json"
    hist_path = PROCESSED_DATA_DIR / "validation_history.csv"

    raw_rep = json.loads(raw_path.read_text(encoding="utf-8")) if raw_path.exists() else {}
    proc_rep = json.loads(proc_path.read_text(encoding="utf-8")) if proc_path.exists() else {}
    hist_df = pd.read_csv(hist_path) if hist_path.exists() else pd.DataFrame()
    return {"raw": raw_rep, "processed": proc_rep, "history": hist_df}


def apply_enterprise_theme() -> str:
    """Render sidebar theme switcher and inject clean enterprise CSS."""
    theme_mode = st.sidebar.radio("Appearance", ["Dark", "Light"], horizontal=True, key="ui_theme")

    if theme_mode == "Dark":
        bg = "#0E1117"
        card_bg = "#161B26"
        border = "#283244"
        text = "#F1F5F9"
        sub = "#94A3B8"
        plotly_template = "plotly_dark"
    else:
        bg = "#F8FAFC"
        card_bg = "#FFFFFF"
        border = "#E2E8F0"
        text = "#0F172A"
        sub = "#475569"
        plotly_template = "plotly_white"

    st.markdown(
        f"""
        <style>
            .stApp {{ background-color: {bg}; color: {text}; }}
            div[data-testid="stMetric"] {{
                background-color: {card_bg};
                border: 1px solid {border};
                border-radius: 10px;
                padding: 14px 18px;
            }}
            div[data-testid="stMetricLabel"] {{ color: {sub}; font-weight: 600; }}
            .block-container {{ padding-top: 1.5rem; padding-bottom: 2rem; }}
        </style>
        """,
        unsafe_allow_html=True,
    )
    return plotly_template


def render_global_filters(data: Dict[str, pd.DataFrame]) -> Tuple[Dict[str, pd.DataFrame], Dict[str, Any]]:
    """Render shared Factory, Date Range, and Product filters in the sidebar."""
    st.sidebar.markdown("---")
    st.sidebar.subheader("Global Filters")

    factories = sorted(data["factories"]["factory_id"].unique().tolist())
    selected_factories = st.sidebar.multiselect("Factories", factories, default=factories)

    min_date = data["production"]["production_date"].min().date()
    max_date = data["production"]["production_date"].max().date()
    date_range = st.sidebar.date_input("Production Date Range", value=(min_date, max_date), min_value=min_date, max_value=max_date)

    if isinstance(date_range, tuple) and len(date_range) == 2:
        start_dt, end_dt = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
    else:
        start_dt, end_dt = pd.Timestamp(min_date), pd.Timestamp(max_date)

    products = sorted(data["production"]["product_id"].unique().tolist())
    selected_products = st.sidebar.multiselect("Products", products, default=products)

    # Filter each table consistently
    prod = data["production"]
    prod_filtered = prod[
        prod["factory_id"].isin(selected_factories)
        & prod["product_id"].isin(selected_products)
        & prod["production_date"].between(start_dt, end_dt)
    ].copy()

    valid_prod_ids = set(prod_filtered["production_id"])
    insp = data["quality_inspections"]
    insp_filtered = insp[insp["production_id"].isin(valid_prod_ids)].copy()

    mch = data["machine_performance"]
    mch_filtered = mch[
        mch["factory_id"].isin(selected_factories)
        & mch["maintenance_date"].between(start_dt, end_dt)
    ].copy()

    sup = data["suppliers"]
    sup_filtered = sup[sup["expected_delivery_date"].between(start_dt, end_dt)].copy()

    fac_filtered = data["factories"][data["factories"]["factory_id"].isin(selected_factories)].copy()

    filtered = {
        "factories": fac_filtered,
        "production": prod_filtered,
        "quality_inspections": insp_filtered,
        "machine_performance": mch_filtered,
        "suppliers": sup_filtered,
    }
    meta = {
        "factories": selected_factories,
        "products": selected_products,
        "start_date": start_dt,
        "end_date": end_dt,
    }
    return filtered, meta


def compute_filtered_analytics(filtered: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
    """Compute KPIs, anomalies, and RCA on the active filtered slice."""
    kpis = compute_all_kpis(filtered)
    anomalies = run_anomaly_detection(filtered)
    rca = run_root_cause_analysis(filtered)
    return {"kpis": kpis, "anomalies": anomalies, "rca": rca}
