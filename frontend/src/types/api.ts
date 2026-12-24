export type DatasetSource = "all" | "synthetic" | "lanl" | "custom";
export type PageKey =
  | "overview"
  | "behavioral-memory"
  | "anomaly-detection"
  | "cyber-echo-graph"
  | "alerts-investigation"
  | "data-management";

export interface HealthResponse {
  status: string;
  service: string;
  model_present: boolean;
  db_path: string;
}

export interface DatasetBucketSummary {
  dataset_source: string;
  events: number;
  anomalies: number;
  users: number;
  machines: number;
  alerts: number;
  active_alerts: number;
  high_critical_alerts: number;
  min_timestamp: string | null;
  max_timestamp: string | null;
}

export interface TimelineBucket {
  hour_bucket: string;
  normal: number;
  anomalous: number;
}

export interface SeverityCount {
  severity: string;
  count: number;
}

export interface AlertSummary {
  alert_id: string;
  created_at: string;
  event_timestamp: string;
  user_id: string;
  machine_id: string;
  risk_score: number;
  severity: string;
  title: string;
  explanation: string;
  supporting_events: Record<string, unknown>[];
  detection_reasons: string[];
  recommendations: string[];
  sequence_id: string;
  status: string;
  analyst_notes: string;
  updated_at: string;
  dataset_source: string;
}

export interface AlertHistoryEntry {
  id: number;
  alert_id: string;
  old_status: string | null;
  new_status: string;
  notes: string;
  changed_at: string;
}

export interface AlertDetailResponse {
  alert: AlertSummary;
  history: AlertHistoryEntry[];
}

export interface OverviewKPIs {
  events_processed: number;
  monitored_users: number;
  monitored_machines: number;
  anomalies_detected: number;
  active_alerts: number;
  high_critical_alerts: number;
}

export interface OverviewResponse {
  dataset_source: string;
  kpis: OverviewKPIs;
  timeline: TimelineBucket[];
  severity_distribution: SeverityCount[];
  recent_alerts: AlertSummary[];
  dataset_breakdown: Record<string, DatasetBucketSummary>;
}

export interface ProfileSummary {
  user_id: string;
  event_count: number;
  distinct_days: number;
  is_mature: boolean;
  baseline_frozen: boolean;
  daily_volume_mean: number;
  primary_machine: string;
  top_resource: string;
}

export interface EventItem {
  event_id: string;
  timestamp: string;
  user_id: string;
  machine_id: string;
  event_type: string;
  resource: string;
  action: string;
  source_ip: string;
  status: string;
  ml_score: number;
  rule_score: number;
  correlation_score: number;
  risk_score: number;
  risk_level: string;
  is_anomaly: boolean;
  detection_reasons: string[];
  sequence_id: string;
  dataset_source: string;
}

export interface ProfileDetailResponse {
  user_id: string;
  event_count: number;
  distinct_days: number;
  is_mature: boolean;
  baseline_frozen: boolean;
  daily_volume_mean: number;
  hour_distribution: { hour: number; probability: number }[];
  resource_frequencies: { resource: string; frequency: number }[];
  machine_frequencies: { machine_id: string; share: number }[];
  event_type_frequencies: { event_type: string; share: number }[];
  recent_events: EventItem[];
}

export interface PaginatedEventsResponse {
  items: EventItem[];
  total: number;
  anomalous_count: number;
  normal_count: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface EventFilterOptions {
  users: string[];
  machines: string[];
  severities: string[];
  min_date: string | null;
  max_date: string | null;
}

export interface GraphNodeData {
  node_id: string;
  node_type: "user" | "machine" | "resource" | "event";
  label: string;
  event_id?: string | null;
  user_id?: string | null;
  machine_id?: string | null;
  resource?: string | null;
  event_type?: string | null;
  timestamp?: string | null;
  risk_score: number;
  is_anomaly: boolean;
  sequence_id: string;
}

export interface GraphNode {
  id: string;
  type: string;
  position: { x: number; y: number };
  data: GraphNodeData;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  label?: string;
  data: { relation: string };
}

export interface GraphStats {
  user: number;
  machine: number;
  resource: number;
  event: number;
  anomalous_events: number;
  total_nodes: number;
  total_edges: number;
}

export interface GraphResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
  stats: GraphStats;
  users: string[];
  sequences: string[];
}

export interface PipelineRunResponse {
  events_processed: number;
  anomalies_detected: number;
  alerts_generated: number;
  dataset_source: string;
  dataset_adapter?: string | null;
  warnings: string[];
  message: string;
  report_id?: string | null;
  pdf_url?: string | null;
  distinct_users?: number;
  distinct_computers?: number;
  anomaly_distribution?: Record<string, number>;
  top_alerts?: AlertSummary[];
}

export interface PipelineRunRecord {
  run_id: string;
  timestamp: string;
  events_processed: number;
  anomalies_detected: number;
  alerts_generated: number;
  mode: string;
  notes: string;
  dataset_source: string;
}

export interface DatabaseStatusResponse {
  stored_events: number;
  model_present: boolean;
  model_name: string;
  lanl_bz2_present: boolean;
  lanl_bz2_path: string;
  dataset_summary: Record<string, DatasetBucketSummary>;
  recent_runs: PipelineRunRecord[];
}

export interface ComputerProfileSummary {
  computer_id: string;
  event_count: number;
  distinct_users: number;
  distinct_days: number;
  daily_volume_mean: number;
  top_user: string;
}

export interface ComputerProfileDetailResponse {
  computer_id: string;
  event_count: number;
  distinct_users: number;
  distinct_days: number;
  daily_volume_mean: number;
  hour_distribution: { hour: number; probability: number }[];
  user_frequencies: { user_id: string; share: number }[];
  recent_events: EventItem[];
}

export interface LANLPipelineRunResponse extends PipelineRunResponse {
  valid_records: number;
  invalid_records: number;
  chunks_processed: number;
  train_events?: number;
  test_events?: number;
  distinct_users: number;
  distinct_computers: number;
  train_period: { start: string; end: string };
  test_period: { start: string; end: string };
  anomaly_distribution: Record<string, number>;
  ground_truth_available: boolean;
}
