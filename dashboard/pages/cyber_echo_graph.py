"""Page 4 — Cyber Echo Graph: Interactive NetworkX relationship graph."""

from __future__ import annotations

import tempfile
from pathlib import Path

import networkx as nx
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from pyvis.network import Network

from database.db import load_events
from modules.correlation.event_graph import build_event_graph, summarize_graph


def render() -> None:
    st.title("Cyber Echo Relationship Graph")
    st.caption(
        "Explore entity-event relationships across Users, Machines, Resources, and Events. "
        "Suspicious correlated sequences are highlighted in red."
    )

    events_df = load_events()
    if events_df.empty:
        st.info("No events in database. Load data and run the pipeline first.")
        return

    c1, c2, c3 = st.columns(3)
    users = ["All"] + sorted(events_df["user_id"].unique().tolist())
    sel_user = c1.selectbox("Filter by User", users)
    scope = c2.selectbox(
        "Graph Scope",
        ["Anomalous & Correlated Sequences Only", "All Events (Latest 120)"],
    )
    seqs = ["All"] + sorted([s for s in events_df["sequence_id"].unique().tolist() if s])
    sel_seq = c3.selectbox("Highlight / Filter Sequence", seqs)

    sub_df = events_df.copy()
    if sel_user != "All":
        sub_df = sub_df[sub_df["user_id"] == sel_user]
    if sel_seq != "All":
        sub_df = sub_df[sub_df["sequence_id"] == sel_seq]
    elif scope == "Anomalous & Correlated Sequences Only":
        sub_df = sub_df[(sub_df["is_anomaly"] == 1) | (sub_df["sequence_id"] != "")]
    else:
        sub_df = sub_df.sort_values("timestamp", ascending=False).head(120)

    if sub_df.empty:
        st.warning("No events match the selected graph filters.")
        return

    G = build_event_graph(sub_df)
    stats = summarize_graph(G)

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Users", stats["user"])
    m2.metric("Machines", stats["machine"])
    m3.metric("Resources", stats["resource"])
    m4.metric("Events", stats["event"])
    m5.metric("Anomalous Events", stats["anomalous_events"])

    # Legend
    st.markdown(
        """
        **Legend:**
        &nbsp; 🔵 **User** &nbsp;|&nbsp; 🟣 **Machine** &nbsp;|&nbsp; 🟢 **Resource** &nbsp;|&nbsp;
        ⚪ **Normal Event** &nbsp;|&nbsp; 🔴 **Anomalous / Sequence Event**
        """,
        unsafe_allow_html=True,
    )

    net = Network(height="540px", width="100%", bgcolor="#0B1120", font_color="#E2E8F0")
    net.barnes_hut(gravity=-3500, central_gravity=0.35, spring_length=130)

    for node_id, data in G.nodes(data=True):
        ntype = data.get("node_type", "event")
        label = data.get("label", node_id)
        if ntype == "user":
            net.add_node(node_id, label=label, color="#38BDF8", shape="dot", size=24, title=f"User: {label}")
        elif ntype == "machine":
            net.add_node(node_id, label=label, color="#A855F7", shape="diamond", size=20, title=f"Machine: {label}")
        elif ntype == "resource":
            net.add_node(node_id, label=label, color="#10B981", shape="square", size=18, title=f"Resource: {label}")
        else:
            is_anom = data.get("is_anomaly", False)
            risk = data.get("risk_score", 0.0)
            seq = data.get("sequence_id", "")
            color = "#EF4444" if (is_anom or seq) else "#64748B"
            title = (
                f"Event: {data.get('event_id')}<br>"
                f"Type: {data.get('event_type')}<br>"
                f"Time: {data.get('timestamp')}<br>"
                f"Risk: {risk:.1f}/100<br>"
                f"Sequence: {seq or 'None'}"
            )
            net.add_node(node_id, label=data.get("event_type", "evt"), color=color, shape="dot", size=14, title=title)

    for u, v, edata in G.edges(data=True):
        rel = edata.get("relation", "")
        color = "#EF4444" if rel == "TEMPORAL_NEXT" else "#334155"
        width = 2.5 if rel == "TEMPORAL_NEXT" else 1.0
        net.add_edge(u, v, title=rel, color=color, width=width)

    with tempfile.NamedTemporaryFile(delete=False, suffix=".html", mode="w", encoding="utf-8") as tmp:
        net.save_graph(tmp.name)
        html_content = Path(tmp.name).read_text(encoding="utf-8")
    Path(tmp.name).unlink(missing_ok=True)

    components.html(html_content, height=560, scrolling=True)

    st.markdown('<div class="section-header">Inspect Node & Connected Events</div>', unsafe_allow_html=True)
    node_options = sorted(G.nodes())
    sel_node = st.selectbox("Select Graph Node", node_options)
    if sel_node:
        node_data = dict(G.nodes[sel_node])
        neighbors = list(G.neighbors(sel_node))
        col_a, col_b = st.columns([1, 2])
        with col_a:
            st.json(node_data)
        with col_b:
            connected_events = [
                dict(G.nodes[n]) for n in neighbors if G.nodes[n].get("node_type") == "event"
            ]
            if connected_events:
                st.dataframe(pd.DataFrame(connected_events), use_container_width=True, hide_index=True)
            else:
                st.write(f"Connected nodes: {', '.join(neighbors)}")
