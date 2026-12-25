"""Page 7: Root Cause Analysis."""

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

st.title("Evidence-Based Root Cause Investigation")
st.info(
    "Analytical Governance Note: Observed statistical patterns and co-occurring metrics identify "
    "high-probability investigation targets, not proven causation without physical/lot-level verification."
)

if filtered["production"].empty:
    st.warning("No records match the selected filters.")
    st.stop()

analytics = compute_filtered_analytics(filtered)
rca = analytics["rca"]

tab1, tab2, tab3 = st.tabs([
    "Scenario 1: Line Defect Surge",
    "Scenario 2: Factory Efficiency Drop",
    "Scenario 3: Supplier Quality Decline",
])

with tab1:
    s1 = rca["scenario_1_line_defects"]
    st.subheader(s1["scenario"])
    for p in s1["observed_patterns"]:
        st.write(f"- **Observed Pattern:** {p}")
    st.warning(s1["confirmed_root_cause_status"])
    col1, col2 = st.columns(2)
    with col1:
        st.dataframe(s1["by_shift"], use_container_width=True, hide_index=True)
        st.dataframe(s1["machine_telemetry_h1_vs_h2"], use_container_width=True, hide_index=True)
    with col2:
        if not s1["top_defect_types"].empty:
            fig_s1 = px.bar(
                s1["top_defect_types"],
                x="defect_type",
                y="defect_count",
                title="Recurring Defects on Target Line",
                template=template,
            )
            st.plotly_chart(fig_s1, use_container_width=True)

with tab2:
    s2 = rca["scenario_2_factory_efficiency"]
    st.subheader(s2["scenario"])
    for p in s2["observed_patterns"]:
        st.write(f"- **Observed Pattern:** {p}")
    st.warning(s2["confirmed_root_cause_status"])
    st.dataframe(s2["shift_breakdown"], use_container_width=True, hide_index=True)

with tab3:
    s3 = rca["scenario_3_supplier_degradation"]
    st.subheader(s3["scenario"])
    for p in s3["observed_patterns"]:
        st.write(f"- **Observed Pattern:** {p}")
    st.warning(s3["confirmed_root_cause_status"])
    comp_df = s3["h1_vs_h2_comparison"]
    if not comp_df.empty:
        fig_s3 = px.bar(
            comp_df,
            x="supplier_id",
            y="rating_delta_h2_vs_h1",
            color="component_name",
            title="H2 vs H1 Supplier Quality Rating Change",
            template=template,
        )
        st.plotly_chart(fig_s3, use_container_width=True)
    st.dataframe(comp_df, use_container_width=True, hide_index=True)
