"""PDF execution report generator for CYBER ECHO pipeline runs."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from fpdf import FPDF
from fpdf.enums import XPos, YPos


def _safe_text(value: Any) -> str:
    """Ensure text is Latin-1 compatible for standard built-in PDF fonts."""
    text = str(value if value is not None else "-")
    return text.encode("latin-1", errors="replace").decode("latin-1")


class _CyberEchoPDF(FPDF):
    def header(self) -> None:
        self.set_fill_color(6, 20, 22)
        self.rect(0, 0, 210, 22, style="F")
        self.set_font("Helvetica", "B", 13)
        self.set_text_color(20, 241, 200)
        self.set_xy(12, 7)
        self.cell(
            0,
            8,
            "CYBER ECHO  |  Behavioral Memory & Anomaly Detection Report",
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
        self.set_xy(self.l_margin, 26)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(110, 125, 130)
        self.cell(
            0,
            8,
            f"CYBER ECHO Defensive SOC Platform  |  Page {self.page_no()}/{{nb}}",
            align="C",
        )


def generate_pipeline_pdf_report(
    report_data: Dict[str, Any],
    alerts: List[Dict[str, Any]],
    output_path: Path,
) -> Path:
    """
    Generate a structured PDF report summarizing ingestion, chronological split,
    behavioral memory, ML/rule anomaly detection, and top explainable alerts.
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    pdf = _CyberEchoPDF()
    pdf.set_left_margin(12)
    pdf.set_right_margin(12)
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    src = str(report_data.get("dataset_source", "unknown")).upper()
    adapter = str(report_data.get("dataset_adapter", "Standard"))
    report_id = str(report_data.get("report_id", "RPT-001"))

    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(20, 30, 35)
    pdf.cell(
        0,
        7,
        _safe_text(f"Report ID: {report_id}   |   Dataset Origin: {src}   |   Adapter: {adapter}"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(90, 100, 110)
    pdf.cell(
        0,
        5,
        _safe_text(f"Generated at: {generated_at}"),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.ln(4)

    def _section_title(title: str) -> None:
        pdf.set_x(pdf.l_margin)
        pdf.set_fill_color(230, 245, 242)
        pdf.set_text_color(10, 70, 62)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(
            0,
            8,
            _safe_text(f"  {title}"),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
            fill=True,
        )
        pdf.ln(2)

    def _kv_row(label: str, value: Any) -> None:
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.set_text_color(45, 55, 65)
        pdf.cell(62, 6, _safe_text(label), new_x=XPos.RIGHT, new_y=YPos.TOP)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(20, 25, 30)
        pdf.multi_cell(
            pdf.epw - 62,
            6,
            _safe_text(value),
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )

    # 1. Ingestion Summary
    _section_title("1. Streaming & Ingestion Summary")
    _kv_row("Valid Records Processed:", f"{int(report_data.get('valid_records', report_data.get('events_processed', 0))):,}")
    _kv_row("Invalid / Skipped Records:", f"{int(report_data.get('invalid_records', 0)):,}")
    _kv_row("Chunks Processed:", f"{int(report_data.get('chunks_processed', 1)):,}")
    _kv_row("Distinct Users:", f"{int(report_data.get('distinct_users', 0)):,}")
    _kv_row("Distinct Computers / Hosts:", f"{int(report_data.get('distinct_computers', 0)):,}")
    pdf.ln(3)

    # 2. Chronological Train / Test Split
    _section_title("2. Chronological Train / Test Split (Zero Data Leakage)")
    train_p = report_data.get("train_period") or {}
    test_p = report_data.get("test_period") or {}
    _kv_row("Training Baseline Events:", f"{int(report_data.get('train_events', 0)):,}")
    _kv_row("Training Period:", f"{train_p.get('start', '-')}  ->  {train_p.get('end', '-')}")
    _kv_row("Evaluation Test Events:", f"{int(report_data.get('test_events', report_data.get('events_processed', 0))):,}")
    _kv_row("Testing Period:", f"{test_p.get('start', '-')}  ->  {test_p.get('end', '-')}")
    pdf.ln(3)

    # 3. Anomaly Detection & Correlation Results
    _section_title("3. Anomaly Detection & Correlation Results")
    test_cnt = max(1, int(report_data.get("test_events", report_data.get("events_processed", 0))))
    anom_cnt = int(report_data.get("anomalies_detected", 0))
    anom_pct = round((anom_cnt / test_cnt) * 100.0, 2)
    dist = report_data.get("anomaly_distribution") or {}
    dist_str = ", ".join(f"{k}: {v}" for k, v in dist.items()) if dist else "None"

    _kv_row("Anomalies Detected:", f"{anom_cnt:,} ({anom_pct}% of evaluated events)")
    _kv_row("Severity Distribution:", dist_str)
    _kv_row("Explainable Alerts Generated:", f"{int(report_data.get('alerts_generated', len(alerts))):,}")
    _kv_row(
        "Ground-Truth Labels:",
        "Available (Synthetic Evaluation)"
        if report_data.get("ground_truth_available")
        else "Not available in LANL auth logs (anomalies are behavioral indicators, not confirmed attacks)",
    )
    pdf.ln(3)

    # 4. Top Explainable Alerts
    _section_title("4. Top Detected Security Indicators / Alerts")
    if not alerts:
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "I", 9.5)
        pdf.set_text_color(90, 100, 110)
        pdf.cell(
            0,
            7,
            "No alerts were generated during this run.",
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
    else:
        for idx, alert in enumerate(alerts[:12], start=1):
            pdf.set_x(pdf.l_margin)
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.set_text_color(15, 30, 35)
            header_line = (
                f"{idx}. [{alert.get('severity', 'Low')}] {alert.get('alert_id', '')} "
                f"- Risk {float(alert.get('risk_score', 0.0)):.1f}/100 - User: {alert.get('user_id', '-')}"
            )
            pdf.multi_cell(pdf.epw, 5.5, _safe_text(header_line), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_x(pdf.l_margin)
            pdf.set_font("Helvetica", "", 8.5)
            pdf.set_text_color(70, 80, 90)
            pdf.multi_cell(
                pdf.epw,
                4.8,
                _safe_text(
                    f"Host(s): {alert.get('machine_id', '-')}  |  Time: {alert.get('event_timestamp', '-')}  |  Status: {alert.get('status', 'New')}"
                ),
                new_x=XPos.LMARGIN,
                new_y=YPos.NEXT,
            )
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(
                pdf.epw,
                4.8,
                _safe_text(f"Summary: {alert.get('explanation', '')}"),
                new_x=XPos.LMARGIN,
                new_y=YPos.NEXT,
            )
            reasons = alert.get("detection_reasons") or []
            if reasons:
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(
                    pdf.epw,
                    4.5,
                    _safe_text("Reasons: " + "; ".join(str(r) for r in reasons[:4])),
                    new_x=XPos.LMARGIN,
                    new_y=YPos.NEXT,
                )
            pdf.ln(2)

    # 5. Warnings / Notes
    warnings = report_data.get("warnings") or []
    note = report_data.get("note")
    if warnings or note:
        _section_title("5. Methodological Notes & Ingestion Warnings")
        pdf.set_font("Helvetica", "", 8.5)
        pdf.set_text_color(60, 70, 80)
        if note:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(pdf.epw, 5, _safe_text(f"- {note}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        for w in warnings:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(pdf.epw, 5, _safe_text(f"- {w}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.output(str(output_path))
    return output_path
