import { useEffect, useState } from "react";
import { api } from "../api/client";
import {
  DatasetSourceBadge,
  EmptyState,
  ErrorBanner,
  LoadingState,
  SeverityBadge,
} from "../components/StatusViews";
import type { AlertDetailResponse, AlertSummary, DatasetSource } from "../types/api";

const ALERT_STATUSES = ["New", "Under investigation", "Resolved", "False positive"];

export function AlertsInvestigationPage({
  datasetSource,
  refreshTick,
}: {
  datasetSource: DatasetSource;
  refreshTick: number;
}) {
  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [alerts, setAlerts] = useState<AlertSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [detail, setDetail] = useState<AlertDetailResponse | null>(null);

  const [newStatus, setNewStatus] = useState("New");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState<string | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAlerts = async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.alerts({
        dataset_source: datasetSource,
        status: statusFilter || undefined,
        severity: severityFilter || undefined,
      });
      setAlerts(list);
      if (list.length > 0) {
        const nextId = list.some((a) => a.alert_id === selectedId) ? selectedId : list[0].alert_id;
        setSelectedId(nextId);
      } else {
        setSelectedId("");
        setDetail(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load alerts");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAlerts();
  }, [datasetSource, statusFilter, severityFilter, refreshTick]);

  useEffect(() => {
    if (!selectedId) return;
    api
      .alertDetail(selectedId)
      .then((res) => {
        setDetail(res);
        setNewStatus(res.alert.status);
        setNotes(res.alert.analyst_notes ?? "");
        setSaveMsg(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load alert detail"));
  }, [selectedId]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedId) return;
    setSaving(true);
    setSaveMsg(null);
    try {
      const updated = await api.updateAlertStatus(selectedId, newStatus, notes);
      setDetail(updated);
      setAlerts((prev) => prev.map((a) => (a.alert_id === selectedId ? updated.alert : a)));
      setSaveMsg(`Updated ${selectedId} to '${newStatus}'.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update alert status");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Alerts &amp; Security Investigation</h1>
        <p className="text-sm text-slate-400 mt-1">
          Review explainable security alerts, inspect supporting event chains, and record analyst investigation decisions.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 ce-card rounded-2xl p-4">
        <div>
          <label className="block text-xs text-slate-400 mb-1">Filter by Status</label>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-sm"
          >
            <option value="">All Statuses</option>
            {ALERT_STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs text-slate-400 mb-1">Filter by Severity</label>
          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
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
      </div>

      {loading ? (
        <LoadingState label="Loading security alerts..." />
      ) : error ? (
        <ErrorBanner message={error} onRetry={loadAlerts} />
      ) : alerts.length === 0 ? (
        <EmptyState
          title="No alerts match the selected filters"
          description="Run the detection pipeline in Data Management or adjust your status/severity filters."
        />
      ) : (
        <>
          {detail && (
            <div className="space-y-4">
              <div className="ce-card-featured rounded-2xl p-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <SeverityBadge severity={detail.alert.severity} />
                    <DatasetSourceBadge source={detail.alert.dataset_source} />
                    <h2 className="text-lg font-bold text-slate-100">{detail.alert.title}</h2>
                  </div>
                  <div className="text-sm text-slate-300">
                    Risk Indicator: <strong className="text-[#14f1c8]">{detail.alert.risk_score.toFixed(1)} / 100</strong>
                  </div>
                </div>
                <p className="text-sm text-slate-200 mt-3 leading-relaxed">{detail.alert.explanation}</p>
                <div className="text-xs text-slate-400 mt-3">
                  Alert ID: <code className="text-[#14f1c8]">{detail.alert.alert_id}</code> • User:{" "}
                  <strong>{detail.alert.user_id}</strong> • Machine(s):{" "}
                  <strong>{detail.alert.machine_id}</strong> • Sequence:{" "}
                  <strong>{detail.alert.sequence_id || "Standalone"}</strong>
                </div>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="ce-card rounded-2xl p-4">
                  <h3 className="text-sm font-semibold text-slate-200 mb-2">Detection Reasons &amp; Evidence</h3>
                  <ul className="list-disc list-inside space-y-1 text-sm text-slate-300">
                    {detail.alert.detection_reasons.map((r, i) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                </div>

                <div className="ce-card rounded-2xl p-4">
                  <h3 className="text-sm font-semibold text-slate-200 mb-2">Recommended Next Steps</h3>
                  <ul className="list-disc list-inside space-y-1 text-sm text-slate-300">
                    {detail.alert.recommendations.map((rec, i) => (
                      <li key={i}>{rec}</li>
                    ))}
                  </ul>
                </div>
              </div>

              {/* Supporting Events */}
              {detail.alert.supporting_events.length > 0 && (
                <div className="ce-card rounded-2xl overflow-hidden">
                  <div className="px-4 py-2.5 border-b border-[#14f1c8]/15 text-sm font-semibold">
                    Supporting Events ({detail.alert.supporting_events.length})
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-xs text-left">
                      <thead className="bg-[#050e10]/70 uppercase text-slate-400">
                        <tr>
                          {Object.keys(detail.alert.supporting_events[0]).map((col) => (
                            <th key={col} className="px-3 py-2">
                              {col}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#14f1c8]/10">
                        {detail.alert.supporting_events.map((row, idx) => (
                          <tr key={idx}>
                            {Object.values(row).map((val, cIdx) => (
                              <td key={cIdx} className="px-3 py-2 font-mono">
                                {String(val ?? "")}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* Update Investigation Status */}
              <form
                onSubmit={handleSave}
                className="ce-card rounded-2xl p-4 space-y-3"
              >
                <h3 className="text-sm font-semibold text-slate-200">Update Investigation Status</h3>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div>
                    <label className="block text-xs text-slate-400 mb-1">Status</label>
                    <select
                      value={newStatus}
                      onChange={(e) => setNewStatus(e.target.value)}
                      className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-2 text-sm"
                    >
                      {ALERT_STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="md:col-span-2">
                    <label className="block text-xs text-slate-400 mb-1">Analyst Notes</label>
                    <input
                      type="text"
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                      placeholder="Document triage findings or escalation notes..."
                      className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-sm"
                    />
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <button
                    type="submit"
                    disabled={saving}
                    className="px-4 py-2 rounded-xl bg-[#14f1c8]/15 hover:bg-[#14f1c8]/25 border border-[#14f1c8]/40 disabled:opacity-50 text-sm font-semibold text-[#14f1c8] transition cursor-pointer"
                  >
                    {saving ? "Saving..." : "Save Status Update"}
                  </button>
                  {saveMsg && <span className="text-xs text-emerald-400">{saveMsg}</span>}
                </div>
              </form>

              {/* Audit History */}
              {detail.history.length > 0 && (
                <div className="ce-card rounded-2xl overflow-hidden">
                  <div className="px-4 py-2.5 border-b border-[#14f1c8]/15 text-sm font-semibold">
                    Investigation Audit History
                  </div>
                  <table className="w-full text-xs text-left">
                    <thead className="bg-[#050e10]/70 uppercase text-slate-400">
                      <tr>
                        <th className="px-3 py-2">Timestamp</th>
                        <th className="px-3 py-2">From</th>
                        <th className="px-3 py-2">To</th>
                        <th className="px-3 py-2">Notes</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#14f1c8]/10">
                      {detail.history.map((h) => (
                        <tr key={h.id}>
                          <td className="px-3 py-2 font-mono">{h.changed_at}</td>
                          <td className="px-3 py-2">{h.old_status ?? "-"}</td>
                          <td className="px-3 py-2 font-semibold text-[#14f1c8]">{h.new_status}</td>
                          <td className="px-3 py-2">{h.notes}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}

          {/* Alerts Table */}
          <div className="ce-card rounded-2xl overflow-hidden">
            <div className="px-4 py-2.5 border-b border-[#14f1c8]/15 text-sm font-semibold text-slate-200">
              Alerts Queue ({alerts.length}) — Click an alert to inspect above
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-[#050e10]/70 uppercase text-slate-400">
                  <tr>
                    <th className="px-3 py-2.5">Alert ID</th>
                    <th className="px-3 py-2.5">Severity</th>
                    <th className="px-3 py-2.5">Source</th>
                    <th className="px-3 py-2.5">Risk</th>
                    <th className="px-3 py-2.5">User</th>
                    <th className="px-3 py-2.5">Timestamp</th>
                    <th className="px-3 py-2.5">Status</th>
                    <th className="px-3 py-2.5">Title</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#14f1c8]/10">
                  {alerts.map((a) => (
                    <tr
                      key={a.alert_id}
                      onClick={() => setSelectedId(a.alert_id)}
                      className={`cursor-pointer transition ${
                        a.alert_id === selectedId ? "bg-[#14f1c8]/10" : "hover:bg-[#14f1c8]/[0.04]"
                      }`}
                    >
                      <td className="px-3 py-2.5 font-mono text-[#14f1c8]">{a.alert_id}</td>
                      <td className="px-3 py-2.5">
                        <SeverityBadge severity={a.severity} />
                      </td>
                      <td className="px-3 py-2.5">
                        <DatasetSourceBadge source={a.dataset_source} />
                      </td>
                      <td className="px-3 py-2.5 font-bold">{a.risk_score.toFixed(1)}</td>
                      <td className="px-3 py-2.5">{a.user_id}</td>
                      <td className="px-3 py-2.5 font-mono">{a.event_timestamp}</td>
                      <td className="px-3 py-2.5">{a.status}</td>
                      <td className="px-3 py-2.5 text-slate-200">{a.title}</td>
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
