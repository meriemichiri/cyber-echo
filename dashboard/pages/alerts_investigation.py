"""Page 5 — Alerts & Investigation: Triage alerts, inspect evidence, and update statuses."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from config.settings import ALERT_STATUSES
from dashboard.styles import severity_badge_html
from modules.alerts.alert_manager import AlertManager


def render() -> None:
    st.title("Alerts & Security Investigation")
    st.caption(
        "Review explainable security alerts, inspect supporting event chains, and update investigation statuses."
    )

    manager = AlertManager()
    all_alerts = manager.list_alerts()

    if not all_alerts:
        st.info("No alerts currently stored. Run the detection pipeline from Data Management or the sidebar.")
        return

    f1, f2 = st.columns(2)
    sel_status = f1.selectbox("Filter by Status", ["All"] + ALERT_STATUSES)
    sel_sev = f2.selectbox("Filter by Severity", ["All", "Critical", "High", "Medium", "Low"])

    alerts = manager.list_alerts(
        status=None if sel_status == "All" else sel_status,
        severity=None if sel_sev == "All" else sel_sev,
    )

    if not alerts:
        st.warning("No alerts match the selected filters.")
        return

    summary_df = pd.DataFrame(
        [
            {
                "Alert ID": a["alert_id"],
                "Severity": a["severity"],
                "Risk Score": a["risk_score"],
                "User": a["user_id"],
                "Timestamp": a["event_timestamp"],
                "Status": a["status"],
                "Title": a["title"],
            }
            for a in alerts
        ]
    )
    st.dataframe(summary_df, use_container_width=True, hide_index=True)

    st.divider()
    alert_labels = {f"{a['alert_id']} | [{a['severity']}] {a['title']}": a["alert_id"] for a in alerts}
    chosen_label = st.selectbox("Select Alert to Investigate", list(alert_labels.keys()))
    alert = manager.get_alert(alert_labels[chosen_label])

    if not alert:
        return

    badge = severity_badge_html(alert["severity"])
    st.markdown(
        f"""
        <div class="soc-card">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <div>{badge} &nbsp; <strong style="font-size:1.1rem;">{alert['title']}</strong></div>
                <div style="color:#94A3B8;">Risk Indicator: <strong>{alert['risk_score']:.1f} / 100</strong></div>
            </div>
            <p style="margin-top:10px; color:#E2E8F0;">{alert['explanation']}</p>
            <div style="color:#94A3B8; font-size:0.85rem;">
                Alert ID: <code>{alert['alert_id']}</code> | User: <strong>{alert['user_id']}</strong> |
                Machine(s): <strong>{alert['machine_id']}</strong> | Sequence: <strong>{alert['sequence_id'] or 'Standalone'}</strong>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c_left, c_right = st.columns(2)
    with c_left:
        st.markdown('<div class="section-header">Detection Reasons & Evidence</div>', unsafe_allow_html=True)
        for reason in alert.get("detection_reasons", []):
            st.markdown(f"- {reason}")

    with c_right:
        st.markdown('<div class="section-header">Recommended Next Steps</div>', unsafe_allow_html=True)
        for rec in alert.get("recommendations", []):
            st.markdown(f"- {rec}")

    st.markdown('<div class="section-header">Supporting Events</div>', unsafe_allow_html=True)
    supp = alert.get("supporting_events", [])
    if supp:
        st.dataframe(pd.DataFrame(supp), use_container_width=True, hide_index=True)

    st.markdown('<div class="section-header">Update Investigation Status</div>', unsafe_allow_html=True)
    with st.form(key=f"status_form_{alert['alert_id']}"):
        current_idx = ALERT_STATUSES.index(alert["status"]) if alert["status"] in ALERT_STATUSES else 0
        new_status = st.selectbox("Investigation Status", ALERT_STATUSES, index=current_idx)
        notes = st.text_area("Analyst Notes", value=alert.get("analyst_notes", ""))
        submitted = st.form_submit_button("Save Status Update", type="primary")
        if submitted:
            ok = manager.update_status(alert["alert_id"], new_status, notes=notes)
            if ok:
                st.success(f"Alert {alert['alert_id']} updated to '{new_status}'.")
                st.rerun()
            else:
                st.error("Failed to update alert status.")

    history = manager.get_history(alert["alert_id"])
    if history:
        with st.expander("Investigation Audit History"):
            st.dataframe(pd.DataFrame(history), use_container_width=True, hide_index=True)
