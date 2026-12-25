"""Page 1: Executive Overview."""

import plotly.express as px
import streamlit as st

from dashboard.utils import (
    apply_enterprise_theme,
    compute_filtered_analytics,
    load_platform_data,
    load_quality_reports,
    render_global_filters,
)

template = apply_enterprise_theme()
data = load_platform_data()
filtered, _ = render_global_filters(data)

st.title("Executive Manufacturing Overview")
st.caption("Enterprise performance snapshot across production, quality, data integrity, and plant capacity.")

if filtered["production"].empty:
    st.warning("No production records match the selected filters.")
    st.stop()

analytics = compute_filtered_analytics(filtered)
kpis = analytics["kpis"]
dq_reports = load_quality_reports()
raw_dq_score = dq_reports.get("raw", {}).get("summary", {}).get("data_quality_score", 0.0)

prod_sum = kpis["production"]["summary"]
qual_sum = kpis["quality"]["summary"]
mch_sum = kpis["machine"]["summary"]

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Total Units Produced", f"{prod_sum['total_units_produced']:,}")
c2.metric("Production Efficiency", f"{prod_sum['production_efficiency_pct']:.2f}%")
c3.metric("First Pass Yield", f"{qual_sum['first_pass_yield_pct']:.2f}%")
c4.metric("Defect Rate", f"{qual_sum['defect_rate_pct']:.2f}%")
c5.metric("Raw Data Quality Score", f"{raw_dq_score:.2f}%")

st.subheader("Factory Performance Scorecard")
fac_df = kpis["factory_performance"]
col_left, col_right = st.columns(2)

with col_left:
    fig_yield = px.bar(
        fac_df,
        x="factory_id",
        y="first_pass_yield_pct",
        color="region",
        text="first_pass_yield_pct",
        title="First Pass Yield (%) by Factory",
        template=template,
    )
    fig_yield.update_layout(yaxis_range=[90, 100])
    st.plotly_chart(fig_yield, use_container_width=True)

with col_right:
    fig_cap = px.bar(
        fac_df,
        x="factory_id",
        y="capacity_utilization_pct",
        color="region",
        text="capacity_utilization_pct",
        title="Daily Capacity Utilization (%) by Factory",
        template=template,
    )
    st.plotly_chart(fig_cap, use_container_width=True)

st.dataframe(fac_df, use_container_width=True, hide_index=True)

csv_bytes = fac_df.to_csv(index=False).encode("utf-8")
st.download_button(
    "Download Executive Factory Scorecard (CSV)",
    data=csv_bytes,
    file_name="executive_factory_scorecard.csv",
    mime="text/csv",
)
