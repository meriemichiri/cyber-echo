"""Page 2 — Behavioral Memory: Inspect learned user profiles and historical patterns."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from database.db import load_all_profiles, load_events


def render() -> None:
    st.title("Behavioral Memory Engine")
    st.caption(
        "Inspect learned user baselines: usual login/activity hours, preferred machines, frequently accessed resources, and historical volume."
    )

    raw_profiles = load_all_profiles()
    user_profiles = {k: v for k, v in raw_profiles.items() if k != "__global_fallback__"}

    if not user_profiles:
        st.info("No behavioral profiles learned yet. Load data and run the pipeline first.")
        return

    # Summary table of all monitored users
    summary_rows = []
    for uid, prof in user_profiles.items():
        top_mach = sorted(prof.get("machine_frequencies", {}).items(), key=lambda x: x[1], reverse=True)
        top_res = sorted(prof.get("resource_frequencies", {}).items(), key=lambda x: x[1], reverse=True)
        summary_rows.append(
            {
                "User ID": uid,
                "Baseline Events": prof.get("event_count", 0),
                "Distinct Days": prof.get("distinct_days", 0),
                "Mature Profile": "Yes" if prof.get("is_mature") else "Learning",
                "Frozen": "Yes" if prof.get("baseline_frozen") else "No",
                "Avg Daily Events": round(prof.get("daily_volume_mean", 0.0), 1),
                "Primary Machine": top_mach[0][0] if top_mach else "-",
                "Top Resource": top_res[0][0] if top_res else "-",
            }
        )

    st.markdown('<div class="section-header">Monitored User Profiles</div>', unsafe_allow_html=True)
    st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)

    st.divider()
    selected_user = st.selectbox("Select User to Inspect Behavioral Memory", sorted(user_profiles.keys()))
    prof = user_profiles[selected_user]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Learned Events", prof.get("event_count", 0))
    c2.metric("Distinct Baseline Days", prof.get("distinct_days", 0))
    c3.metric("Avg Daily Volume", f"{prof.get('daily_volume_mean', 0.0):.1f}")
    c4.metric(
        "Profile Status",
        "Mature (Frozen)" if prof.get("baseline_frozen") else ("Mature" if prof.get("is_mature") else "Learning"),
    )

    col1, col2 = st.columns(2)
    with col1:
        st.markdown('<div class="section-header">Usual Activity & Login Hours</div>', unsafe_allow_html=True)
        hour_dist = prof.get("hour_distribution", {})
        hours_df = pd.DataFrame(
            [{"Hour": h, "Probability": hour_dist.get(str(h), 0.0)} for h in range(24)]
        )
        fig_hr = px.bar(
            hours_df,
            x="Hour",
            y="Probability",
            color_discrete_sequence=["#38BDF8"],
            labels={"Hour": "Hour of Day (0-23)", "Probability": "Historical Frequency"},
        )
        fig_hr.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            height=300,
            margin=dict(l=10, r=10, t=10, b=10),
        )
        st.plotly_chart(fig_hr, use_container_width=True)

    with col2:
        st.markdown('<div class="section-header">Frequently Accessed Resources</div>', unsafe_allow_html=True)
        res_dist = prof.get("resource_frequencies", {})
        if res_dist:
            res_df = (
                pd.DataFrame(list(res_dist.items()), columns=["Resource", "Frequency"])
                .sort_values("Frequency", ascending=True)
                .tail(10)
            )
            fig_res = px.bar(
                res_df,
                x="Frequency",
                y="Resource",
                orientation="h",
                color_discrete_sequence=["#10B981"],
            )
            fig_res.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                height=300,
                margin=dict(l=10, r=10, t=10, b=10),
            )
            st.plotly_chart(fig_res, use_container_width=True)
        else:
            st.info("No resource frequency data recorded.")

    col3, col4 = st.columns(2)
    with col3:
        st.markdown('<div class="section-header">Typical Machines</div>', unsafe_allow_html=True)
        mach_df = pd.DataFrame(
            list(prof.get("machine_frequencies", {}).items()),
            columns=["Machine ID", "Historical Share"],
        ).sort_values("Historical Share", ascending=False)
        st.dataframe(mach_df, use_container_width=True, hide_index=True)

    with col4:
        st.markdown('<div class="section-header">Common Event Types</div>', unsafe_allow_html=True)
        evt_df = pd.DataFrame(
            list(prof.get("event_type_frequencies", {}).items()),
            columns=["Event Type", "Historical Share"],
        ).sort_values("Historical Share", ascending=False)
        st.dataframe(evt_df, use_container_width=True, hide_index=True)

    st.markdown('<div class="section-header">Recent Event History for User</div>', unsafe_allow_html=True)
    user_events = load_events(user_id=selected_user)
    if not user_events.empty:
        st.dataframe(
            user_events[
                ["timestamp", "machine_id", "event_type", "resource", "action", "risk_score", "risk_level", "is_anomaly"]
            ].sort_values("timestamp", ascending=False).head(30),
            use_container_width=True,
            hide_index=True,
        )
