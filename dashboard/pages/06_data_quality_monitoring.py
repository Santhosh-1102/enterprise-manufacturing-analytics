"""Page 6: Data Quality Monitoring."""

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.utils import apply_enterprise_theme, load_quality_reports

template = apply_enterprise_theme()
reports = load_quality_reports()

st.title("Data Quality Monitoring & Audit History")

raw_rep = reports.get("raw", {})
proc_rep = reports.get("processed", {})
hist_df = reports.get("history", pd.DataFrame())

if not raw_rep:
    st.warning("No audit report found. Run `python -m src.data_processing.cleaner` first.")
    st.stop()

raw_sum = raw_rep.get("summary", {})
proc_sum = proc_rep.get("summary", {})

c1, c2, c3, c4 = st.columns(4)
c1.metric("Raw Total Records", f"{raw_sum.get('total_records', 0):,}")
c2.metric("Raw Invalid Records", f"{raw_sum.get('invalid_records', 0):,}")
c3.metric("Raw Data Quality Score", f"{raw_sum.get('data_quality_score', 0.0):.2f}%")
c4.metric("Post-Cleaning Score", f"{proc_sum.get('data_quality_score', 0.0):.2f}%")

# Dataset-level breakdown
ds_rows = []
for ds_name, info in raw_rep.get("datasets", {}).items():
    ds_rows.append(
        {
            "dataset": ds_name,
            "total_records": info["total_records"],
            "valid_records": info["valid_records"],
            "invalid_records": info["invalid_records"],
            "data_quality_score": info["data_quality_score"],
            **info.get("checks", {}),
        }
    )

ds_df = pd.DataFrame(ds_rows).fillna(0)
fig_dq = px.bar(
    ds_df,
    x="dataset",
    y="data_quality_score",
    color="invalid_records",
    text="data_quality_score",
    title="Raw Data Quality Score (%) by Dataset",
    template=template,
)
fig_dq.update_layout(yaxis_range=[85, 101])
st.plotly_chart(fig_dq, use_container_width=True)

st.subheader("Detailed Validation Issue Breakdown (Raw Layer)")
st.dataframe(ds_df, use_container_width=True, hide_index=True)

if not hist_df.empty:
    st.subheader("Validation Run History")
    st.dataframe(hist_df, use_container_width=True, hide_index=True)
    st.download_button(
        "Download Validation History (CSV)",
        data=hist_df.to_csv(index=False).encode("utf-8"),
        file_name="validation_history.csv",
        mime="text/csv",
    )
