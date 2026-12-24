import { useEffect, useMemo, useState } from "react";
import {
  Background,
  Controls,
  Handle,
  MiniMap,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import { api } from "../api/client";
import { EmptyState, ErrorBanner, KpiCard, LoadingState } from "../components/StatusViews";
import type { DatasetSource, GraphNodeData, GraphResponse } from "../types/api";

function CyberNode({ data, selected }: NodeProps<Node<GraphNodeData & Record<string, unknown>>>) {
  const ntype = data.node_type;
  const isAnom = data.is_anomaly || Boolean(data.sequence_id);

  let colorCls = "bg-[#081618] border-[#14f1c8]/25 text-emerald-50";
  let badge = "EVENT";
  if (ntype === "user") {
    colorCls = "bg-[#0a2326] border-[#14f1c8] text-emerald-50 shadow-[0_0_16px_-4px_rgba(20,241,200,0.45)]";
    badge = "USER";
  } else if (ntype === "machine") {
    colorCls = "bg-[#081c24] border-cyan-400 text-cyan-50";
    badge = "MACHINE";
  } else if (ntype === "resource") {
    colorCls = "bg-[#071f1a] border-emerald-400 text-emerald-50";
    badge = "RESOURCE";
  } else if (isAnom) {
    colorCls = "bg-rose-950/90 border-rose-400 text-rose-100 shadow-[0_0_16px_-4px_rgba(244,63,94,0.55)]";
    badge = "ANOMALY";
  }

  return (
    <div
      className={`px-3 py-2 rounded-lg border text-xs shadow-lg min-w-[120px] max-w-[190px] ${colorCls} ${
        selected ? "ring-2 ring-white" : ""
      }`}
    >
      <Handle type="target" position={Position.Top} className="!bg-slate-400 !w-2 !h-2" />
      <div className="text-[10px] font-bold uppercase opacity-75">{badge}</div>
      <div className="font-semibold truncate mt-0.5">{data.label}</div>
      {ntype === "event" && (
        <div className="text-[10px] opacity-80 mt-0.5">Risk: {Number(data.risk_score).toFixed(1)}</div>
      )}
      <Handle type="source" position={Position.Bottom} className="!bg-slate-400 !w-2 !h-2" />
    </div>
  );
}

const nodeTypes = { cyberNode: CyberNode };

export function CyberEchoGraphPage({
  datasetSource,
  refreshTick,
}: {
  datasetSource: DatasetSource;
  refreshTick: number;
}) {
  const [userId, setUserId] = useState("");
  const [scope, setScope] = useState<"anomalous" | "all">("anomalous");
  const [sequenceId, setSequenceId] = useState("");
  const [data, setData] = useState<GraphResponse | null>(null);
  const [selectedNode, setSelectedNode] = useState<GraphNodeData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadGraph = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.graph({
        dataset_source: datasetSource,
        user_id: userId || undefined,
        scope,
        sequence_id: sequenceId || undefined,
        limit: 120,
      });
      setData(res);
      setSelectedNode(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load relationship graph");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadGraph();
  }, [datasetSource, userId, scope, sequenceId, refreshTick]);

  const rfNodes: Node<GraphNodeData & Record<string, unknown>>[] = useMemo(() => {
    if (!data) return [];
    return data.nodes.map((n) => ({
      id: n.id,
      type: "cyberNode",
      position: n.position,
      data: n.data as GraphNodeData & Record<string, unknown>,
    }));
  }, [data]);

  const rfEdges: Edge[] = useMemo(() => {
    if (!data) return [];
    return data.edges.map((e) => {
      const isTemporal = e.data?.relation === "TEMPORAL_NEXT";
      return {
        id: e.id,
        source: e.source,
        target: e.target,
        label: e.label,
        animated: isTemporal,
        style: {
          stroke: isTemporal ? "#ef4444" : "#334155",
          strokeWidth: isTemporal ? 2.5 : 1.2,
        },
        labelStyle: { fill: "#94a3b8", fontSize: 10 },
      };
    });
  }, [data]);

  const connectedEvents = useMemo(() => {
    if (!data || !selectedNode) return [];
    const connectedIds = new Set<string>();
    for (const e of data.edges) {
      if (e.source === selectedNode.node_id) connectedIds.add(e.target);
      if (e.target === selectedNode.node_id) connectedIds.add(e.source);
    }
    return data.nodes
      .filter((n) => connectedIds.has(n.id) && n.data.node_type === "event")
      .map((n) => n.data);
  }, [data, selectedNode]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Cyber Echo Relationship Graph</h1>
        <p className="text-sm text-slate-400 mt-1">
          Interactive React Flow visualization powered by NetworkX across Users, Machines, Resources, and Events.
        </p>
      </div>

      {/* Filters */}
      <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-4 grid grid-cols-1 md:grid-cols-3 gap-3">
        <div>
          <label className="block text-xs text-slate-400 mb-1">Filter by User</label>
          <select
            value={userId}
            onChange={(e) => setUserId(e.target.value)}
            className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-sm"
          >
            <option value="">All Users</option>
            {data?.users.map((u) => (
              <option key={u} value={u}>
                {u}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs text-slate-400 mb-1">Graph Scope</label>
          <select
            value={scope}
            onChange={(e) => setScope(e.target.value as "anomalous" | "all")}
            className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-sm"
          >
            <option value="anomalous">Anomalous &amp; Correlated Sequences Only</option>
            <option value="all">All Events (Latest 120)</option>
          </select>
        </div>

        <div>
          <label className="block text-xs text-slate-400 mb-1">Highlight / Filter Sequence</label>
          <select
            value={sequenceId}
            onChange={(e) => setSequenceId(e.target.value)}
            className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-sm"
          >
            <option value="">All Sequences</option>
            {data?.sequences.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>
      </div>

      {loading ? (
        <LoadingState label="Building NetworkX behavioral graph..." />
      ) : error ? (
        <ErrorBanner message={error} onRetry={loadGraph} />
      ) : !data || data.nodes.length === 0 ? (
        <EmptyState
          title="No graph nodes match the selected filters"
          description="Try switching Graph Scope to 'All Events' or load data in Data Management."
        />
      ) : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            <KpiCard label="Users" value={data.stats.user} accent="text-sky-300" />
            <KpiCard label="Machines" value={data.stats.machine} accent="text-violet-300" />
            <KpiCard label="Resources" value={data.stats.resource} accent="text-emerald-300" />
            <KpiCard label="Events" value={data.stats.event} />
            <KpiCard label="Anomalous Events" value={data.stats.anomalous_events} accent="text-red-400" />
          </div>

          <div className="flex flex-wrap items-center gap-4 text-xs text-slate-300 px-1">
            <span className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-sky-400" /> User
            </span>
            <span className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-violet-400" /> Machine
            </span>
            <span className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-emerald-400" /> Resource
            </span>
            <span className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-slate-400" /> Normal Event
            </span>
            <span className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-red-500" /> Anomalous / Correlated Sequence
            </span>
          </div>

          <div className="h-[540px] rounded-2xl border border-[#14f1c8]/15 bg-[#03090a] overflow-hidden ce-dot-grid">
            <ReactFlow
              nodes={rfNodes}
              edges={rfEdges}
              nodeTypes={nodeTypes}
              onNodeClick={(_, node) => setSelectedNode(node.data)}
              fitView
            >
              <Background color="rgba(20, 241, 200, 0.08)" gap={22} />
              <Controls />
              <MiniMap
                nodeColor={(n) => {
                  const d = n.data as unknown as GraphNodeData | undefined;
                  if (d?.node_type === "user") return "#14f1c8";
                  if (d?.node_type === "machine") return "#06b6d4";
                  if (d?.node_type === "resource") return "#10b981";
                  return d?.is_anomaly ? "#f43f5e" : "#475569";
                }}
                style={{ backgroundColor: "#061214" }}
              />
            </ReactFlow>
          </div>

          {/* Node Inspector */}
          <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-4">
            <h2 className="text-sm font-semibold text-slate-200 mb-3">
              Node Inspector {selectedNode ? `— ${selectedNode.label}` : "(Click any node in the graph)"}
            </h2>
            {selectedNode ? (
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                <pre className="bg-slate-950 border border-slate-800 rounded-lg p-3 text-xs text-slate-300 overflow-x-auto">
                  {JSON.stringify(selectedNode, null, 2)}
                </pre>
                <div className="lg:col-span-2">
                  {connectedEvents.length > 0 ? (
                    <div className="overflow-x-auto">
                      <table className="w-full text-xs text-left">
                        <thead className="bg-slate-950/60 uppercase text-slate-400">
                          <tr>
                            <th className="px-3 py-2">Event ID</th>
                            <th className="px-3 py-2">Timestamp</th>
                            <th className="px-3 py-2">Type</th>
                            <th className="px-3 py-2">Resource</th>
                            <th className="px-3 py-2">Risk</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-800/70">
                          {connectedEvents.map((ev) => (
                            <tr key={ev.node_id}>
                              <td className="px-3 py-2 font-mono">{ev.event_id}</td>
                              <td className="px-3 py-2 font-mono">{ev.timestamp}</td>
                              <td className="px-3 py-2">{ev.event_type}</td>
                              <td className="px-3 py-2 font-mono">{ev.resource}</td>
                              <td className="px-3 py-2 font-semibold">{ev.risk_score.toFixed(1)}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <p className="text-xs text-slate-400">No directly connected event nodes.</p>
                  )}
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-400">
                Select a User, Machine, Resource, or Event node above to inspect its metadata and linked events.
              </p>
            )}
          </div>
        </>
      )}
    </div>
  );
}
