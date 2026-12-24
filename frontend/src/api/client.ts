import type {
  AlertDetailResponse,
  AlertSummary,
  ComputerProfileDetailResponse,
  ComputerProfileSummary,
  DatabaseStatusResponse,
  DatasetSource,
  EventFilterOptions,
  GraphResponse,
  HealthResponse,
  LANLPipelineRunResponse,
  OverviewResponse,
  PaginatedEventsResponse,
  PipelineRunResponse,
  ProfileDetailResponse,
  ProfileSummary,
} from "../types/api";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errJson = await res.json();
      if (errJson?.detail) {
        detail = typeof errJson.detail === "string" ? errJson.detail : JSON.stringify(errJson.detail);
      }
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") {
      q.set(k, String(v));
    }
  }
  const s = q.toString();
  return s ? `?${s}` : "";
}

export const api = {
  health: () => request<HealthResponse>("/api/health"),

  overview: (datasetSource: DatasetSource) =>
    request<OverviewResponse>(`/api/overview${buildQuery({ dataset_source: datasetSource })}`),

  profiles: (datasetSource: DatasetSource) =>
    request<ProfileSummary[]>(`/api/profiles${buildQuery({ dataset_source: datasetSource })}`),

  profileDetail: (userId: string, datasetSource: DatasetSource) =>
    request<ProfileDetailResponse>(
      `/api/profiles/${encodeURIComponent(userId)}${buildQuery({ dataset_source: datasetSource })}`
    ),

  computers: (datasetSource: DatasetSource) =>
    request<ComputerProfileSummary[]>(`/api/computers${buildQuery({ dataset_source: datasetSource })}`),

  computerDetail: (computerId: string, datasetSource: DatasetSource) =>
    request<ComputerProfileDetailResponse>(
      `/api/computers/${encodeURIComponent(computerId)}${buildQuery({ dataset_source: datasetSource })}`
    ),

  eventFilters: (datasetSource: DatasetSource) =>
    request<EventFilterOptions>(`/api/events/filters${buildQuery({ dataset_source: datasetSource })}`),

  events: (params: {
    dataset_source: DatasetSource;
    user_id?: string;
    machine_id?: string;
    risk_level?: string;
    classification?: "all" | "anomalous" | "normal";
    start_date?: string;
    end_date?: string;
    search?: string;
    sort_by?: string;
    sort_dir?: "asc" | "desc";
    page?: number;
    page_size?: number;
  }) => request<PaginatedEventsResponse>(`/api/events${buildQuery(params)}`),

  graph: (params: {
    dataset_source: DatasetSource;
    user_id?: string;
    scope?: "anomalous" | "all";
    sequence_id?: string;
    limit?: number;
  }) => request<GraphResponse>(`/api/graph${buildQuery(params)}`),

  alerts: (params: {
    dataset_source: DatasetSource;
    status?: string;
    severity?: string;
  }) => request<AlertSummary[]>(`/api/alerts${buildQuery(params)}`),

  alertDetail: (alertId: string) =>
    request<AlertDetailResponse>(`/api/alerts/${encodeURIComponent(alertId)}`),

  updateAlertStatus: (alertId: string, status: string, notes: string) =>
    request<AlertDetailResponse>(`/api/alerts/${encodeURIComponent(alertId)}/status`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status, notes }),
    }),

  pipelineStatus: () => request<DatabaseStatusResponse>("/api/pipeline/status"),

  runDemo: (contamination: number, freezeBaseline: boolean) =>
    request<PipelineRunResponse>("/api/pipeline/demo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        contamination,
        freeze_baseline: freezeBaseline,
      }),
    }),

  runLanlBz2: (params: {
    maxRecords: number;
    chunkSize: number;
    trainRatio: number;
    contamination: number;
    freezeBaseline: boolean;
  }) =>
    request<LANLPipelineRunResponse>("/api/pipeline/lanl", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        max_records: params.maxRecords,
        chunk_size: params.chunkSize,
        train_ratio: params.trainRatio,
        contamination: params.contamination,
        freeze_baseline: params.freezeBaseline,
      }),
    }),

  uploadDataset: (params: {
    file: File;
    datasetSource: "auto" | "lanl" | "custom" | "synthetic";
    mode: "learn_and_evaluate" | "evaluate_only";
    contamination: number;
    freezeBaseline: boolean;
  }) => {
    const fd = new FormData();
    fd.append("file", params.file);
    fd.append("dataset_source", params.datasetSource);
    fd.append("mode", params.mode);
    fd.append("contamination", String(params.contamination));
    fd.append("freeze_baseline", String(params.freezeBaseline));
    return request<PipelineRunResponse>("/api/pipeline/upload", {
      method: "POST",
      body: fd,
    });
  },

  clearDatabase: (confirm: boolean) =>
    request<{ status: string; message: string }>("/api/database/clear", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ confirm }),
    }),
};
