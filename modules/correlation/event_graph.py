"""NetworkX relationship graph construction for CYBER ECHO."""

from __future__ import annotations

from typing import Any, Dict

import networkx as nx
import pandas as pd


def build_event_graph(
    events_df: pd.DataFrame,
    temporal_window_minutes: int = 120,
) -> nx.Graph:
    """
    Construct a heterogeneous NetworkX graph linking Users, Machines, Resources, and Events.

    Node IDs use prefixes: 'user:<id>', 'machine:<id>', 'resource:<id>', 'event:<id>'.
    """
    G = nx.Graph()
    if events_df.empty:
        return G

    df = events_df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").reset_index(drop=True)

    prev_event_by_user: Dict[str, tuple[str, pd.Timestamp]] = {}
    window_delta = pd.Timedelta(minutes=temporal_window_minutes)

    for _, row in df.iterrows():
        eid = str(row["event_id"])
        uid = str(row["user_id"])
        mid = str(row.get("machine_id", "unknown_machine"))
        res = str(row.get("resource", "unspecified"))
        etype = str(row.get("event_type", "resource_access"))
        ts = row["timestamp"]
        risk = float(row.get("risk_score", 0.0))
        is_anom = bool(row.get("is_anomaly", 0))
        seq_id = str(row.get("sequence_id", ""))

        u_node = f"user:{uid}"
        m_node = f"machine:{mid}"
        r_node = f"resource:{res}"
        e_node = f"event:{eid}"

        if not G.has_node(u_node):
            G.add_node(u_node, node_type="user", label=uid)
        if not G.has_node(m_node):
            G.add_node(m_node, node_type="machine", label=mid)
        if not G.has_node(r_node):
            G.add_node(r_node, node_type="resource", label=res)

        G.add_node(
            e_node,
            node_type="event",
            label=f"{etype} ({eid})",
            event_id=eid,
            user_id=uid,
            machine_id=mid,
            resource=res,
            event_type=etype,
            timestamp=ts.strftime("%Y-%m-%d %H:%M:%S"),
            risk_score=risk,
            is_anomaly=is_anom,
            sequence_id=seq_id,
        )

        G.add_edge(u_node, e_node, relation="PERFORMED_BY")
        G.add_edge(e_node, m_node, relation="EXECUTED_ON")
        G.add_edge(e_node, r_node, relation="TARGETED")

        if uid in prev_event_by_user:
            prev_e_node, prev_ts = prev_event_by_user[uid]
            if (ts - prev_ts) <= window_delta:
                G.add_edge(prev_e_node, e_node, relation="TEMPORAL_NEXT")
        prev_event_by_user[uid] = (e_node, ts)

    return G


def summarize_graph(G: nx.Graph) -> Dict[str, Any]:
    """Return high-level counts of nodes and edges by type."""
    counts = {"user": 0, "machine": 0, "resource": 0, "event": 0, "anomalous_events": 0}
    for _, data in G.nodes(data=True):
        ntype = data.get("node_type", "other")
        if ntype in counts:
            counts[ntype] += 1
        if ntype == "event" and data.get("is_anomaly"):
            counts["anomalous_events"] += 1
    counts["total_nodes"] = G.number_of_nodes()
    counts["total_edges"] = G.number_of_edges()
    return counts
