"""Page 5: Supplier Analytics."""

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

st.title("Supplier Performance Analytics")

sup = filtered["suppliers"]
if sup.empty:
    st.warning("No supplier records match the selected date range.")
    st.stop()

analytics = compute_filtered_analytics(filtered)
s_kpis = analytics["kpis"]["supplier"]
s_sum = s_kpis["summary"]
by_sup = s_kpis["by_supplier"]

c1, c2, c3, c4 = st.columns(4)
c1.metric("On-Time Delivery Rate", f"{s_sum['on_time_delivery_rate_pct']:.2f}%")
c2.metric("Avg Quality Rating", f"{s_sum['avg_supplier_quality_rating']:.2f} / 100")
c3.metric("Total Quantity Shortage", f"{s_sum['total_quantity_shortage']:,}")
c4.metric("Implied Supplier Defect Rate", f"{s_sum['supplier_defect_rate_pct']:.2f}%")

col1, col2 = st.columns(2)
with col1:
    fig_otd = px.bar(
        by_sup,
        x="supplier_id",
        y="on_time_rate_pct",
        color="component_name",
        title="On-Time Delivery Rate (%) by Supplier",
        template=template,
    )
    st.plotly_chart(fig_otd, use_container_width=True)

with col2:
    fig_short = px.bar(
        by_sup,
        x="supplier_id",
        y="quantity_shortage",
        color="avg_quality_rating",
        title="Component Shortages & Quality Rating by Supplier",
        template=template,
    )
    st.plotly_chart(fig_short, use_container_width=True)

st.dataframe(by_sup, use_container_width=True, hide_index=True)

st.download_button(
    "Download Supplier Performance (CSV)",
    data=by_sup.to_csv(index=False).encode("utf-8"),
    file_name="supplier_performance.csv",
    mime="text/csv",
)
