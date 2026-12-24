"""FastAPI REST API for CYBER ECHO — exposing existing Python AI & cybersecurity modules."""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import networkx as nx
import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from backend.schemas import (
    AlertDetailResponse,
    AlertStatusUpdateRequest,
    AlertSummary,
    ClassificationParam,
    ClearDatabaseRequest,
    ComputerProfileDetailResponse,
    ComputerProfileSummary,
    DatabaseStatusResponse,
    DatasetBucketSummary,
    DatasetSourceParam,
    DemoRunRequest,
    EventFilterOptions,
    EventItem,
    GraphEdge,
    GraphNode,
    GraphResponse,
    GraphScopeParam,
    GraphStats,
    HealthResponse,
    LANLPipelineRunResponse,
    LANLRunRequest,
    OverviewKPIs,
    OverviewResponse,
    PaginatedEventsResponse,
    PipelineRunResponse,
    ProfileDetailResponse,
    ProfileSummary,
    SeverityCount,
    TimelineBucket,
    UploadModeParam,
)
from config.settings import (
    ALERT_STATUSES,
    BASE_DIR,
    DEFAULT_DB_PATH,
    DEFAULT_LANL_BZ2_PATH,
    DEFAULT_MODEL_PATH,
    ML_CONFIG,
)
from database.db import (
    clear_all_data,
    get_alert_by_id,
    get_alert_history,
    get_connection,
    get_dataset_summary,
    get_pipeline_runs,
    init_db,
    load_alerts,
    load_all_computer_profiles,
    load_all_profiles,
    load_events,
    query_events_paginated,
    update_alert_status,
)
from modules.correlation.event_graph import build_event_graph, summarize_graph
from modules.ingestion.loader import ingest_events
from modules.ingestion.validator import validate_upload_file
from modules.pipeline import CyberEchoPipeline
from modules.reporting.pdf_report import generate_pipeline_pdf_report


