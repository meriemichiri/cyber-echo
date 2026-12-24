"""Page 6 — Data Management: Upload CSV/JSON, validate, load demo data, and run pipeline."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from config.settings import DEFAULT_MODEL_PATH, ML_CONFIG
from database.db import clear_all_data, get_pipeline_runs, load_events
from modules.ingestion.loader import ingest_events
from modules.ingestion.validator import validate_upload_file
from modules.pipeline import CyberEchoPipeline


def render() -> None:
    st.title("Data Management & Pipeline Control")
    st.caption(
        "Import CSV or JSON security logs, validate schemas, load the reproducible demo scenario, and run the ML pipeline."
    )

    # Section 1: One-click Demo & Pipeline Controls
    st.markdown('<div class="section-header">One-Click Demonstration Scenario</div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1.2, 1.2, 1])
    contamination = c1.slider(
        "Isolation Forest Contamination",
        min_value=0.01,
        max_value=0.20,
        value=float(ML_CONFIG["contamination"]),
        step=0.01,
    )
    freeze_baseline = c2.checkbox("Freeze Behavioral Baseline During Evaluation", value=True)
    with c3:
        st.write("")
        if st.button("Load Demo & Run Pipeline", type="primary", use_container_width=True):
            with st.spinner("Generating synthetic data, learning baselines, training Isolation Forest, and correlating events..."):
                pipeline = CyberEchoPipeline()
                res = pipeline.run_demo(
                    contamination=contamination, freeze_baseline=freeze_baseline
                )
            st.success(
                f"Demo complete: {len(res.events_df)} events processed, "
                f"{res.anomalies_detected} anomalies detected, {len(res.alerts)} alerts generated."
            )
            st.rerun()

    st.divider()

    # Section 2: Upload CSV / JSON
    st.markdown('<div class="section-header">Import Custom CSV or JSON Security Logs</div>', unsafe_allow_html=True)
    uploaded = st.file_uploader("Choose a CSV or JSON event log file", type=["csv", "json"])
    if uploaded is not None:
        file_check = validate_upload_file(uploaded.name, uploaded.size)
        if not file_check.is_valid:
            for err in file_check.errors:
                st.error(err)
        else:
            ext = Path(uploaded.name).suffix.lower().lstrip(".")
            raw_bytes = uploaded.getvalue()
            clean_df, val_res, warnings, adapter_res = ingest_events(raw_bytes, file_format=ext)

            if adapter_res.applied:
                st.info(f"Applied public dataset adapter: **{adapter_res.dataset_name}**")
            for w in warnings:
                st.warning(w)

            if not val_res.is_valid:
                st.error("Dataset validation failed:")
                for err in val_res.errors:
                    st.error(f"- {err}")
            else:
                st.success(
                    f"Validated {val_res.valid_row_count}/{val_res.row_count} rows. Preview below:"
                )
                st.dataframe(clean_df.head(20), use_container_width=True, hide_index=True)

                mode_choice = st.radio(
                    "Pipeline Action for Imported Data",
                    [
                        "Learn baseline + Train model + Evaluate all events",
                        "Evaluate against existing learned profiles & trained model",
                    ],
                )
                if st.button("Run Detection Pipeline on Uploaded Data", type="primary"):
                    pipeline = CyberEchoPipeline()
                    with st.spinner("Running CYBER ECHO pipeline..."):
                        if mode_choice.startswith("Learn"):
                            split_idx = max(10, int(len(clean_df) * 0.7))
                            baseline_df = clean_df.iloc[:split_idx].copy()
                            pipeline.learn_baseline(baseline_df, freeze_baseline=freeze_baseline)
                            detector = pipeline.train_model(
                                baseline_df, contamination=contamination, save_model=True
                            )
                            res = pipeline.evaluate_events(
                                clean_df, detector=detector, persist=True, mode="uploaded_full"
                            )
                        else:
                            res = pipeline.evaluate_events(
                                clean_df, persist=True, mode="uploaded_eval"
                            )
                    st.success(
                        f"Processed {len(res.events_df)} events, detected {res.anomalies_detected} anomalies, "
                        f"generated {len(res.alerts)} alerts."
                    )
                    st.rerun()

    st.divider()

    # Section 3: Database Reset with Confirmation
    st.markdown('<div class="section-header">Database & Model Status</div>', unsafe_allow_html=True)
    existing_events = load_events()
    d1, d2 = st.columns(2)
    d1.write(f"**Stored Events:** {len(existing_events)}")
    d1.write(f"**Trained Model Present:** {'Yes' if DEFAULT_MODEL_PATH.exists() else 'No'} (`{DEFAULT_MODEL_PATH.name}`)")

    with d2:
        confirm_clear = st.checkbox("I confirm I want to delete all stored events, profiles, and alerts")
        if st.button("Clear Database", disabled=not confirm_clear):
            clear_all_data()
            st.success("Database cleared.")
            st.rerun()

    runs = get_pipeline_runs()
    if runs:
        st.markdown('<div class="section-header">Recent Pipeline Runs</div>', unsafe_allow_html=True)
        st.dataframe(pd.DataFrame(runs), use_container_width=True, hide_index=True)
