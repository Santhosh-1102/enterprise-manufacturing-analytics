"""Page 3: Quality Analytics."""

import plotly.express as px
import streamlit as st

from dashboard.utils import (
    apply_enterprise_theme,
    compute_filtered_analytics,
    load_platform_data,
    render_global_filters,
)

template = apply_enterprise_theme()
data = load_platform_data()
filtered, _ = render_global_filters(data)

st.title("Quality Analytics")

if filtered["production"].empty:
    st.warning("No records match the selected filters.")
    st.stop()

analytics = compute_filtered_analytics(filtered)
qual = analytics["kpis"]["quality"]
q_sum = qual["summary"]

c1, c2, c3, c4 = st.columns(4)
c1.metric("First Pass Yield", f"{q_sum['first_pass_yield_pct']:.2f}%")
c2.metric("Defect Rate", f"{q_sum['defect_rate_pct']:.2f}%")
c3.metric("Rejection Rate", f"{q_sum['rejection_rate_pct']:.2f}%")
c4.metric("Failed Inspections", f"{q_sum['failed_inspections']:,}")

col1, col2 = st.columns(2)
with col1:
    fig_cat = px.bar(
        qual["defects_by_category"],
        x="defect_type",
        y="total_defects",
        color="defect_type",
        title="Defects by Category",
        template=template,
    )
    st.plotly_chart(fig_cat, use_container_width=True)

with col2:
    fig_fac = px.bar(
        qual["defects_by_factory"],
        x="factory_id",
        y="defect_rate_pct",
        color="defect_rate_pct",
        title="Factory-Wise Defect Rate (%)",
        template=template,
    )
    st.plotly_chart(fig_fac, use_container_width=True)

insp = filtered["quality_inspections"].copy()
if not insp.empty:
    insp["month"] = insp["inspection_date"].dt.to_period("M").astype(str)
    rej_trend = (
        insp.groupby(["month", "inspection_status"], as_index=False)["inspection_id"]
        .count()
        .rename(columns={"inspection_id": "count"})
    )
    fig_rej = px.line(
        rej_trend,
        x="month",
        y="count",
        color="inspection_status",
        title="Monthly Inspection Outcome & Rejection Trends",
        template=template,
    )
    st.plotly_chart(fig_rej, use_container_width=True)

st.download_button(
    "Download Line Defect Breakdown (CSV)",
    data=qual["defects_by_line"].to_csv(index=False).encode("utf-8"),
    file_name="defects_by_line.csv",
    mime="text/csv",
)
