import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import { EmptyState, ErrorBanner, KpiCard, LoadingState } from "../components/StatusViews";
import type {
  ComputerProfileDetailResponse,
  ComputerProfileSummary,
  DatasetSource,
  ProfileDetailResponse,
  ProfileSummary,
} from "../types/api";

export function BehavioralMemoryPage({
  datasetSource,
  refreshTick,
}: {
  datasetSource: DatasetSource;
  refreshTick: number;
}) {
  const [entityTab, setEntityTab] = useState<"users" | "computers">("users");
  const [profiles, setProfiles] = useState<ProfileSummary[]>([]);
  const [selectedUser, setSelectedUser] = useState<string>("");
  const [detail, setDetail] = useState<ProfileDetailResponse | null>(null);

  const [computers, setComputers] = useState<ComputerProfileSummary[]>([]);
  const [selectedComputer, setSelectedComputer] = useState<string>("");
  const [compDetail, setCompDetail] = useState<ComputerProfileDetailResponse | null>(null);

  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadProfiles = async () => {
    setLoading(true);
    setError(null);
    try {
      const [userList, compList] = await Promise.all([
        api.profiles(datasetSource),
        api.computers(datasetSource),
      ]);
      setProfiles(userList);
      setComputers(compList);
      if (userList.length > 0) {
        const nextUser = userList.some((p) => p.user_id === selectedUser)
          ? selectedUser
          : userList[0].user_id;
        setSelectedUser(nextUser);
      } else {
        setSelectedUser("");
        setDetail(null);
      }
      if (compList.length > 0) {
        const nextComp = compList.some((c) => c.computer_id === selectedComputer)
          ? selectedComputer
          : compList[0].computer_id;
        setSelectedComputer(nextComp);
      } else {
        setSelectedComputer("");
        setCompDetail(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load profiles");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadProfiles();
  }, [datasetSource, refreshTick]);

  useEffect(() => {
    if (!selectedUser || entityTab !== "users") return;
    let cancelled = false;
    setDetailLoading(true);
    api
      .profileDetail(selectedUser, datasetSource)
      .then((res) => {
        if (!cancelled) setDetail(res);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load profile detail");
      })
      .finally(() => {
        if (!cancelled) setDetailLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedUser, datasetSource, entityTab]);

  useEffect(() => {
    if (!selectedComputer || entityTab !== "computers") return;
    let cancelled = false;
    setDetailLoading(true);
    api
      .computerDetail(selectedComputer, datasetSource)
      .then((res) => {
        if (!cancelled) setCompDetail(res);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load computer profile");
      })
      .finally(() => {
        if (!cancelled) setDetailLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedComputer, datasetSource, entityTab]);

  if (loading) return <LoadingState label="Loading behavioral memory profiles..." />;
  if (error) return <ErrorBanner message={error} onRetry={loadProfiles} />;
  if (profiles.length === 0 && computers.length === 0) {
    return (
      <EmptyState
        title="No behavioral profiles learned yet"
        description="Load demo data or ingest the real LANL dataset in Data Management to build user & computer behavioral baselines."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Behavioral Memory Engine</h1>
          <p className="text-sm text-slate-400 mt-1">
            Inspect learned baselines for both Users and Computers: usual activity hours, accessed computers, user diversity, and historical volume.
          </p>
        </div>
        <div className="inline-flex rounded-xl bg-[#071315] border border-[#14f1c8]/15 p-1">
          <button
            onClick={() => setEntityTab("users")}
            className={`px-3 py-1.5 text-xs font-semibold rounded-lg transition cursor-pointer ${
              entityTab === "users"
                ? "bg-[#14f1c8]/15 text-[#14f1c8] border border-[#14f1c8]/35"
                : "text-slate-400 hover:text-emerald-100 border border-transparent"
            }`}
          >
            User Profiles ({profiles.length})
          </button>
          <button
            onClick={() => setEntityTab("computers")}
            className={`px-3 py-1.5 text-xs font-semibold rounded-lg transition cursor-pointer ${
              entityTab === "computers"
                ? "bg-[#14f1c8]/15 text-[#14f1c8] border border-[#14f1c8]/35"
                : "text-slate-400 hover:text-emerald-100 border border-transparent"
            }`}
          >
            Computer Profiles ({computers.length})
          </button>
        </div>
      </div>

      {entityTab === "computers" ? (
        computers.length === 0 ? (
          <EmptyState
            title="No computer profiles available"
            description="Run the pipeline on LANL or synthetic data to generate computer-level behavioral baselines."
          />
        ) : (
          <>
            <div className="bg-slate-900/70 border border-slate-800 rounded-xl overflow-hidden">
              <div className="px-4 py-3 border-b border-slate-800 text-sm font-semibold text-slate-200">
                Monitored Computer Profiles ({computers.length})
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-sm text-left">
                  <thead className="bg-slate-950/60 text-xs uppercase text-slate-400">
                    <tr>
                      <th className="px-4 py-2.5">Computer ID</th>
                      <th className="px-4 py-2.5">Auth Events</th>
                      <th className="px-4 py-2.5">Distinct Users</th>
                      <th className="px-4 py-2.5">Distinct Days</th>
                      <th className="px-4 py-2.5">Avg Daily Events</th>
                      <th className="px-4 py-2.5">Top User</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {computers.map((c) => (
                      <tr
                        key={c.computer_id}
                        onClick={() => setSelectedComputer(c.computer_id)}
                        className={`cursor-pointer transition ${
                          c.computer_id === selectedComputer ? "bg-violet-500/10" : "hover:bg-slate-800/40"
                        }`}
                      >
                        <td className="px-4 py-2.5 font-mono text-violet-300">{c.computer_id}</td>
                        <td className="px-4 py-2.5">{c.event_count}</td>
                        <td className="px-4 py-2.5">{c.distinct_users}</td>
                        <td className="px-4 py-2.5">{c.distinct_days}</td>
                        <td className="px-4 py-2.5">{c.daily_volume_mean.toFixed(1)}</td>
                        <td className="px-4 py-2.5 font-mono text-xs">{c.top_user}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {detailLoading || !compDetail ? (
              <LoadingState label="Loading computer behavioral baseline..." />
            ) : (
              <>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  <KpiCard label="Computer Events" value={compDetail.event_count} />
                  <KpiCard label="Distinct Users" value={compDetail.distinct_users} accent="text-violet-300" />
                  <KpiCard label="Distinct Days" value={compDetail.distinct_days} accent="text-sky-300" />
                  <KpiCard label="Avg Daily Volume" value={compDetail.daily_volume_mean.toFixed(1)} accent="text-emerald-300" />
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                  <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-4">
                    <h2 className="text-sm font-semibold text-slate-200 mb-3">
                      Computer Activity Hours (0–23)
                    </h2>
                    <div className="h-64">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={compDetail.hour_distribution}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                          <XAxis dataKey="hour" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                          <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
                          <Tooltip
                            contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", color: "#e2e8f0" }}
                          />
                          <Bar dataKey="probability" name="Historical Share" fill="#06b6d4" radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>

                  <div className="bg-slate-900/70 border border-slate-800 rounded-xl overflow-hidden">
                    <div className="px-4 py-2.5 border-b border-slate-800 text-sm font-semibold">
                      Most Frequent Users on {compDetail.computer_id}
                    </div>
                    <table className="w-full text-sm text-left">
                      <thead className="bg-slate-950/60 text-xs uppercase text-slate-400">
                        <tr>
                          <th className="px-4 py-2">User ID</th>
                          <th className="px-4 py-2">Historical Share</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800/70">
                        {compDetail.user_frequencies.map((u) => (
                          <tr key={u.user_id}>
                            <td className="px-4 py-2 font-mono text-xs">{u.user_id}</td>
                            <td className="px-4 py-2">{(u.share * 100).toFixed(1)}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </>
            )}
          </>
        )
      ) : (
        <>

      {/* Monitored User Profiles Table */}
      <div className="bg-slate-900/70 border border-slate-800 rounded-xl overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-800 text-sm font-semibold text-slate-200">
          Monitored User Profiles ({profiles.length})
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-950/60 text-xs uppercase text-slate-400">
              <tr>
                <th className="px-4 py-2.5">User ID</th>
                <th className="px-4 py-2.5">Baseline Events</th>
                <th className="px-4 py-2.5">Distinct Days</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">Avg Daily Events</th>
                <th className="px-4 py-2.5">Primary Machine</th>
                <th className="px-4 py-2.5">Top Resource</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {profiles.map((p) => (
                <tr
                  key={p.user_id}
                  onClick={() => setSelectedUser(p.user_id)}
                  className={`cursor-pointer transition ${
                    p.user_id === selectedUser ? "bg-sky-500/10" : "hover:bg-slate-800/40"
                  }`}
                >
                  <td className="px-4 py-2.5 font-medium text-sky-300">{p.user_id}</td>
                  <td className="px-4 py-2.5">{p.event_count}</td>
                  <td className="px-4 py-2.5">{p.distinct_days}</td>
                  <td className="px-4 py-2.5">
                    <span
                      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-medium border ${
                        p.baseline_frozen
                          ? "bg-[#14f1c8]/15 text-[#14f1c8] border-[#14f1c8]/35"
                          : p.is_mature
                          ? "bg-cyan-500/15 text-cyan-400 border-cyan-500/35"
                          : "bg-amber-500/15 text-amber-400 border-amber-500/35"
                      }`}
                    >
                      <span
                        className={`w-1.5 h-1.5 rounded-full ${
                          p.baseline_frozen
                            ? "bg-emerald-400"
                            : p.is_mature
                            ? "bg-cyan-400"
                            : "bg-amber-400"
                        }`}
                      />
                      {p.baseline_frozen ? "Mature (Frozen)" : p.is_mature ? "Mature" : "Learning"}
                    </span>
                  </td>
                  <td className="px-4 py-2.5">{p.daily_volume_mean.toFixed(1)}</td>
                  <td className="px-4 py-2.5 font-mono text-xs">{p.primary_machine}</td>
                  <td className="px-4 py-2.5 font-mono text-xs">{p.top_resource}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* User Selector */}
      <div className="flex items-center gap-3">
        <label className="text-sm font-medium text-slate-300">Inspect User:</label>
        <select
          value={selectedUser}
          onChange={(e) => setSelectedUser(e.target.value)}
          className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100"
        >
          {profiles.map((p) => (
            <option key={p.user_id} value={p.user_id}>
              {p.user_id}
            </option>
          ))}
        </select>
      </div>

      {detailLoading || !detail ? (
        <LoadingState label="Loading user behavioral baseline..." />
      ) : (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <KpiCard label="Learned Events" value={detail.event_count} />
            <KpiCard label="Distinct Baseline Days" value={detail.distinct_days} accent="text-sky-300" />
            <KpiCard label="Avg Daily Volume" value={detail.daily_volume_mean.toFixed(1)} accent="text-emerald-300" />
            <KpiCard
              label="Profile Status"
              value={detail.baseline_frozen ? "Mature (Frozen)" : detail.is_mature ? "Mature" : "Learning"}
              accent="text-[#14f1c8]"
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-4">
              <h2 className="text-sm font-semibold text-slate-200 mb-3">Usual Activity &amp; Login Hours (0–23)</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={detail.hour_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="hour" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                    <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", color: "#e2e8f0" }}
                    />
                    <Bar dataKey="probability" name="Historical Frequency" fill="#14f1c8" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-4">
              <h2 className="text-sm font-semibold text-slate-200 mb-3">Frequently Accessed Resources</h2>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={[...detail.resource_frequencies].reverse()} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis type="number" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                    <YAxis dataKey="resource" type="category" width={120} tick={{ fill: "#94a3b8", fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155", color: "#e2e8f0" }}
                    />
                    <Bar dataKey="frequency" name="Frequency" fill="#10b981" radius={[0, 3, 3, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="bg-slate-900/70 border border-slate-800 rounded-xl overflow-hidden">
              <div className="px-4 py-2.5 border-b border-slate-800 text-sm font-semibold">Typical Machines</div>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-950/60 text-xs uppercase text-slate-400">
                  <tr>
                    <th className="px-4 py-2">Machine ID</th>
                    <th className="px-4 py-2">Historical Share</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {detail.machine_frequencies.map((m) => (
                    <tr key={m.machine_id}>
                      <td className="px-4 py-2 font-mono text-xs">{m.machine_id}</td>
                      <td className="px-4 py-2">{(m.share * 100).toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="bg-slate-900/70 border border-slate-800 rounded-xl overflow-hidden">
              <div className="px-4 py-2.5 border-b border-slate-800 text-sm font-semibold">Common Event Types</div>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-950/60 text-xs uppercase text-slate-400">
                  <tr>
                    <th className="px-4 py-2">Event Type</th>
                    <th className="px-4 py-2">Historical Share</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {detail.event_type_frequencies.map((e) => (
                    <tr key={e.event_type}>
                      <td className="px-4 py-2 font-mono text-xs">{e.event_type}</td>
                      <td className="px-4 py-2">{(e.share * 100).toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Recent Event History */}
          <div className="bg-slate-900/70 border border-slate-800 rounded-xl overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-800 text-sm font-semibold">
              Recent Event History for {detail.user_id} (Latest 30)
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-950/60 uppercase text-slate-400">
                  <tr>
                    <th className="px-3 py-2">Timestamp</th>
                    <th className="px-3 py-2">Machine</th>
                    <th className="px-3 py-2">Event Type</th>
                    <th className="px-3 py-2">Resource</th>
                    <th className="px-3 py-2">Risk Score</th>
                    <th className="px-3 py-2">Level</th>
                    <th className="px-3 py-2">Anomaly</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {detail.recent_events.map((ev) => (
                    <tr key={ev.event_id} className={ev.is_anomaly ? "bg-red-950/20" : ""}>
                      <td className="px-3 py-2 font-mono">{ev.timestamp}</td>
                      <td className="px-3 py-2 font-mono">{ev.machine_id}</td>
                      <td className="px-3 py-2">{ev.event_type}</td>
                      <td className="px-3 py-2 font-mono">{ev.resource}</td>
                      <td className="px-3 py-2 font-semibold">{ev.risk_score.toFixed(1)}</td>
                      <td className="px-3 py-2">{ev.risk_level}</td>
                      <td className="px-3 py-2">{ev.is_anomaly ? "Yes" : "No"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
        </>
      )}
    </div>
  );
}
