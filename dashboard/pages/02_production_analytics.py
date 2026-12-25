"""Page 2: Production Analytics."""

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

st.title("Production Analytics")

if filtered["production"].empty:
    st.warning("No production records match the selected filters.")
    st.stop()

analytics = compute_filtered_analytics(filtered)
prod_kpis = analytics["kpis"]["production"]
summary = prod_kpis["summary"]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Produced", f"{summary['total_units_produced']:,}")
c2.metric("Total Passed", f"{summary['total_units_passed']:,}")
c3.metric("Avg Daily Volume", f"{summary['avg_daily_volume']:,.1f}")
c4.metric("Target Achievement", f"{summary['target_achievement_pct']:.2f}%")

daily_df = prod_kpis["daily_volume"]
fig_daily = px.line(
    daily_df,
    x="production_date",
    y="units_produced",
    title="Daily Production Volume Trend",
    template=template,
)
st.plotly_chart(fig_daily, use_container_width=True)

col1, col2 = st.columns(2)
with col1:
    monthly = prod_kpis["monthly_trends"]
    fig_month = px.bar(
        monthly,
        x="month",
        y="units_produced",
        color="yield_pct",
        title="Monthly Production Volume & Yield (%)",
        template=template,
    )
    st.plotly_chart(fig_month, use_container_width=True)

with col2:
    line_df = (
        filtered["production"]
        .groupby(["factory_id", "production_line"], as_index=False)
        .agg(units_produced=("units_produced", "sum"), units_failed=("units_failed", "sum"))
    )
    line_df["yield_pct"] = ((line_df["units_produced"] - line_df["units_failed"]) / line_df["units_produced"] * 100).round(2)
    fig_line = px.bar(
        line_df,
        x="production_line",
        y="yield_pct",
        color="factory_id",
        barmode="group",
        title="Production Line Yield (%) Comparison",
        template=template,
    )
    fig_line.update_layout(yaxis_range=[90, 100])
    st.plotly_chart(fig_line, use_container_width=True)

st.download_button(
    "Download Monthly Production Trends (CSV)",
    data=prod_kpis["monthly_trends"].to_csv(index=False).encode("utf-8"),
    file_name="monthly_production_trends.csv",
    mime="text/csv",
)
