"""Page 1 — Overview: SOC summary metrics, activity timeline, and alert distribution."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.styles import SEVERITY_COLORS, severity_badge_html
from database.db import load_alerts, load_all_profiles, load_events


def render() -> None:
    st.title("CYBER ECHO — Security Operations Overview")
    st.caption(
        "Behavioral Memory & Event Correlation Platform — anomalies are surfaced as indicators for analyst investigation."
    )

    events_df = load_events()
    profiles = load_all_profiles()
    alerts = load_alerts()

    if events_df.empty:
        st.info(
            "No security events in the database yet. Use **Load Demo Dataset & Run Pipeline** in the sidebar "
            "or navigate to **Data Management** to import CSV/JSON logs."
        )
        return

    monitored_users = events_df["user_id"].nunique()
    monitored_machines = events_df["machine_id"].nunique()
    anomalies_count = int(events_df["is_anomaly"].sum())
    active_alerts = [a for a in alerts if a["status"] in ("New", "Under investigation")]
    high_crit_alerts = [a for a in active_alerts if a["severity"] in ("High", "Critical")]

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Events Processed", f"{len(events_df):,}")
    c2.metric("Monitored Users", f"{monitored_users}")
    c3.metric("Monitored Machines", f"{monitored_machines}")
    c4.metric("Anomalies Detected", f"{anomalies_count}")
    c5.metric("Active Alerts", f"{len(active_alerts)}")
    c6.metric("High / Critical", f"{len(high_crit_alerts)}")

    st.divider()

    col_left, col_right = st.columns([2, 1])

    with col_left:
        st.markdown('<div class="section-header">Event Activity & Anomalies Over Time</div>', unsafe_allow_html=True)
        ts_df = events_df.copy()
        ts_df["hour_bucket"] = pd.to_datetime(ts_df["timestamp"]).dt.floor("h")
        ts_df["Category"] = ts_df["is_anomaly"].map({0: "Normal", 1: "Anomalous"})
        agg = ts_df.groupby(["hour_bucket", "Category"]).size().reset_index(name="count")
        fig_time = px.bar(
            agg,
            x="hour_bucket",
            y="count",
            color="Category",
            color_discrete_map={"Normal": "#38BDF8", "Anomalous": "#EF4444"},
            barmode="stack",
            labels={"hour_bucket": "Time (Hourly)", "count": "Events"},
        )
        fig_time.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            height=340,
            margin=dict(l=10, r=10, t=10, b=10),
        )
        st.plotly_chart(fig_time, use_container_width=True)

    with col_right:
        st.markdown('<div class="section-header">Alert Severity Distribution</div>', unsafe_allow_html=True)
        if alerts:
            alert_df = pd.DataFrame(alerts)
            sev_counts = alert_df["severity"].value_counts().reset_index()
            sev_counts.columns = ["severity", "count"]
            fig_sev = px.pie(
                sev_counts,
                names="severity",
                values="count",
                color="severity",
                color_discrete_map=SEVERITY_COLORS,
                hole=0.48,
            )
            fig_sev.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                height=340,
                margin=dict(l=10, r=10, t=10, b=10),
            )
            st.plotly_chart(fig_sev, use_container_width=True)
        else:
            st.info("No alerts generated yet.")

    st.markdown('<div class="section-header">Recent Suspicious Activity & Alerts</div>', unsafe_allow_html=True)
    if alerts:
        for alert in alerts[:5]:
            badge = severity_badge_html(alert["severity"])
            st.markdown(
                f"""
                <div class="soc-card">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <div>{badge} &nbsp; <strong>{alert['title']}</strong></div>
                        <div style="color:#94A3B8; font-size:0.85rem;">
                            Risk: <strong>{alert['risk_score']:.1f}/100</strong> | Status: <strong>{alert['status']}</strong> | {alert['event_timestamp']}
                        </div>
                    </div>
                    <p style="margin-top:8px; margin-bottom:0; color:#CBD5E1; font-size:0.92rem;">
                        {alert['explanation']}
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        anom_df = events_df[events_df["is_anomaly"] == 1].sort_values("risk_score", ascending=False)
        if anom_df.empty:
            st.success("No suspicious activity detected in the current dataset.")
        else:
            st.dataframe(
                anom_df[["timestamp", "user_id", "machine_id", "event_type", "resource", "risk_score", "risk_level"]].head(10),
                use_container_width=True,
                hide_index=True,
            )
