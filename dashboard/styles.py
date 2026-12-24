"""SOC-inspired styling and UI helper components for CYBER ECHO."""

from __future__ import annotations

import streamlit as st

SEVERITY_COLORS = {
    "Critical": "#EF4444",
    "High": "#F97316",
    "Medium": "#F59E0B",
    "Low": "#38BDF8",
}

STATUS_COLORS = {
    "New": "#EF4444",
    "Under investigation": "#F59E0B",
    "Resolved": "#10B981",
    "False positive": "#64748B",
}


def apply_soc_styles() -> None:
    """Inject clean SOC dashboard CSS."""
    st.markdown(
        """
        <style>
        .main .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2rem;
            max-width: 1400px;
        }
        div[data-testid="stMetric"] {
            background-color: #111827;
            border: 1px solid #1F2937;
            border-radius: 10px;
            padding: 14px 18px;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.25);
        }
        div[data-testid="stMetric"] label {
            color: #94A3B8 !important;
            font-size: 0.85rem !important;
            font-weight: 600 !important;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }
        div[data-testid="stMetric"] div[data-testid="stMetricValue"] {
            color: #F8FAFC !important;
            font-size: 1.75rem !important;
            font-weight: 700 !important;
        }
        .soc-card {
            background-color: #111827;
            border: 1px solid #1F2937;
            border-radius: 10px;
            padding: 16px 20px;
            margin-bottom: 12px;
        }
        .severity-badge {
            display: inline-block;
            padding: 2px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 0.03em;
            color: #0B1120;
        }
        .section-header {
            font-size: 1.15rem;
            font-weight: 700;
            color: #E2E8F0;
            margin-top: 0.5rem;
            margin-bottom: 0.75rem;
            border-left: 3px solid #38BDF8;
            padding-left: 10px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def severity_badge_html(severity: str) -> str:
    color = SEVERITY_COLORS.get(severity, "#94A3B8")
    return (
        f'<span class="severity-badge" style="background-color: {color};">'
        f"{severity.upper()}</span>"
    )
