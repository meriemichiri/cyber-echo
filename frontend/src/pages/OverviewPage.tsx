import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Cpu,
  ShieldAlert,
  Users,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import {
  DatasetSourceBadge,
  EmptyState,
  ErrorBanner,
  KpiCard,
  LoadingState,
  SEVERITY_COLORS,
  SeverityBadge,
} from "../components/StatusViews";
import type { DatasetSource, OverviewResponse, PageKey } from "../types/api";

interface OverviewPageProps {
  datasetSource: DatasetSource;
  refreshTick: number;
  onSelectSource: (src: DatasetSource) => void;
  onRunDemo: () => void;
  onNavigate?: (page: PageKey) => void;
}

export function OverviewPage({
  datasetSource,
  refreshTick,
  onSelectSource,
  onRunDemo,
  onNavigate,
}: OverviewPageProps) {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.overview(datasetSource);
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load overview");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, [datasetSource, refreshTick]);

  if (loading) return <LoadingState label="Loading CYBER ECHO telemetry..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!data) return null;

  const syntheticBucket = data.dataset_breakdown["synthetic"];
  const lanlBucket = data.dataset_breakdown["lanl"];
  const totalAlerts = data.severity_distribution.reduce((acc, s) => acc + s.count, 0);

  return (
    <div className="space-y-6">
      {/* Top 4 Featured KPI Cards (matching reference bento layout) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard
          label="Events Processed"
          value={data.kpis.events_processed.toLocaleString()}
          sublabel={`${data.kpis.monitored_machines} monitored machines`}
          icon={<Cpu className="w-4 h-4" />}
        />
        <KpiCard
          label="Anomalies Detected"
          value={data.kpis.anomalies_detected.toLocaleString()}
          sublabel="Contextual behavioral indicators"
          icon={<ShieldAlert className="w-4 h-4" />}
          featured
          accent="text-[#14f1c8]"
        />
        <KpiCard
          label="Active Alerts"
          value={data.kpis.active_alerts}
          sublabel={`${data.kpis.high_critical_alerts} High / Critical severity`}
          icon={<AlertTriangle className="w-4 h-4" />}
        />
        <KpiCard
          label="Monitored Users"
          value={data.kpis.monitored_users}
          sublabel="Behavioral baselines active"
          icon={<Users className="w-4 h-4" />}
        />
      </div>

      {/* Dataset Origin Separation Strip (Synthetic vs Real LANL) */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div
          onClick={() => onSelectSource("synthetic")}
          className={`rounded-2xl p-4 border transition cursor-pointer flex items-center justify-between gap-4 ${
            datasetSource === "synthetic"
              ? "ce-card-featured"
              : "ce-card hover:border-[#14f1c8]/30"
          }`}
        >
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <DatasetSourceBadge source="synthetic" />
              <span className="text-xs font-semibold text-emerald-50">Controlled Test Scenario</span>
            </div>
            <p className="text-[11px] text-slate-400">
              {syntheticBucket
                ? `${syntheticBucket.events.toLocaleString()} events • ${syntheticBucket.anomalies} anomalies • ${syntheticBucket.alerts} alerts`
                : "No synthetic test data loaded yet."}
            </p>
          </div>
          <span className="text-[11px] text-[#14f1c8] font-medium shrink-0">Filter →</span>
        </div>

        <div
          onClick={() => onSelectSource("lanl")}
          className={`rounded-2xl p-4 border transition cursor-pointer flex items-center justify-between gap-4 ${
            datasetSource === "lanl"
              ? "ce-card-featured"
              : "ce-card hover:border-[#14f1c8]/30"
          }`}
        >
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <DatasetSourceBadge source="lanl" />
              <span className="text-xs font-semibold text-emerald-50">LANL Authentication Telemetry</span>
            </div>
            <p className="text-[11px] text-slate-400">
              {lanlBucket
                ? `${lanlBucket.events.toLocaleString()} events • ${lanlBucket.anomalies} anomalies • ${lanlBucket.alerts} alerts`
                : "Upload or stream lanl-auth-dataset-1-00.bz2 in Data Management."}
            </p>
          </div>
          <span className="text-[11px] text-[#14f1c8] font-medium shrink-0">Filter →</span>
        </div>
      </div>

      {data.kpis.events_processed === 0 ? (
        <EmptyState
          title="No security telemetry in this dataset scope"
          description="Run the synthetic demonstration pipeline or stream the real LANL BZ2 dataset in Data Management."
          action={
            <button
              onClick={onRunDemo}
              className="px-5 py-2.5 rounded-xl bg-[#14f1c8]/15 hover:bg-[#14f1c8]/25 border border-[#14f1c8]/40 text-sm font-semibold text-[#14f1c8] transition cursor-pointer"
            >
              Load Demo &amp; Run Pipeline
            </button>
          }
        />
      ) : (
        <>
          {/* Middle Analytics Row */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            {/* Left: Glowing Trend Chart */}
            <div className="lg:col-span-7 ce-card rounded-2xl p-5 flex flex-col">
              <div className="flex items-center justify-between mb-4">
                <div>
                  <h2 className="text-base font-semibold text-white">Threat &amp; Anomaly Trend</h2>
                  <p className="text-[11px] text-slate-400">Hourly normal activity vs behavioral anomalies</p>
                </div>
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[#081618] border border-[#14f1c8]/20 text-[11px] text-teal-200">
                  <Activity className="w-3 h-3 text-[#14f1c8]" />
                  Hourly Stream
                </span>
              </div>
              <div className="h-64 rounded-xl ce-dot-grid border border-[#14f1c8]/10 p-2 bg-[#03090a]/80">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.timeline}>
                    <defs>
                      <linearGradient id="ceAnomalyGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#14f1c8" stopOpacity={0.45} />
                        <stop offset="95%" stopColor="#14f1c8" stopOpacity={0.0} />
                      </linearGradient>
                      <linearGradient id="ceNormalGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.22} />
                        <stop offset="95%" stopColor="#06b6d4" stopOpacity={0.0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="2 4" stroke="rgba(20, 241, 200, 0.08)" />
                    <XAxis
                      dataKey="hour_bucket"
                      tick={{ fill: "#64748b", fontSize: 10 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      tick={{ fill: "#64748b", fontSize: 10 }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#061214",
                        borderColor: "rgba(20, 241, 200, 0.3)",
                        borderRadius: "12px",
                        color: "#e6f4f1",
                        fontSize: "12px",
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="normal"
                      name="Normal Events"
                      stroke="#06b6d4"
                      strokeWidth={1.75}
                      fill="url(#ceNormalGrad)"
                    />
                    <Area
                      type="monotone"
                      dataKey="anomalous"
                      name="Anomalous"
                      stroke="#14f1c8"
                      strokeWidth={2.5}
                      fill="url(#ceAnomalyGrad)"
                      className="ce-glow-stroke"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Right: Severity Distribution */}
            <div className="lg:col-span-5 ce-card rounded-2xl p-5 flex flex-col justify-between">
              <div>
                <h2 className="text-base font-semibold text-white">Severity Distribution</h2>
                <p className="text-[11px] text-slate-400">Current indicators by risk level</p>
              </div>

              {data.severity_distribution.length > 0 ? (
                <div className="grid grid-cols-1 sm:grid-cols-2 items-center gap-2 my-auto py-2">
                  <div className="h-52">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={data.severity_distribution}
                          dataKey="count"
                          nameKey="severity"
                          cx="50%"
                          cy="50%"
                          innerRadius={52}
                          outerRadius={78}
                          paddingAngle={4}
                          stroke="none"
                        >
                          {data.severity_distribution.map((entry) => (
                            <Cell
                              key={entry.severity}
                              fill={SEVERITY_COLORS[entry.severity] ?? "#0f766e"}
                            />
                          ))}
                        </Pie>
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "#061214",
                            borderColor: "rgba(20, 241, 200, 0.3)",
                            borderRadius: "12px",
                            color: "#e6f4f1",
                            fontSize: "12px",
                          }}
                        />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>

                  <div className="space-y-2.5 pr-2">
                    {data.severity_distribution.map((s) => {
                      const pct = totalAlerts > 0 ? Math.round((s.count / totalAlerts) * 100) : 0;
                      return (
                        <div
                          key={s.severity}
                          className="flex items-center justify-between px-3 py-2 rounded-xl bg-[#061214]/90 border border-[#14f1c8]/15"
                        >
                          <div className="flex items-center gap-2">
                            <span
                              className="w-2.5 h-2.5 rounded-full"
                              style={{ backgroundColor: SEVERITY_COLORS[s.severity] ?? "#0f766e" }}
                            />
                            <span className="text-xs font-medium text-emerald-50">{s.severity}</span>
                          </div>
                          <span className="text-xs font-bold text-[#14f1c8] tabular-nums">
                            {pct}% <span className="text-slate-500 font-normal">({s.count})</span>
                          </span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              ) : (
                <div className="h-56 flex items-center justify-center text-sm text-slate-500">
                  No alerts generated yet.
                </div>
              )}
            </div>
          </div>

          {/* Bottom Modern Alert Table */}
          <div className="ce-card rounded-2xl overflow-hidden">
            <div className="px-5 py-3.5 border-b border-[#14f1c8]/10 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">Recent Suspicious Activity &amp; Alerts</h2>
              {onNavigate && (
                <button
                  onClick={() => onNavigate("alerts-investigation")}
                  className="text-xs font-medium text-[#14f1c8] hover:underline cursor-pointer"
                >
                  Open Investigation Queue →
                </button>
              )}
            </div>
            {data.recent_alerts.length === 0 ? (
              <div className="p-6 text-sm text-slate-400">
                No alerts generated for this dataset scope.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="text-[11px] uppercase tracking-wider text-slate-400 bg-[#050e10]/70">
                    <tr>
                      <th className="px-5 py-3">Severity</th>
                      <th className="px-5 py-3">Title</th>
                      <th className="px-5 py-3">Source</th>
                      <th className="px-5 py-3">User / Host</th>
                      <th className="px-5 py-3">Timestamp</th>
                      <th className="px-5 py-3">Risk</th>
                      <th className="px-5 py-3">Status</th>
                      <th className="px-5 py-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#14f1c8]/8">
                    {data.recent_alerts.map((alert) => (
                      <tr key={alert.alert_id} className="hover:bg-[#14f1c8]/[0.04] transition">
                        <td className="px-5 py-3.5">
                          <SeverityBadge severity={alert.severity} />
                        </td>
                        <td className="px-5 py-3.5 font-medium text-emerald-50 max-w-xs truncate">
                          {alert.title}
                        </td>
                        <td className="px-5 py-3.5">
                          <DatasetSourceBadge source={alert.dataset_source} />
                        </td>
                        <td className="px-5 py-3.5 font-mono text-slate-300">
                          {alert.user_id} <span className="text-slate-600">@</span> {alert.machine_id}
                        </td>
                        <td className="px-5 py-3.5 font-mono text-slate-400">{alert.event_timestamp}</td>
                        <td className="px-5 py-3.5">
                          <span className="px-2.5 py-0.5 rounded-full bg-[#14f1c8]/10 border border-[#14f1c8]/30 text-[#14f1c8] font-semibold tabular-nums">
                            {alert.risk_score.toFixed(1)}
                          </span>
                        </td>
                        <td className="px-5 py-3.5 text-slate-300">{alert.status}</td>
                        <td className="px-5 py-3.5 text-right">
                          <button
                            onClick={() => onNavigate?.("alerts-investigation")}
                            className="text-xs font-medium text-teal-300 hover:text-[#14f1c8] cursor-pointer"
                          >
                            View
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
