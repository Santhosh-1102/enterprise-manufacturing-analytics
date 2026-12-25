"""Streamlit entry point for the Enterprise Manufacturing Intelligence Platform."""

import streamlit as st

st.set_page_config(
    page_title="Enterprise Manufacturing Intelligence",
    page_icon="🏭",
    layout="wide",
    initial_sidebar_state="expanded",
)

pages = [
    st.Page("pages/01_executive_overview.py", title="Executive Overview", icon="📊", default=True),
    st.Page("pages/02_production_analytics.py", title="Production Analytics", icon="🏭"),
    st.Page("pages/03_quality_analytics.py", title="Quality Analytics", icon="✅"),
    st.Page("pages/04_machine_analytics.py", title="Machine Analytics", icon="⚙️"),
    st.Page("pages/05_supplier_analytics.py", title="Supplier Analytics", icon="🚚"),
    st.Page("pages/06_data_quality_monitoring.py", title="Data Quality Monitoring", icon="🛡️"),
    st.Page("pages/07_root_cause_analysis.py", title="Root Cause Analysis", icon="🔍"),
]

nav = st.navigation(pages)
st.sidebar.title("Manufacturing Intelligence")
st.sidebar.caption("Multinational Electronics Operations")
nav.run()
