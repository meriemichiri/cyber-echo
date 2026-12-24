"""Pydantic schemas for the CYBER ECHO FastAPI backend."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

DatasetSourceParam = Literal["all", "synthetic", "lanl", "custom"]
ClassificationParam = Literal["all", "anomalous", "normal"]
GraphScopeParam = Literal["anomalous", "all"]
UploadModeParam = Literal["learn_and_evaluate", "evaluate_only"]


class HealthResponse(BaseModel):
    status: str
    service: str
    model_present: bool
    db_path: str


class DatasetBucketSummary(BaseModel):
    dataset_source: str
    events: int = 0
    anomalies: int = 0
    users: int = 0
    machines: int = 0
    alerts: int = 0
    active_alerts: int = 0
    high_critical_alerts: int = 0
    min_timestamp: Optional[str] = None
    max_timestamp: Optional[str] = None


class TimelineBucket(BaseModel):
    hour_bucket: str
    normal: int
    anomalous: int


class SeverityCount(BaseModel):
    severity: str
    count: int


class AlertSummary(BaseModel):
    alert_id: str
    created_at: str
    event_timestamp: str
    user_id: str
    machine_id: str
    risk_score: float
    severity: str
    title: str
    explanation: str
    supporting_events: List[Dict[str, Any]]
    detection_reasons: List[str]
    recommendations: List[str]
    sequence_id: str
    status: str
    analyst_notes: str
    updated_at: str
    dataset_source: str = "synthetic"


class AlertHistoryEntry(BaseModel):
    id: int
    alert_id: str
    old_status: Optional[str] = None
    new_status: str
    notes: str
    changed_at: str


class AlertDetailResponse(BaseModel):
    alert: AlertSummary
    history: List[AlertHistoryEntry]


class AlertStatusUpdateRequest(BaseModel):
    status: str = Field(..., min_length=1)
    notes: str = ""


class OverviewKPIs(BaseModel):
    events_processed: int
    monitored_users: int
    monitored_machines: int
    anomalies_detected: int
    active_alerts: int
    high_critical_alerts: int


class OverviewResponse(BaseModel):
    dataset_source: str
    kpis: OverviewKPIs
    timeline: List[TimelineBucket]
    severity_distribution: List[SeverityCount]
    recent_alerts: List[AlertSummary]
    dataset_breakdown: Dict[str, DatasetBucketSummary]


class ProfileSummary(BaseModel):
    user_id: str
    event_count: int
    distinct_days: int
    is_mature: bool
    baseline_frozen: bool
    daily_volume_mean: float
    primary_machine: str
    top_resource: str


class EventItem(BaseModel):
    event_id: str
    timestamp: str
    user_id: str
    machine_id: str
    event_type: str
    resource: str
    action: str
    source_ip: str
    status: str
    ml_score: float
    rule_score: float
    correlation_score: float
    risk_score: float
    risk_level: str
    is_anomaly: bool
    detection_reasons: List[str]
    sequence_id: str
    dataset_source: str = "synthetic"


class ProfileDetailResponse(BaseModel):
    user_id: str
    event_count: int
    distinct_days: int
    is_mature: bool
    baseline_frozen: bool
    daily_volume_mean: float
    hour_distribution: List[Dict[str, Any]]
    resource_frequencies: List[Dict[str, Any]]
    machine_frequencies: List[Dict[str, Any]]
    event_type_frequencies: List[Dict[str, Any]]
    recent_events: List[EventItem]


class ComputerProfileSummary(BaseModel):
    computer_id: str
    event_count: int
    distinct_users: int
    distinct_days: int
    daily_volume_mean: float
    top_user: str


class ComputerProfileDetailResponse(BaseModel):
    computer_id: str
    event_count: int
    distinct_users: int
    distinct_days: int
    daily_volume_mean: float
    hour_distribution: List[Dict[str, Any]]
    user_frequencies: List[Dict[str, Any]]
    recent_events: List[EventItem]


class PaginatedEventsResponse(BaseModel):
    items: List[EventItem]
    total: int
    anomalous_count: int
    normal_count: int
    page: int
    page_size: int
    total_pages: int


class EventFilterOptions(BaseModel):
    users: List[str]
    machines: List[str]
    severities: List[str]
    min_date: Optional[str] = None
    max_date: Optional[str] = None


class GraphNode(BaseModel):
    id: str
    type: str
    position: Dict[str, float]
    data: Dict[str, Any]


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    label: Optional[str] = None
    data: Dict[str, Any] = Field(default_factory=dict)


class GraphStats(BaseModel):
    user: int
    machine: int
    resource: int
    event: int
    anomalous_events: int
    total_nodes: int
    total_edges: int


class GraphResponse(BaseModel):
    nodes: List[GraphNode]
    edges: List[GraphEdge]
    stats: GraphStats
    users: List[str]
    sequences: List[str]


class DemoRunRequest(BaseModel):
    contamination: float = Field(default=0.05, ge=0.01, le=0.20)
    freeze_baseline: bool = True


class PipelineRunResponse(BaseModel):
    events_processed: int
    anomalies_detected: int
    alerts_generated: int
    dataset_source: str
    dataset_adapter: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)
    message: str
    report_id: Optional[str] = None
    pdf_url: Optional[str] = None
    distinct_users: int = 0
    distinct_computers: int = 0
    anomaly_distribution: Dict[str, int] = Field(default_factory=dict)
    top_alerts: List[AlertSummary] = Field(default_factory=list)


class LANLRunRequest(BaseModel):
    max_records: int = Field(default=50000, ge=100, le=500000)
    chunk_size: int = Field(default=25000, ge=1000, le=100000)
    train_ratio: float = Field(default=0.70, ge=0.50, le=0.90)
    contamination: float = Field(default=0.05, ge=0.01, le=0.20)
    freeze_baseline: bool = True


class LANLPipelineRunResponse(PipelineRunResponse):
    valid_records: int
    invalid_records: int
    chunks_processed: int
    train_events: int = 0
    test_events: int = 0
    train_period: Dict[str, str]
    test_period: Dict[str, str]
    ground_truth_available: bool = False


class PipelineRunRecord(BaseModel):
    run_id: str
    timestamp: str
    events_processed: int
    anomalies_detected: int
    alerts_generated: int
    mode: str
    notes: str
    dataset_source: str = "synthetic"


class DatabaseStatusResponse(BaseModel):
    stored_events: int
    model_present: bool
    model_name: str
    lanl_bz2_present: bool = False
    lanl_bz2_path: str = ""
    dataset_summary: Dict[str, DatasetBucketSummary]
    recent_runs: List[PipelineRunRecord]


class ClearDatabaseRequest(BaseModel):
    confirm: bool = False
