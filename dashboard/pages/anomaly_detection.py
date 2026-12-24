"""Page 3 — Anomaly Detection: Filterable view of normal vs anomalous events and scores."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.styles import SEVERITY_COLORS
from database.db import load_events


def render() -> None:
    st.title("Anomaly Detection & Scoring")
    st.caption(
        "Inspect Isolation Forest anomaly scores, behavioral deviation rule triggers, and composite risk indicators."
    )

    events_df = load_events()
    if events_df.empty:
        st.info("No events in database. Load data and run the detection pipeline first.")
        return

    # Filters
    with st.expander("Filter Events", expanded=True):
        f1, f2, f3, f4 = st.columns(4)
        users = ["All"] + sorted(events_df["user_id"].unique().tolist())
        machines = ["All"] + sorted(events_df["machine_id"].unique().tolist())
        severities = ["All", "Critical", "High", "Medium", "Low"]

        sel_user = f1.selectbox("User", users)
        sel_machine = f2.selectbox("Machine", machines)
        sel_sev = f3.selectbox("Risk Level", severities)
        sel_class = f4.selectbox("Classification", ["All", "Anomalous Only", "Normal Only"])

        min_date = events_df["timestamp"].min().date()
        max_date = events_df["timestamp"].max().date()
        date_range = st.date_input("Date Range", value=(min_date, max_date), min_value=min_date, max_value=max_date)

    filtered = events_df.copy()
    if sel_user != "All":
        filtered = filtered[filtered["user_id"] == sel_user]
    if sel_machine != "All":
        filtered = filtered[filtered["machine_id"] == sel_machine]
    if sel_sev != "All":
        filtered = filtered[filtered["risk_level"] == sel_sev]
    if sel_class == "Anomalous Only":
        filtered = filtered[filtered["is_anomaly"] == 1]
    elif sel_class == "Normal Only":
        filtered = filtered[filtered["is_anomaly"] == 0]

    if isinstance(date_range, tuple) and len(date_range) == 2:
        start_d, end_d = date_range
        filtered = filtered[
            (filtered["timestamp"].dt.date >= start_d)
            & (filtered["timestamp"].dt.date <= end_d)
        ]

    n_anom = int((filtered["is_anomaly"] == 1).sum())
    n_norm = int((filtered["is_anomaly"] == 0).sum())

    m1, m2, m3 = st.columns(3)
    m1.metric("Filtered Events", len(filtered))
    m2.metric("Classified Normal", n_norm)
    m3.metric("Classified Anomalous", n_anom)

    if not filtered.empty:
        st.markdown('<div class="section-header">ML Anomaly Score vs Behavioral Rule Score</div>', unsafe_allow_html=True)
        fig_scatter = px.scatter(
            filtered,
            x="ml_score",
            y="rule_score",
            color="risk_level",
            size="risk_score",
            size_max=18,
            color_discrete_map=SEVERITY_COLORS,
            hover_data=["event_id", "user_id", "machine_id", "event_type", "resource", "risk_score"],
            labels={"ml_score": "Isolation Forest Score (0-1)", "rule_score": "Behavioral Rule Score (0-1)"},
        )
        fig_scatter.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            height=350,
            margin=dict(l=10, r=10, t=10, b=10),
        )
        st.plotly_chart(fig_scatter, use_container_width=True)

        st.markdown('<div class="section-header">Event Detection Details</div>', unsafe_allow_html=True)
        display_df = filtered.sort_values("risk_score", ascending=False).copy()
        display_df["Reasons"] = display_df["detection_reasons"].apply(
            lambda r: "; ".join(r) if isinstance(r, list) and r else "Normal baseline behavior"
        )
        st.dataframe(
            display_df[
                [
                    "event_id",
                    "timestamp",
                    "user_id",
                    "machine_id",
                    "event_type",
                    "resource",
                    "ml_score",
                    "rule_score",
                    "correlation_score",
                    "risk_score",
                    "risk_level",
                    "sequence_id",
                    "Reasons",
                ]
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.warning("No events match the selected filters.")
