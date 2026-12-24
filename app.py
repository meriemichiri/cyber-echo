"""CYBER ECHO — Main Streamlit Application Entrypoint."""

from __future__ import annotations

import streamlit as st

from config.settings import DEFAULT_MODEL_PATH
from dashboard.pages import (
    alerts_investigation,
    anomaly_detection,
    behavioral_memory,
    cyber_echo_graph,
    data_management,
    overview,
)
from dashboard.styles import apply_soc_styles
from database.db import init_db, load_alerts, load_events
from modules.pipeline import CyberEchoPipeline

st.set_page_config(
    page_title="CYBER ECHO | Behavioral Memory SOC",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_db()
apply_soc_styles()

PAGES = {
    "Overview": overview.render,
    "Behavioral Memory": behavioral_memory.render,
    "Anomaly Detection": anomaly_detection.render,
    "Cyber Echo Graph": cyber_echo_graph.render,
    "Alerts & Investigation": alerts_investigation.render,
    "Data Management": data_management.render,
}

with st.sidebar:
    st.markdown("## 🛡️ CYBER ECHO")
    st.caption("AI Behavioral Memory & Event Correlation Platform")
    st.divider()

    selected_page = st.radio("Navigation", list(PAGES.keys()), label_visibility="collapsed")

    st.divider()
    events_df = load_events()
    alerts = load_alerts()
    active_alerts = sum(1 for a in alerts if a["status"] in ("New", "Under investigation"))

    st.markdown("**System Telemetry**")
    st.write(f"Events in DB: **{len(events_df):,}**")
    st.write(f"Active Alerts: **{active_alerts}**")
    st.write(f"ML Model: **{'Ready' if DEFAULT_MODEL_PATH.exists() else 'Not trained'}**")

    st.divider()
    if st.button("⚡ Load Demo & Run Pipeline", use_container_width=True):
        with st.spinner("Running CYBER ECHO demo pipeline..."):
            pipeline = CyberEchoPipeline()
            pipeline.run_demo()
        st.success("Demo pipeline completed!")
        st.rerun()

PAGES[selected_page]()