def create_app(
    db_path: Path = DEFAULT_DB_PATH,
    model_path: Path = DEFAULT_MODEL_PATH,
    reports_dir: Path = BASE_DIR / "reports",
) -> FastAPI:
    """Create and configure the CYBER ECHO FastAPI application."""
    app = FastAPI(
        title="CYBER ECHO API",
        description="Behavioral Memory, Isolation Forest ML, and NetworkX Correlation API",
        version="2.0.0",
    )

    app.state.db_path = Path(db_path)
    app.state.model_path = Path(model_path)
    app.state.reports_dir = Path(reports_dir)

    cors_raw = os.getenv(
        "CYBER_ECHO_CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000",
    )
    origins = [o.strip() for o in cors_raw.split(",") if o.strip()]

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    init_db(app.state.db_path)

    def _db() -> Path:
        return Path(app.state.db_path)

    def _model() -> Path:
        return Path(app.state.model_path)

    def _reports_dir() -> Path:
        return Path(app.state.reports_dir)

    def _build_pdf_for_run(report_data: Dict[str, Any], alerts: List[Dict[str, Any]]) -> tuple[str, str]:
        report_id = f"RPT-{uuid.uuid4().hex[:8].upper()}"
        report_data["report_id"] = report_id
        pdf_path = _reports_dir() / f"{report_id}.pdf"
        generate_pipeline_pdf_report(report_data=report_data, alerts=alerts, output_path=pdf_path)
        return report_id, f"/api/reports/{report_id}/pdf"

    def _normalize_alerts_for_schema(alerts: List[Dict[str, Any]]) -> List[AlertSummary]:
        out: List[AlertSummary] = []
        for a in alerts[:10]:
            item = {
                **a,
                "updated_at": a.get("updated_at") or a.get("created_at", ""),
                "dataset_source": a.get("dataset_source", "synthetic"),
            }
            out.append(AlertSummary(**item))
        return out

    @app.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            service="CYBER ECHO FastAPI Backend",
            model_present=_model().exists(),
            db_path=str(_db()),
        )

    @app.get("/api/datasets/summary", response_model=Dict[str, DatasetBucketSummary])
    def datasets_summary() -> Dict[str, DatasetBucketSummary]:
        raw = get_dataset_summary(db_path=_db())
        return {k: DatasetBucketSummary(**v) for k, v in raw.items()}

    @app.get("/api/overview", response_model=OverviewResponse)
    def overview(
        dataset_source: DatasetSourceParam = Query(default="all"),
    ) -> OverviewResponse:
        dbp = _db()
        init_db(dbp)
        clauses: List[str] = []
        params: List[Any] = []
        if dataset_source != "all":
            clauses.append("COALESCE(dataset_source, 'synthetic') = ?")
            params.append(dataset_source)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with get_connection(dbp) as conn:
            kpi_row = conn.execute(
                f"""
                SELECT
                    COUNT(*) AS events_processed,
                    COUNT(DISTINCT user_id) AS monitored_users,
                    COUNT(DISTINCT machine_id) AS monitored_machines,
                    SUM(CASE WHEN is_anomaly = 1 THEN 1 ELSE 0 END) AS anomalies_detected
                FROM events {where};
                """,
                params,
            ).fetchone()

            timeline_rows = conn.execute(
                f"""
                SELECT
                    substr(timestamp, 1, 13) || ':00' AS hour_bucket,
                    SUM(CASE WHEN is_anomaly = 0 THEN 1 ELSE 0 END) AS normal_cnt,
                    SUM(CASE WHEN is_anomaly = 1 THEN 1 ELSE 0 END) AS anom_cnt
                FROM events {where}
                GROUP BY substr(timestamp, 1, 13)
                ORDER BY hour_bucket ASC;
                """,
                params,
            ).fetchall()

        alerts = load_alerts(
            db_path=dbp,
            dataset_source=None if dataset_source == "all" else dataset_source,
        )
        active_alerts = [a for a in alerts if a["status"] in ("New", "Under investigation")]
        high_crit = [a for a in active_alerts if a["severity"] in ("High", "Critical")]

        sev_map: Dict[str, int] = {}
        for a in alerts:
            sev = a["severity"]
            sev_map[sev] = sev_map.get(sev, 0) + 1
        sev_order = ["Critical", "High", "Medium", "Low"]
        sev_dist = [
            SeverityCount(severity=s, count=sev_map[s]) for s in sev_order if s in sev_map
        ]

        breakdown_raw = get_dataset_summary(db_path=dbp)
        breakdown = {k: DatasetBucketSummary(**v) for k, v in breakdown_raw.items()}

        return OverviewResponse(
            dataset_source=dataset_source,
            kpis=OverviewKPIs(
                events_processed=int(kpi_row["events_processed"] or 0),
                monitored_users=int(kpi_row["monitored_users"] or 0),
                monitored_machines=int(kpi_row["monitored_machines"] or 0),
                anomalies_detected=int(kpi_row["anomalies_detected"] or 0),
                active_alerts=len(active_alerts),
                high_critical_alerts=len(high_crit),
            ),
            timeline=[
                TimelineBucket(
                    hour_bucket=str(r["hour_bucket"]),
                    normal=int(r["normal_cnt"] or 0),
                    anomalous=int(r["anom_cnt"] or 0),
                )
                for r in timeline_rows
            ],
            severity_distribution=sev_dist,
            recent_alerts=[AlertSummary(**a) for a in alerts[:5]],
            dataset_breakdown=breakdown,
        )

    @app.get("/api/profiles", response_model=List[ProfileSummary])
    def list_profiles(
        dataset_source: DatasetSourceParam = Query(default="all"),
    ) -> List[ProfileSummary]:
        raw = load_all_profiles(
            db_path=_db(),
            dataset_source=None if dataset_source == "all" else dataset_source,
        )
        summaries: List[ProfileSummary] = []
        for uid, prof in sorted(raw.items()):
            if uid == "__global_fallback__":
                continue
            top_mach = sorted(
                prof.get("machine_frequencies", {}).items(), key=lambda x: x[1], reverse=True
            )
            top_res = sorted(
                prof.get("resource_frequencies", {}).items(), key=lambda x: x[1], reverse=True
            )
            summaries.append(
                ProfileSummary(
                    user_id=uid,
                    event_count=int(prof.get("event_count", 0)),
                    distinct_days=int(prof.get("distinct_days", 0)),
                    is_mature=bool(prof.get("is_mature", False)),
                    baseline_frozen=bool(prof.get("baseline_frozen", False)),
                    daily_volume_mean=round(float(prof.get("daily_volume_mean", 0.0)), 2),
                    primary_machine=top_mach[0][0] if top_mach else "-",
                    top_resource=top_res[0][0] if top_res else "-",
                )
            )
        return summaries

    @app.get("/api/profiles/{user_id}", response_model=ProfileDetailResponse)
    def get_profile_detail(
        user_id: str,
        dataset_source: DatasetSourceParam = Query(default="all"),
    ) -> ProfileDetailResponse:
        dbp = _db()
        raw = load_all_profiles(db_path=dbp)
        if user_id not in raw or user_id == "__global_fallback__":
            raise HTTPException(status_code=404, detail=f"Profile for user '{user_id}' not found.")

        prof = raw[user_id]
        hour_dist = prof.get("hour_distribution", {})
        hours = [{"hour": h, "probability": round(float(hour_dist.get(str(h), 0.0)), 4)} for h in range(24)]

        res_freq = sorted(
            [{"resource": k, "frequency": round(float(v), 4)} for k, v in prof.get("resource_frequencies", {}).items()],
            key=lambda x: x["frequency"],
            reverse=True,
        )[:12]
        mach_freq = sorted(
            [{"machine_id": k, "share": round(float(v), 4)} for k, v in prof.get("machine_frequencies", {}).items()],
            key=lambda x: x["share"],
            reverse=True,
        )
        evt_freq = sorted(
            [{"event_type": k, "share": round(float(v), 4)} for k, v in prof.get("event_type_frequencies", {}).items()],
            key=lambda x: x["share"],
            reverse=True,
        )

        recent = query_events_paginated(
            db_path=dbp,
            dataset_source=None if dataset_source == "all" else dataset_source,
            user_id=user_id,
            sort_by="timestamp",
            sort_dir="desc",
            page=1,
            page_size=30,
        )

        return ProfileDetailResponse(
            user_id=user_id,
            event_count=int(prof.get("event_count", 0)),
            distinct_days=int(prof.get("distinct_days", 0)),
            is_mature=bool(prof.get("is_mature", False)),
            baseline_frozen=bool(prof.get("baseline_frozen", False)),
            daily_volume_mean=round(float(prof.get("daily_volume_mean", 0.0)), 2),
            hour_distribution=hours,
            resource_frequencies=res_freq,
            machine_frequencies=mach_freq,
            event_type_frequencies=evt_freq,
            recent_events=[EventItem(**item) for item in recent["items"]],
        )

    @app.get("/api/computers", response_model=List[ComputerProfileSummary])
    def list_computers(
        dataset_source: DatasetSourceParam = Query(default="all"),
    ) -> List[ComputerProfileSummary]:
        raw = load_all_computer_profiles(
            db_path=_db(),
            dataset_source=None if dataset_source == "all" else dataset_source,
        )
        summaries: List[ComputerProfileSummary] = []
        for cid, prof in sorted(raw.items()):
            top_users = sorted(
                prof.get("user_frequencies", {}).items(), key=lambda x: x[1], reverse=True
            )
            summaries.append(
                ComputerProfileSummary(
                    computer_id=cid,
                    event_count=int(prof.get("event_count", 0)),
                    distinct_users=int(prof.get("distinct_users", 0)),
                    distinct_days=int(prof.get("distinct_days", 0)),
                    daily_volume_mean=round(float(prof.get("daily_volume_mean", 0.0)), 2),
                    top_user=top_users[0][0] if top_users else "-",
                )
            )
        return summaries

    @app.get("/api/computers/{computer_id}", response_model=ComputerProfileDetailResponse)
    def get_computer_detail(
        computer_id: str,
        dataset_source: DatasetSourceParam = Query(default="all"),
    ) -> ComputerProfileDetailResponse:
        dbp = _db()
        raw = load_all_computer_profiles(db_path=dbp)
        if computer_id not in raw:
            raise HTTPException(status_code=404, detail=f"Computer profile '{computer_id}' not found.")

        prof = raw[computer_id]
        hour_dist = prof.get("hour_distribution", {})
        hours = [{"hour": h, "probability": round(float(hour_dist.get(str(h), 0.0)), 4)} for h in range(24)]
        user_freq = sorted(
            [{"user_id": k, "share": round(float(v), 4)} for k, v in prof.get("user_frequencies", {}).items()],
            key=lambda x: x["share"],
            reverse=True,
        )[:15]

        recent = query_events_paginated(
            db_path=dbp,
            dataset_source=None if dataset_source == "all" else dataset_source,
            machine_id=computer_id,
            sort_by="timestamp",
            sort_dir="desc",
            page=1,
            page_size=30,
        )

        return ComputerProfileDetailResponse(
            computer_id=computer_id,
            event_count=int(prof.get("event_count", 0)),
            distinct_users=int(prof.get("distinct_users", 0)),
            distinct_days=int(prof.get("distinct_days", 0)),
            daily_volume_mean=round(float(prof.get("daily_volume_mean", 0.0)), 2),
            hour_distribution=hours,
            user_frequencies=user_freq,
            recent_events=[EventItem(**item) for item in recent["items"]],
        )

    @app.get("/api/events/filters", response_model=EventFilterOptions)
    def event_filter_options(
        dataset_source: DatasetSourceParam = Query(default="all"),
    ) -> EventFilterOptions:
        dbp = _db()
        init_db(dbp)
        clauses: List[str] = []
        params: List[Any] = []
        if dataset_source != "all":
            clauses.append("COALESCE(dataset_source, 'synthetic') = ?")
            params.append(dataset_source)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

        with get_connection(dbp) as conn:
            users = [
                r[0]
                for r in conn.execute(
                    f"SELECT DISTINCT user_id FROM events {where} ORDER BY user_id ASC;", params
                ).fetchall()
            ]
            machines = [
                r[0]
                for r in conn.execute(
                    f"SELECT DISTINCT machine_id FROM events {where} ORDER BY machine_id ASC;", params
                ).fetchall()
            ]
            bounds = conn.execute(
                f"SELECT MIN(substr(timestamp, 1, 10)) AS min_d, MAX(substr(timestamp, 1, 10)) AS max_d FROM events {where};",
                params,
            ).fetchone()

        return EventFilterOptions(
            users=users,
            machines=machines,
            severities=["Critical", "High", "Medium", "Low"],
            min_date=bounds["min_d"] if bounds else None,
            max_date=bounds["max_d"] if bounds else None,
        )

    @app.get("/api/events", response_model=PaginatedEventsResponse)
    def list_events(
        dataset_source: DatasetSourceParam = Query(default="all"),
        user_id: Optional[str] = Query(default=None),
        machine_id: Optional[str] = Query(default=None),
        risk_level: Optional[str] = Query(default=None),
        classification: ClassificationParam = Query(default="all"),
        start_date: Optional[str] = Query(default=None),
        end_date: Optional[str] = Query(default=None),
        search: Optional[str] = Query(default=None),
        sort_by: str = Query(default="risk_score"),
        sort_dir: str = Query(default="desc"),
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=50, ge=1, le=200),
    ) -> PaginatedEventsResponse:
        only_anom: Optional[bool] = None
        if classification == "anomalous":
            only_anom = True
        elif classification == "normal":
            only_anom = False

        res = query_events_paginated(
            db_path=_db(),
            dataset_source=None if dataset_source == "all" else dataset_source,
            user_id=user_id,
            machine_id=machine_id,
            risk_level=risk_level,
            only_anomalies=only_anom,
            start_date=start_date,
            end_date=end_date,
            search=search,
            sort_by=sort_by,
            sort_dir=sort_dir,
            page=page,
            page_size=page_size,
        )
        return PaginatedEventsResponse(
            items=[EventItem(**item) for item in res["items"]],
            total=res["total"],
            anomalous_count=res["anomalous_count"],
            normal_count=res["normal_count"],
            page=res["page"],
            page_size=res["page_size"],
            total_pages=res["total_pages"],
        )

    @app.get("/api/graph", response_model=GraphResponse)
    def event_graph(
        dataset_source: DatasetSourceParam = Query(default="all"),
        user_id: Optional[str] = Query(default=None),
        scope: GraphScopeParam = Query(default="anomalous"),
        sequence_id: Optional[str] = Query(default=None),
        limit: int = Query(default=120, ge=10, le=300),
    ) -> GraphResponse:
        dbp = _db()
        df = load_events(
            db_path=dbp,
            user_id=user_id,
            dataset_source=None if dataset_source == "all" else dataset_source,
        )
        if df.empty:
            return GraphResponse(
                nodes=[],
                edges=[],
                stats=GraphStats(
                    user=0, machine=0, resource=0, event=0, anomalous_events=0, total_nodes=0, total_edges=0
                ),
                users=[],
                sequences=[],
            )

        all_users = sorted(df["user_id"].unique().tolist())
        all_seqs = sorted([s for s in df["sequence_id"].unique().tolist() if s])

        sub_df = df.copy()
        if sequence_id:
            sub_df = sub_df[sub_df["sequence_id"] == sequence_id]
        elif scope == "anomalous":
            sub_df = sub_df[(sub_df["is_anomaly"] == 1) | (sub_df["sequence_id"] != "")]
        else:
            sub_df = sub_df.sort_values("timestamp", ascending=False).head(limit)

        if sub_df.empty:
            return GraphResponse(
                nodes=[],
                edges=[],
                stats=GraphStats(
                    user=0, machine=0, resource=0, event=0, anomalous_events=0, total_nodes=0, total_edges=0
                ),
                users=all_users,
                sequences=all_seqs,
            )

        G = build_event_graph(sub_df)
        stats = summarize_graph(G)

        # Compute deterministic layout in Python via NetworkX spring_layout
        pos = nx.spring_layout(G, seed=42, k=1.4 / max(1, (G.number_of_nodes() ** 0.5)), iterations=50)
        scale_x, scale_y = 950.0, 620.0

        nodes: List[GraphNode] = []
        for node_id, data in G.nodes(data=True):
            xy = pos.get(node_id, (0.0, 0.0))
            nodes.append(
                GraphNode(
                    id=str(node_id),
                    type="cyberNode",
                    position={
                        "x": round(float(xy[0]) * scale_x + 500.0, 1),
                        "y": round(float(xy[1]) * scale_y + 350.0, 1),
                    },
                    data={
                        "node_id": str(node_id),
                        "node_type": data.get("node_type", "event"),
                        "label": data.get("label", str(node_id)),
                        "event_id": data.get("event_id"),
                        "user_id": data.get("user_id"),
                        "machine_id": data.get("machine_id"),
                        "resource": data.get("resource"),
                        "event_type": data.get("event_type"),
                        "timestamp": data.get("timestamp"),
                        "risk_score": float(data.get("risk_score", 0.0)),
                        "is_anomaly": bool(data.get("is_anomaly", False)),
                        "sequence_id": data.get("sequence_id", ""),
                    },
                )
            )

        edges: List[GraphEdge] = []
        for idx, (u, v, edata) in enumerate(G.edges(data=True)):
            rel = str(edata.get("relation", ""))
            edges.append(
                GraphEdge(
                    id=f"e-{idx}",
                    source=str(u),
                    target=str(v),
                    label=rel,
                    data={"relation": rel},
                )
            )

        return GraphResponse(
            nodes=nodes,
            edges=edges,
            stats=GraphStats(**stats),
            users=all_users,
            sequences=all_seqs,
        )

    @app.get("/api/alerts", response_model=List[AlertSummary])
    def list_alerts(
        dataset_source: DatasetSourceParam = Query(default="all"),
        status: Optional[str] = Query(default=None),
        severity: Optional[str] = Query(default=None),
    ) -> List[AlertSummary]:
        alerts = load_alerts(
            db_path=_db(),
            status=status,
            severity=severity,
            dataset_source=None if dataset_source == "all" else dataset_source,
        )
        return [AlertSummary(**a) for a in alerts]

    @app.get("/api/alerts/{alert_id}", response_model=AlertDetailResponse)
    def alert_detail(alert_id: str) -> AlertDetailResponse:
        dbp = _db()
        alert = get_alert_by_id(alert_id, db_path=dbp)
        if alert is None:
            raise HTTPException(status_code=404, detail=f"Alert '{alert_id}' not found.")
        history = get_alert_history(alert_id, db_path=dbp)
        return AlertDetailResponse(alert=AlertSummary(**alert), history=history)

    @app.patch("/api/alerts/{alert_id}/status", response_model=AlertDetailResponse)
    def patch_alert_status(alert_id: str, payload: AlertStatusUpdateRequest) -> AlertDetailResponse:
        if payload.status not in ALERT_STATUSES:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid status '{payload.status}'. Must be one of {ALERT_STATUSES}.",
            )
        dbp = _db()
        ok = update_alert_status(alert_id, payload.status, notes=payload.notes, db_path=dbp)
        if not ok:
            raise HTTPException(status_code=404, detail=f"Alert '{alert_id}' not found.")
        alert = get_alert_by_id(alert_id, db_path=dbp)
        history = get_alert_history(alert_id, db_path=dbp)
        return AlertDetailResponse(alert=AlertSummary(**alert), history=history)

    @app.get("/api/pipeline/status", response_model=DatabaseStatusResponse)
    def pipeline_status() -> DatabaseStatusResponse:
        dbp = _db()
        init_db(dbp)
        with get_connection(dbp) as conn:
            total = conn.execute("SELECT COUNT(*) FROM events;").fetchone()[0]
        summary_raw = get_dataset_summary(db_path=dbp)
        runs = get_pipeline_runs(db_path=dbp)
        return DatabaseStatusResponse(
            stored_events=int(total),
            model_present=_model().exists(),
            model_name=_model().name,
            lanl_bz2_present=DEFAULT_LANL_BZ2_PATH.exists(),
            lanl_bz2_path=str(DEFAULT_LANL_BZ2_PATH),
            dataset_summary={k: DatasetBucketSummary(**v) for k, v in summary_raw.items()},
            recent_runs=runs,
        )

    @app.get("/api/reports/{report_id}/pdf")
    def download_pdf_report(report_id: str) -> FileResponse:
        safe_id = Path(report_id).name
        if not safe_id.startswith("RPT-"):
            raise HTTPException(status_code=400, detail="Invalid report identifier.")
        pdf_path = _reports_dir() / f"{safe_id}.pdf"
        if not pdf_path.exists():
            raise HTTPException(status_code=404, detail=f"PDF report '{safe_id}' not found.")
        return FileResponse(
            path=str(pdf_path),
            media_type="application/pdf",
            filename=f"cyber_echo_{safe_id}.pdf",
        )

    @app.post("/api/pipeline/lanl", response_model=LANLPipelineRunResponse)
    def run_lanl_local_bz2(payload: LANLRunRequest) -> LANLPipelineRunResponse:
        if not DEFAULT_LANL_BZ2_PATH.exists():
            raise HTTPException(
                status_code=404,
                detail=(
                    f"Real LANL dataset file not found at '{DEFAULT_LANL_BZ2_PATH}'. "
                    "Download lanl-auth-dataset-1-00.bz2 from https://lanl.ma.ic.ac.uk/data/auth/ "
                    "and place it in data/raw/, or upload it directly below."
                ),
            )
        pipeline = CyberEchoPipeline(db_path=_db(), model_path=_model())
        res, stats, report = pipeline.run_lanl_bz2(
            source=DEFAULT_LANL_BZ2_PATH,
            chunk_size=payload.chunk_size,
            max_records=payload.max_records,
            train_ratio=payload.train_ratio,
            contamination=payload.contamination,
            freeze_baseline=payload.freeze_baseline,
            persist=True,
        )
        report_payload = {
            **report,
            "dataset_adapter": "LANL BZ2 Streaming",
            "warnings": stats.warnings,
        }
        report_id, pdf_url = _build_pdf_for_run(report_payload, res.alerts)
        return LANLPipelineRunResponse(
            events_processed=len(res.events_df),
            anomalies_detected=res.anomalies_detected,
            alerts_generated=len(res.alerts),
            dataset_source="lanl",
            dataset_adapter="LANL BZ2 Streaming",
            warnings=stats.warnings,
            message=(
                f"Real LANL BZ2 processed: {stats.valid_records:,} valid / {stats.invalid_records:,} invalid records, "
                f"{res.anomalies_detected} anomalies detected in test split."
            ),
            report_id=report_id,
            pdf_url=pdf_url,
            valid_records=stats.valid_records,
            invalid_records=stats.invalid_records,
            chunks_processed=stats.chunks_processed,
            train_events=report["train_events"],
            test_events=report["test_events"],
            distinct_users=report["distinct_users"],
            distinct_computers=report["distinct_computers"],
            train_period=report["train_period"],
            test_period=report["test_period"],
            anomaly_distribution=report["anomaly_distribution"],
            top_alerts=_normalize_alerts_for_schema(res.alerts),
            ground_truth_available=False,
        )

    @app.post("/api/pipeline/demo", response_model=PipelineRunResponse)
    def run_demo_pipeline(payload: DemoRunRequest) -> PipelineRunResponse:
        pipeline = CyberEchoPipeline(db_path=_db(), model_path=_model())
        res = pipeline.run_demo(
            contamination=payload.contamination,
            freeze_baseline=payload.freeze_baseline,
        )
        sev_dist = (
            res.events_df[res.events_df["is_anomaly"] == 1]["risk_level"]
            .value_counts()
            .to_dict()
        )
        report_payload = {
            "dataset_source": "synthetic",
            "dataset_adapter": "Synthetic CYBER ECHO Demo",
            "valid_records": len(res.events_df),
            "invalid_records": 0,
            "chunks_processed": 1,
            "train_events": int(len(res.events_df) * 0.7),
            "test_events": len(res.events_df),
            "distinct_users": int(res.events_df["user_id"].nunique()),
            "distinct_computers": int(res.events_df["machine_id"].nunique()),
            "train_period": {
                "start": str(res.events_df["timestamp"].min()),
                "end": str(res.events_df["timestamp"].max()),
            },
            "test_period": {
                "start": str(res.events_df["timestamp"].min()),
                "end": str(res.events_df["timestamp"].max()),
            },
            "anomalies_detected": res.anomalies_detected,
            "anomaly_distribution": {str(k): int(v) for k, v in sev_dist.items()},
            "alerts_generated": len(res.alerts),
            "ground_truth_available": True,
            "note": "Controlled synthetic scenario for functional verification.",
        }
        report_id, pdf_url = _build_pdf_for_run(report_payload, res.alerts)
        return PipelineRunResponse(
            events_processed=len(res.events_df),
            anomalies_detected=res.anomalies_detected,
            alerts_generated=len(res.alerts),
            dataset_source="synthetic",
            dataset_adapter="Synthetic CYBER ECHO Demo",
            warnings=[],
            message=(
                f"Demo complete: {len(res.events_df)} synthetic events processed, "
                f"{res.anomalies_detected} anomalies detected, {len(res.alerts)} alerts generated."
            ),
            report_id=report_id,
            pdf_url=pdf_url,
            distinct_users=report_payload["distinct_users"],
            distinct_computers=report_payload["distinct_computers"],
            anomaly_distribution=report_payload["anomaly_distribution"],
            top_alerts=_normalize_alerts_for_schema(res.alerts),
        )

    @app.post("/api/pipeline/upload", response_model=PipelineRunResponse)
    async def upload_and_run_pipeline(
        file: UploadFile = File(...),
        dataset_source: Optional[str] = Form(default=None),
        mode: UploadModeParam = Form(default="learn_and_evaluate"),
        contamination: float = Form(default=float(ML_CONFIG["contamination"])),
        freeze_baseline: bool = Form(default=True),
    ) -> PipelineRunResponse:
        if not file.filename:
            raise HTTPException(status_code=400, detail="Missing uploaded filename.")

        raw_bytes = await file.read()
        file_check = validate_upload_file(file.filename, len(raw_bytes))
        if not file_check.is_valid:
            raise HTTPException(status_code=400, detail="; ".join(file_check.errors))

        ext = Path(file.filename).suffix.lower().lstrip(".")
        if ext == "bz2":
            pipeline = CyberEchoPipeline(db_path=_db(), model_path=_model())
            try:
                res, stats, report = pipeline.run_lanl_bz2(
                    source=raw_bytes,
                    chunk_size=25_000,
                    max_records=100_000,
                    contamination=contamination,
                    freeze_baseline=freeze_baseline,
                    persist=True,
                )
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
            report_payload = {
                **report,
                "dataset_adapter": "LANL BZ2 Streaming",
                "warnings": stats.warnings,
            }
            report_id, pdf_url = _build_pdf_for_run(report_payload, res.alerts)
            return LANLPipelineRunResponse(
                events_processed=len(res.events_df),
                anomalies_detected=res.anomalies_detected,
                alerts_generated=len(res.alerts),
                dataset_source="lanl",
                dataset_adapter="LANL BZ2 Streaming",
                warnings=stats.warnings,
                message=(
                    f"Real LANL BZ2 uploaded: {stats.valid_records:,} valid / {stats.invalid_records:,} invalid records, "
                    f"{res.anomalies_detected} anomalies detected in held-out test split."
                ),
                report_id=report_id,
                pdf_url=pdf_url,
                valid_records=stats.valid_records,
                invalid_records=stats.invalid_records,
                chunks_processed=stats.chunks_processed,
                train_events=report["train_events"],
                test_events=report["test_events"],
                distinct_users=report["distinct_users"],
                distinct_computers=report["distinct_computers"],
                train_period=report["train_period"],
                test_period=report["test_period"],
                anomaly_distribution=report["anomaly_distribution"],
                top_alerts=_normalize_alerts_for_schema(res.alerts),
                ground_truth_available=False,
            )

        clean_df, val_res, warnings, adapter_res = ingest_events(raw_bytes, file_format=ext)

        if not val_res.is_valid or clean_df.empty:
            raise HTTPException(
                status_code=422,
                detail="; ".join(val_res.errors) if val_res.errors else "Uploaded dataset has no valid rows.",
            )

        # Determine dataset_source: explicit override or auto-tag LANL when LANL adapter applied
        resolved_source = dataset_source
        if not resolved_source or resolved_source == "auto":
            resolved_source = "lanl" if adapter_res.dataset_name == "LANL" else "custom"
        if resolved_source not in ("synthetic", "lanl", "custom"):
            resolved_source = "custom"

        pipeline = CyberEchoPipeline(db_path=_db(), model_path=_model())
        if mode == "learn_and_evaluate":
            split_idx = max(10, int(len(clean_df) * 0.7))
            baseline_df = clean_df.iloc[:split_idx].copy()
            pipeline.learn_baseline(
                baseline_df,
                freeze_baseline=freeze_baseline,
                dataset_source=resolved_source,
            )
            detector = pipeline.train_model(
                baseline_df, contamination=contamination, save_model=True
            )
            res = pipeline.evaluate_events(
                clean_df,
                detector=detector,
                persist=True,
                mode=f"uploaded_{resolved_source}_full",
                dataset_source=resolved_source,
            )
        else:
            res = pipeline.evaluate_events(
                clean_df,
                persist=True,
                mode=f"uploaded_{resolved_source}_eval",
                dataset_source=resolved_source,
            )

        return PipelineRunResponse(
            events_processed=len(res.events_df),
            anomalies_detected=res.anomalies_detected,
            alerts_generated=len(res.alerts),
            dataset_source=resolved_source,
            dataset_adapter=adapter_res.dataset_name,
            warnings=warnings,
            message=(
                f"Processed {len(res.events_df)} events ({resolved_source}), "
                f"detected {res.anomalies_detected} anomalies, generated {len(res.alerts)} alerts."
            ),
        )

    @app.post("/api/database/clear")
    def clear_database(payload: ClearDatabaseRequest) -> Dict[str, str]:
        if not payload.confirm:
            raise HTTPException(
                status_code=400,
                detail="Database clear requires explicit confirmation (confirm=true).",
            )
        clear_all_data(db_path=_db())
        return {"status": "cleared", "message": "All stored events, profiles, alerts, and run logs deleted."}

    return app


app = create_app()
