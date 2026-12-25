"""Page 4: Machine Analytics."""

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

st.title("Machine Performance & Anomaly Analytics")

mch = filtered["machine_performance"]
if mch.empty:
    st.warning("No machine telemetry records match the selected filters.")
    st.stop()

analytics = compute_filtered_analytics(filtered)
m_kpis = analytics["kpis"]["machine"]
m_sum = m_kpis["summary"]
m_anom = analytics["anomalies"]["machine_anomalies"]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Machine Availability", f"{m_sum['machine_availability_pct']:.2f}%")
c2.metric("Total Downtime (hr)", f"{m_sum['total_downtime_hours']:,.1f}")
c3.metric("Avg Operating Hours", f"{m_sum['avg_operating_hours']:.2f}")
c4.metric("Statistical Anomalies", f"{len(m_anom):,}")

col1, col2 = st.columns(2)
with col1:
    fig_down = px.bar(
        m_kpis["by_factory"],
        x="factory_id",
        y="total_downtime_hours",
        color="availability_pct",
        title="Total Downtime (hr) & Availability by Factory",
        template=template,
    )
    st.plotly_chart(fig_down, use_container_width=True)

with col2:
    mch_monthly = mch.copy()
    mch_monthly["month"] = mch_monthly["maintenance_date"].dt.to_period("M").astype(str)
    temp_trend = (
        mch_monthly.groupby(["month", "factory_id"], as_index=False)["temperature"]
        .mean()
        .round(2)
    )
    fig_temp = px.line(
        temp_trend,
        x="month",
        y="temperature",
        color="factory_id",
        title="Monthly Average Machine Temperature (C)",
        template=template,
    )
    st.plotly_chart(fig_temp, use_container_width=True)

st.subheader("Detected Statistical Machine Anomalies (Z-Score / IQR / Std-Dev)")
if not m_anom.empty:
    st.dataframe(
        m_anom[["machine_id", "factory_id", "maintenance_date", "temperature", "vibration_level", "downtime_hours", "anomaly_reason"]].head(100),
        use_container_width=True,
        hide_index=True,
    )
    st.download_button(
        "Download Machine Anomalies (CSV)",
        data=m_anom.to_csv(index=False).encode("utf-8"),
        file_name="machine_anomalies.csv",
        mime="text/csv",
    )
else:
    st.info("No machine anomalies detected in the selected slice.")
