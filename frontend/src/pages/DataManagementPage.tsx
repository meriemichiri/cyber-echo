import { useEffect, useState } from "react";
import { Download, ExternalLink, FileText, Play, Trash2, Upload } from "lucide-react";
import { api } from "../api/client";
import {
  DatasetSourceBadge,
  ErrorBanner,
  LoadingState,
  SeverityBadge,
} from "../components/StatusViews";
import type {
  DatabaseStatusResponse,
  LANLPipelineRunResponse,
  PipelineRunResponse,
} from "../types/api";

export function DataManagementPage({
  refreshTick,
  onPipelineCompleted,
}: {
  refreshTick: number;
  onPipelineCompleted: () => void;
}) {
  const [status, setStatus] = useState<DatabaseStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<PipelineRunResponse | null>(null);

  // Demo controls
  const [contamination, setContamination] = useState(0.05);
  const [freezeBaseline, setFreezeBaseline] = useState(true);
  const [runningDemo, setRunningDemo] = useState(false);

  // Real LANL BZ2 controls
  const [lanlMaxRecords, setLanlMaxRecords] = useState(50000);
  const [runningLanl, setRunningLanl] = useState(false);
  const [lanlReport, setLanlReport] = useState<LANLPipelineRunResponse | null>(null);

  // Upload controls
  const [file, setFile] = useState<File | null>(null);
  const [uploadSource, setUploadSource] = useState<"auto" | "lanl" | "custom" | "synthetic">("auto");
  const [uploadMode, setUploadMode] = useState<"learn_and_evaluate" | "evaluate_only">("learn_and_evaluate");
  const [uploading, setUploading] = useState(false);

  // Clear DB controls
  const [confirmClear, setConfirmClear] = useState(false);
  const [clearing, setClearing] = useState(false);

  const loadStatus = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.pipelineStatus();
      setStatus(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load database status");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadStatus();
  }, [refreshTick]);

  const handleRunDemo = async () => {
    setRunningDemo(true);
    setError(null);
    setFeedback(null);
    setLanlReport(null);
    try {
      const res = await api.runDemo(contamination, freezeBaseline);
      setFeedback(res);
      onPipelineCompleted();
      await loadStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run demo pipeline");
    } finally {
      setRunningDemo(false);
    }
  };

  const handleRunLanlLocal = async () => {
    setRunningLanl(true);
    setError(null);
    setFeedback(null);
    setLanlReport(null);
    try {
      const res = await api.runLanlBz2({
        maxRecords: lanlMaxRecords,
        chunkSize: 25000,
        trainRatio: 0.7,
        contamination,
        freezeBaseline,
      });
      setLanlReport(res);
      setFeedback(res);
      onPipelineCompleted();
      await loadStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run LANL BZ2 pipeline");
    } finally {
      setRunningLanl(false);
    }
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setError(null);
    setFeedback(null);
    try {
      const res = await api.uploadDataset({
        file,
        datasetSource: uploadSource,
        mode: uploadMode,
        contamination,
        freezeBaseline,
      });
      setFeedback(res);
      setFile(null);
      onPipelineCompleted();
      await loadStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to ingest uploaded dataset");
    } finally {
      setUploading(false);
    }
  };

  const handleClear = async () => {
    if (!confirmClear) return;
    setClearing(true);
    setError(null);
    setFeedback(null);
    try {
      await api.clearDatabase(true);
      setConfirmClear(false);
      onPipelineCompleted();
      await loadStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to clear database");
    } finally {
      setClearing(false);
    }
  };

  if (loading && !status) return <LoadingState label="Loading pipeline and database status..." />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Data Management &amp; Pipeline Control</h1>
        <p className="text-sm text-slate-400 mt-1">
          Run the synthetic demonstration scenario, import real LANL / CIC-IDS2017 / TON_IoT / custom CSV &amp; JSON logs, and manage SQLite storage.
        </p>
      </div>

      {error && <ErrorBanner message={error} onRetry={loadStatus} />}

      {feedback && (
        <div className="ce-card-featured rounded-2xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <FileText className="w-4 h-4 text-[#14f1c8]" />
                <span className="text-sm font-bold text-white">Pipeline Execution Report</span>
                <DatasetSourceBadge source={feedback.dataset_source} />
                {feedback.report_id && (
                  <code className="text-[11px] px-2 py-0.5 rounded bg-[#050e10] border border-[#14f1c8]/25 text-[#14f1c8]">
                    {feedback.report_id}
                  </code>
                )}
              </div>
              <p className="text-xs text-emerald-100/90">{feedback.message}</p>
              {feedback.dataset_adapter && (
                <div className="text-[11px] text-slate-400">Adapter: {feedback.dataset_adapter}</div>
              )}
            </div>

            {feedback.pdf_url && (
              <div className="flex items-center gap-2 shrink-0">
                <a
                  href={feedback.pdf_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-[#081618] hover:bg-[#0d2225] text-emerald-100 border border-[#14f1c8]/30 transition"
                >
                  <ExternalLink className="w-3.5 h-3.5 text-[#14f1c8]" />
                  <span>Open PDF</span>
                </a>
                <a
                  href={feedback.pdf_url}
                  download={`cyber_echo_${feedback.report_id ?? "report"}.pdf`}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold bg-[#14f1c8]/20 hover:bg-[#14f1c8]/30 text-[#14f1c8] border border-[#14f1c8]/45 transition"
                >
                  <Download className="w-3.5 h-3.5" />
                  <span>Download PDF Report</span>
                </a>
              </div>
            )}
          </div>

          <div className="grid grid-cols-2 md:grid-cols-5 gap-3 text-xs pt-2 border-t border-[#14f1c8]/15">
            <div>
              <div className="text-slate-400">Events Evaluated</div>
              <div className="text-sm font-bold text-white">{feedback.events_processed.toLocaleString()}</div>
            </div>
            <div>
              <div className="text-slate-400">Anomalies Detected</div>
              <div className="text-sm font-bold text-[#14f1c8]">{feedback.anomalies_detected.toLocaleString()}</div>
            </div>
            <div>
              <div className="text-slate-400">Alerts Generated</div>
              <div className="text-sm font-bold text-amber-300">{feedback.alerts_generated.toLocaleString()}</div>
            </div>
            <div>
              <div className="text-slate-400">Distinct Users</div>
              <div className="text-sm font-bold text-white">{feedback.distinct_users ?? "-"}</div>
            </div>
            <div>
              <div className="text-slate-400">Distinct Computers</div>
              <div className="text-sm font-bold text-white">{feedback.distinct_computers ?? "-"}</div>
            </div>
          </div>

          {feedback.anomaly_distribution && Object.keys(feedback.anomaly_distribution).length > 0 && (
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="text-slate-400">Severity Breakdown:</span>
              {Object.entries(feedback.anomaly_distribution).map(([sev, cnt]) => (
                <span key={sev} className="inline-flex items-center gap-1.5">
                  <SeverityBadge severity={sev} />
                  <strong className="text-emerald-50">{cnt}</strong>
                </span>
              ))}
            </div>
          )}

          {feedback.top_alerts && feedback.top_alerts.length > 0 && (
            <div className="pt-2 border-t border-[#14f1c8]/15">
              <div className="text-xs font-semibold text-slate-300 mb-2">
                Top Security Indicators Included in PDF ({feedback.top_alerts.length})
              </div>
              <div className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
                {feedback.top_alerts.slice(0, 5).map((a) => (
                  <div
                    key={a.alert_id}
                    className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 rounded-xl bg-[#050e10]/80 border border-[#14f1c8]/10 text-xs"
                  >
                    <div className="flex items-center gap-2">
                      <SeverityBadge severity={a.severity} />
                      <span className="font-medium text-emerald-50">{a.title}</span>
                    </div>
                    <span className="font-mono text-[11px] text-[#14f1c8]">
                      Risk {a.risk_score.toFixed(1)}/100 • {a.user_id}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {feedback.warnings.length > 0 && (
            <ul className="list-disc list-inside text-xs text-amber-300 space-y-0.5">
              {feedback.warnings.map((w, i) => (
                <li key={i}>{w}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      {/* One-click Demo */}
      <div className="ce-card rounded-2xl p-5 space-y-4">
        <h2 className="text-base font-semibold text-white">One-Click Synthetic Demonstration Scenario</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-center">
          <div>
            <label className="block text-xs text-slate-400 mb-1">
              Isolation Forest Contamination: <strong>{contamination.toFixed(2)}</strong>
            </label>
            <input
              type="range"
              min={0.01}
              max={0.2}
              step={0.01}
              value={contamination}
              onChange={(e) => setContamination(parseFloat(e.target.value))}
              className="w-full accent-[#14f1c8]"
            />
          </div>

          <label className="flex items-center gap-2 text-sm text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={freezeBaseline}
              onChange={(e) => setFreezeBaseline(e.target.checked)}
              className="rounded border-slate-700 accent-[#14f1c8]"
            />
            Freeze Behavioral Baseline During Evaluation
          </label>

          <button
            onClick={handleRunDemo}
            disabled={runningDemo}
            className="flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-[#14f1c8]/15 hover:bg-[#14f1c8]/25 border border-[#14f1c8]/40 disabled:opacity-50 text-sm font-semibold text-[#14f1c8] transition cursor-pointer"
          >
            <Play className="w-4 h-4" />
            <span>{runningDemo ? "Running Demo Pipeline..." : "Load Demo & Run Pipeline"}</span>
          </button>
        </div>
      </div>

      {/* Real LANL BZ2 Streaming Section */}
      <div className="ce-card-featured rounded-2xl p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="flex items-center gap-2">
              <DatasetSourceBadge source="lanl" />
              <h2 className="text-base font-semibold text-slate-100">
                Real LANL Authentication Dataset (lanl-auth-dataset-1-00.bz2)
              </h2>
            </div>
            <p className="text-xs text-slate-400 mt-1">
              Streams compressed BZ2 records in chunks (70% chronological baseline / 30% test split). No ground-truth attack labels exist; anomalies are behavioral indicators.
            </p>
          </div>
          <span
            className={`text-xs px-2.5 py-1 rounded-full border ${
              status?.lanl_bz2_present
                ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/35"
                : "bg-slate-800 text-slate-400 border-slate-700"
            }`}
          >
            {status?.lanl_bz2_present ? "BZ2 File Detected in data/raw/" : "Place BZ2 in data/raw/ or Upload Below"}
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-center">
          <div>
            <label className="block text-xs text-slate-400 mb-1">
              Max Streamed Records (RAM-safe): <strong>{lanlMaxRecords.toLocaleString()}</strong>
            </label>
            <input
              type="range"
              min={5000}
              max={200000}
              step={5000}
              value={lanlMaxRecords}
              onChange={(e) => setLanlMaxRecords(parseInt(e.target.value, 10))}
              className="w-full accent-violet-500"
            />
          </div>
          <div className="text-xs text-slate-400">
            Expected path: <code className="text-violet-300">data/raw/lanl-auth-dataset-1-00.bz2</code>
          </div>
          <button
            onClick={handleRunLanlLocal}
            disabled={runningLanl || !status?.lanl_bz2_present}
            className="flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-500/20 hover:bg-emerald-500/30 border border-emerald-400/40 disabled:opacity-45 text-sm font-semibold text-emerald-200 transition cursor-pointer"
          >
            <Play className="w-4 h-4" />
            <span>{runningLanl ? "Streaming LANL BZ2..." : "Stream & Evaluate Local LANL BZ2"}</span>
          </button>
        </div>

        {lanlReport && (
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3 pt-2 border-t border-slate-800 text-xs">
            <div>
              <span className="text-slate-400">Valid / Invalid:</span>{" "}
              <strong>{lanlReport.valid_records.toLocaleString()} / {lanlReport.invalid_records}</strong>
            </div>
            <div>
              <span className="text-slate-400">Users / Computers:</span>{" "}
              <strong>{lanlReport.distinct_users} / {lanlReport.distinct_computers}</strong>
            </div>
            <div>
              <span className="text-slate-400">Train Period:</span>{" "}
              <strong>{lanlReport.train_period.start} → {lanlReport.train_period.end}</strong>
            </div>
            <div>
              <span className="text-slate-400">Test Period:</span>{" "}
              <strong>{lanlReport.test_period.start} → {lanlReport.test_period.end}</strong>
            </div>
            <div>
              <span className="text-slate-400">Anomalies:</span>{" "}
              <strong className="text-red-400">{lanlReport.anomalies_detected}</strong>
            </div>
          </div>
        )}
      </div>

      {/* Upload CSV / JSON / LANL */}
      <form onSubmit={handleUpload} className="bg-slate-900/70 border border-slate-800 rounded-xl p-5 space-y-4">
        <h2 className="text-base font-semibold text-slate-100">
          Import Real LANL (.bz2 / .csv), CIC-IDS2017, TON_IoT, or Custom CSV / JSON Logs
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs text-slate-400 mb-1">Security Log File (.bz2, .csv, or .json)</label>
            <input
              type="file"
              accept=".bz2,.csv,.json"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="block w-full text-xs text-slate-300 file:mr-3 file:py-2 file:px-3 file:rounded-lg file:border-0 file:bg-slate-800 file:text-slate-200 hover:file:bg-slate-700"
            />
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Dataset Origin Tag</label>
            <select
              value={uploadSource}
              onChange={(e) =>
                setUploadSource(e.target.value as "auto" | "lanl" | "custom" | "synthetic")
              }
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-2 text-sm"
            >
              <option value="auto">Auto-detect (LANL vs Custom)</option>
              <option value="lanl">Real LANL Dataset</option>
              <option value="custom">Custom Dataset</option>
              <option value="synthetic">Synthetic Test Data</option>
            </select>
          </div>

          <div>
            <label className="block text-xs text-slate-400 mb-1">Pipeline Action</label>
            <select
              value={uploadMode}
              onChange={(e) =>
                setUploadMode(e.target.value as "learn_and_evaluate" | "evaluate_only")
              }
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-2 text-sm"
            >
              <option value="learn_and_evaluate">Learn baseline + Train model + Evaluate</option>
              <option value="evaluate_only">Evaluate against existing profiles &amp; model</option>
            </select>
          </div>
        </div>

        <button
          type="submit"
          disabled={!file || uploading}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#0c2426] hover:bg-[#113134] border border-[#14f1c8]/35 disabled:opacity-50 text-sm font-semibold text-[#14f1c8] transition cursor-pointer"
        >
          <Upload className="w-4 h-4" />
          <span>{uploading ? "Ingesting & Running Pipeline..." : "Upload & Run Detection Pipeline"}</span>
        </button>
      </form>

      {/* Database & Model Status */}
      {status && (
        <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-5 space-y-4">
          <h2 className="text-base font-semibold text-slate-100">Database &amp; Model Status</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="space-y-2 text-sm text-slate-300">
              <div>
                Stored Events (Total): <strong>{status.stored_events.toLocaleString()}</strong>
              </div>
              <div>
                Trained Model Present:{" "}
                <strong>{status.model_present ? "Yes" : "No"}</strong>{" "}
                <code className="text-xs text-sky-300">({status.model_name})</code>
              </div>
              <div className="flex flex-wrap gap-2 pt-1">
                {Object.values(status.dataset_summary).map((b) => (
                  <div
                    key={b.dataset_source}
                    className="px-3 py-1.5 rounded-lg bg-slate-950 border border-slate-800 text-xs flex items-center gap-2"
                  >
                    <DatasetSourceBadge source={b.dataset_source} />
                    <span>{b.events} events / {b.anomalies} anomalies</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="space-y-3 border-t md:border-t-0 md:border-l border-slate-800 pt-3 md:pt-0 md:pl-4">
              <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={confirmClear}
                  onChange={(e) => setConfirmClear(e.target.checked)}
                  className="rounded border-slate-700 accent-red-500"
                />
                I confirm I want to delete all stored events, profiles, and alerts
              </label>
              <button
                onClick={handleClear}
                disabled={!confirmClear || clearing}
                className="inline-flex items-center gap-2 px-3 py-2 rounded-lg bg-red-600/80 hover:bg-red-600 disabled:opacity-40 text-xs font-semibold text-white cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5" />
                <span>{clearing ? "Clearing..." : "Clear Database"}</span>
              </button>
            </div>
          </div>

          {status.recent_runs.length > 0 && (
            <div className="pt-2">
              <h3 className="text-sm font-semibold text-slate-200 mb-2">Recent Pipeline Runs</h3>
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-950/60 uppercase text-slate-400">
                    <tr>
                      <th className="px-3 py-2">Run ID</th>
                      <th className="px-3 py-2">Timestamp</th>
                      <th className="px-3 py-2">Source</th>
                      <th className="px-3 py-2">Mode</th>
                      <th className="px-3 py-2">Events</th>
                      <th className="px-3 py-2">Anomalies</th>
                      <th className="px-3 py-2">Alerts</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {status.recent_runs.map((r) => (
                      <tr key={r.run_id}>
                        <td className="px-3 py-2 font-mono text-sky-300">{r.run_id}</td>
                        <td className="px-3 py-2 font-mono">{r.timestamp}</td>
                        <td className="px-3 py-2">
                          <DatasetSourceBadge source={r.dataset_source} />
                        </td>
                        <td className="px-3 py-2">{r.mode}</td>
                        <td className="px-3 py-2">{r.events_processed}</td>
                        <td className="px-3 py-2">{r.anomalies_detected}</td>
                        <td className="px-3 py-2">{r.alerts_generated}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
