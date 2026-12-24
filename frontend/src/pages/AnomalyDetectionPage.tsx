import { useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, Search } from "lucide-react";
import {
  CartesianGrid,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import { api } from "../api/client";
import {
  EmptyState,
  ErrorBanner,
  KpiCard,
  LoadingState,
  SeverityBadge,
} from "../components/StatusViews";
import type {
  DatasetSource,
  EventFilterOptions,
  PaginatedEventsResponse,
} from "../types/api";

export function AnomalyDetectionPage({
  datasetSource,
  refreshTick,
}: {
  datasetSource: DatasetSource;
  refreshTick: number;
}) {
  const [filters, setFilters] = useState<EventFilterOptions | null>(null);
  const [userId, setUserId] = useState("");
  const [machineId, setMachineId] = useState("");
  const [riskLevel, setRiskLevel] = useState("");
  const [classification, setClassification] = useState<"all" | "anomalous" | "normal">("all");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const pageSize = 25;

  const [data, setData] = useState<PaginatedEventsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setPage(1);
    api
      .eventFilters(datasetSource)
      .then(setFilters)
      .catch(() => {});
  }, [datasetSource, refreshTick]);

  const loadEvents = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.events({
        dataset_source: datasetSource,
        user_id: userId || undefined,
        machine_id: machineId || undefined,
        risk_level: riskLevel || undefined,
        classification,
        search: search.trim() || undefined,
        sort_by: "risk_score",
        sort_dir: "desc",
        page,
        page_size: pageSize,
      });
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load events");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadEvents();
  }, [datasetSource, userId, machineId, riskLevel, classification, search, page, refreshTick]);

  const anomalousScatter = (data?.items ?? []).filter((e) => e.is_anomaly);
  const normalScatter = (data?.items ?? []).filter((e) => !e.is_anomaly);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Anomaly Detection &amp; Scoring</h1>
        <p className="text-sm text-slate-400 mt-1">
          Inspect Isolation Forest anomaly scores, behavioral deviation rule triggers, and composite risk indicators with server-side pagination.
        </p>
      </div>

      {/* Filters */}
      <div className="ce-card rounded-2xl p-4 grid grid-cols-1 md:grid-cols-5 gap-3">
        <div>
          <label className="block text-xs text-slate-400 mb-1">User</label>
          <select
            value={userId}
            onChange={(e) => {
              setUserId(e.target.value);
              setPage(1);
            }}
            className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-sm"
          >
            <option value="">All Users</option>
            {filters?.users.map((u) => (
              <option key={u} value={u}>
                {u}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs text-slate-400 mb-1">Machine</label>
          <select
            value={machineId}
            onChange={(e) => {
              setMachineId(e.target.value);
              setPage(1);
            }}
            className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-sm"
          >
            <option value="">All Machines</option>
            {filters?.machines.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs text-slate-400 mb-1">Risk Level</label>
          <select
            value={riskLevel}
            onChange={(e) => {
              setRiskLevel(e.target.value);
              setPage(1);
            }}
            className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-sm"
          >
            <option value="">All Severities</option>
            {["Critical", "High", "Medium", "Low"].map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs text-slate-400 mb-1">Classification</label>
          <select
            value={classification}
            onChange={(e) => {
              setClassification(e.target.value as "all" | "anomalous" | "normal");
              setPage(1);
            }}
            className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-sm"
          >
            <option value="all">All Events</option>
            <option value="anomalous">Anomalous Only</option>
            <option value="normal">Normal Only</option>
          </select>
        </div>

        <div>
          <label className="block text-xs text-slate-400 mb-1">Search</label>
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              placeholder="Event, user, resource..."
              className="w-full bg-slate-950 border border-slate-700 rounded-lg pl-8 pr-2.5 py-1.5 text-sm"
            />
          </div>
        </div>
      </div>

      {loading ? (
        <LoadingState label="Querying detection scores..." />
      ) : error ? (
        <ErrorBanner message={error} onRetry={loadEvents} />
      ) : !data || data.total === 0 ? (
        <EmptyState
          title="No matching events found"
          description="Adjust your filters or load a dataset in Data Management."
        />
      ) : (
        <>
          <div className="grid grid-cols-3 gap-3">
            <KpiCard label="Matching Events" value={data.total.toLocaleString()} />
            <KpiCard label="Classified Normal" value={data.normal_count.toLocaleString()} accent="text-sky-300" />
            <KpiCard label="Classified Anomalous" value={data.anomalous_count.toLocaleString()} accent="text-red-400" />
          </div>

          {/* Scatter Plot (Current Page Sample) */}
          <div className="ce-card rounded-2xl p-5">
            <h2 className="text-sm font-semibold text-white mb-3">
              ML Anomaly Score vs Behavioral Rule Score (Current Page)
            </h2>
            <div className="h-72 ce-dot-grid rounded-xl border border-[#14f1c8]/10 bg-[#03090a]/80 p-2">
              <ResponsiveContainer width="100%" height="100%">
                <ScatterChart>
                  <CartesianGrid strokeDasharray="2 4" stroke="rgba(20, 241, 200, 0.08)" />
                  <XAxis
                    type="number"
                    dataKey="ml_score"
                    name="Isolation Forest Score"
                    domain={[0, 1]}
                    tick={{ fill: "#94a3b8", fontSize: 11 }}
                  />
                  <YAxis
                    type="number"
                    dataKey="rule_score"
                    name="Behavioral Rule Score"
                    domain={[0, 1]}
                    tick={{ fill: "#94a3b8", fontSize: 11 }}
                  />
                  <ZAxis type="number" dataKey="risk_score" range={[40, 260]} name="Risk Score" />
                  <Tooltip
                    cursor={{ strokeDasharray: "3 3" }}
                    contentStyle={{ backgroundColor: "#061214", borderColor: "rgba(20, 241, 200, 0.3)", borderRadius: "12px", color: "#e6f4f1" }}
                  />
                  <Scatter name="Normal" data={normalScatter} fill="#06b6d4" />
                  <Scatter name="Anomalous" data={anomalousScatter} fill="#14f1c8" />
                </ScatterChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Paginated Table */}
          <div className="ce-card rounded-2xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-800 flex items-center justify-between">
              <span className="text-sm font-semibold text-slate-200">
                Event Detection Details (Page {data.page} of {data.total_pages})
              </span>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={data.page <= 1}
                  className="p-1.5 rounded-lg border border-slate-700 disabled:opacity-40 hover:bg-slate-800 cursor-pointer"
                >
                  <ChevronLeft className="w-4 h-4" />
                </button>
                <span className="text-xs text-slate-400">
                  {data.page} / {data.total_pages}
                </span>
                <button
                  onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
                  disabled={data.page >= data.total_pages}
                  className="p-1.5 rounded-lg border border-slate-700 disabled:opacity-40 hover:bg-slate-800 cursor-pointer"
                >
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-950/60 uppercase text-slate-400">
                  <tr>
                    <th className="px-3 py-2.5">Event ID</th>
                    <th className="px-3 py-2.5">Timestamp</th>
                    <th className="px-3 py-2.5">User</th>
                    <th className="px-3 py-2.5">Machine</th>
                    <th className="px-3 py-2.5">Type</th>
                    <th className="px-3 py-2.5">Resource</th>
                    <th className="px-3 py-2.5">ML</th>
                    <th className="px-3 py-2.5">Rule</th>
                    <th className="px-3 py-2.5">Risk</th>
                    <th className="px-3 py-2.5">Level</th>
                    <th className="px-3 py-2.5">Reasons</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {data.items.map((ev) => (
                    <tr key={ev.event_id} className={ev.is_anomaly ? "bg-red-950/20" : "hover:bg-slate-800/30"}>
                      <td className="px-3 py-2 font-mono text-slate-300">{ev.event_id}</td>
                      <td className="px-3 py-2 font-mono">{ev.timestamp}</td>
                      <td className="px-3 py-2 font-medium text-sky-300">{ev.user_id}</td>
                      <td className="px-3 py-2 font-mono">{ev.machine_id}</td>
                      <td className="px-3 py-2">{ev.event_type}</td>
                      <td className="px-3 py-2 font-mono">{ev.resource}</td>
                      <td className="px-3 py-2">{ev.ml_score.toFixed(2)}</td>
                      <td className="px-3 py-2">{ev.rule_score.toFixed(2)}</td>
                      <td className="px-3 py-2 font-bold">{ev.risk_score.toFixed(1)}</td>
                      <td className="px-3 py-2">
                        <SeverityBadge severity={ev.risk_level} />
                      </td>
                      <td className="px-3 py-2 max-w-xs truncate text-slate-300" title={ev.detection_reasons.join("; ")}>
                        {ev.detection_reasons.length > 0 ? ev.detection_reasons.join("; ") : "Normal baseline"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
