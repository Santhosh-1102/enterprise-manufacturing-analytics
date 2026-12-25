"""Automated operational report generator exporting Excel (.xlsx), PDF (.pdf), and CSV."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Font, PatternFill
from openpyxl.utils.dataframe import dataframe_to_rows
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config.settings import REPORTS_DIR
from src.analytics.kpi_engine import compute_all_kpis
from src.anomaly_detection.detector import run_anomaly_detection
from src.data_ingestion.loader import load_all_datasets
from src.data_validation.quality_monitor import run_quality_audit
from src.utils.logger import get_logger

logger = get_logger(__name__)


def _save_bar_chart(df: pd.DataFrame, x_col: str, y_col: str, title: str, out_path: Path) -> Path:
    """Render a clean Matplotlib bar chart PNG for embedding into Excel and PDF reports."""
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    plot_df = df.head(12)
    ax.bar(plot_df[x_col].astype(str), plot_df[y_col].astype(float), color="#2563EB")
    ax.set_title(title, fontsize=11, fontweight="bold")
    ax.set_ylabel(y_col.replace("_", " ").title())
    ax.tick_params(axis="x", rotation=25)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    plt.tight_layout()
    fig.savefig(out_path, dpi=140)
    plt.close(fig)
    return out_path


def export_excel_report(
    report_name: str,
    title: str,
    summary_metrics: Dict[str, Any],
    table_df: pd.DataFrame,
    chart_path: Path | None = None,
    output_dir: Path = REPORTS_DIR,
) -> Path:
    """Write a formatted Excel workbook with summary KPIs, table data, and optional chart."""
    output_dir.mkdir(parents=True, exist_ok=True)
    xlsx_path = output_dir / f"{report_name}.xlsx"

    wb = Workbook()
    ws_sum = wb.active
    ws_sum.title = "Executive Summary"

    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    ws_sum["A1"] = title
    ws_sum["A1"].font = Font(size=14, bold=True)
    ws_sum["A3"] = "Metric"
    ws_sum["B3"] = "Value"
    for cell in (ws_sum["A3"], ws_sum["B3"]):
        cell.fill = header_fill
        cell.font = header_font

    for idx, (k, v) in enumerate(summary_metrics.items(), start=4):
        ws_sum.cell(row=idx, column=1, value=str(k))
        ws_sum.cell(row=idx, column=2, value=v)

    ws_sum.column_dimensions["A"].width = 36
    ws_sum.column_dimensions["B"].width = 24

    if chart_path and chart_path.exists():
        img = XLImage(str(chart_path))
        img.width = 520
        img.height = 260
        ws_sum.add_image(img, "D3")

    ws_data = wb.create_sheet(title="Detailed Data")
    for r_idx, row in enumerate(dataframe_to_rows(table_df.head(500), index=False, header=True), start=1):
        ws_data.append(row)
        if r_idx == 1:
            for col_idx in range(1, len(row) + 1):
                cell = ws_data.cell(row=1, column=col_idx)
                cell.fill = header_fill
                cell.font = header_font

    for col in ws_data.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=10)
        ws_data.column_dimensions[col[0].column_letter].width = min(max_len + 4, 38)

    wb.save(xlsx_path)
    return xlsx_path


def export_pdf_report(
    report_name: str,
    title: str,
    summary_metrics: Dict[str, Any],
    table_df: pd.DataFrame,
    chart_path: Path | None = None,
    output_dir: Path = REPORTS_DIR,
) -> Path:
    """Write a structured PDF report using ReportLab."""
    output_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = output_dir / f"{report_name}.pdf"

    doc = SimpleDocTemplate(str(pdf_path), pagesize=letter)
    styles = getSampleStyleSheet()
    elements: List[Any] = [
        Paragraph(title, styles["Title"]),
        Spacer(1, 10),
        Paragraph("Executive Summary", styles["Heading2"]),
    ]

    summary_rows = [["Metric", "Value"]] + [[str(k), str(v)] for k, v in summary_metrics.items()]
    sum_table = Table(summary_rows, hAlign="LEFT", colWidths=[260, 180])
    sum_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.whitesmoke, colors.white]),
            ]
        )
    )
    elements.extend([sum_table, Spacer(1, 14)])

    if chart_path and chart_path.exists():
        elements.append(RLImage(str(chart_path), width=460, height=230))
        elements.append(Spacer(1, 14))

    elements.append(Paragraph("Detailed Breakdown (Top Rows)", styles["Heading2"]))
    preview = table_df.head(15).copy()
    # Keep PDF tables readable by limiting to first 6 columns
    if preview.shape[1] > 6:
        preview = preview.iloc[:, :6]
    data_rows = [list(preview.columns)] + [[str(val)[:28] for val in row] for row in preview.to_numpy()]
    data_table = Table(data_rows, hAlign="LEFT")
    data_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334155")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ]
        )
    )
    elements.append(data_table)

    doc.build(elements)
    return pdf_path


def generate_all_reports(output_dir: Path = REPORTS_DIR) -> Dict[str, Dict[str, str]]:
    """Generate all six operational reports in Excel, PDF, and CSV formats."""
    output_dir.mkdir(parents=True, exist_ok=True)
    charts_dir = output_dir / "charts"
    charts_dir.mkdir(parents=True, exist_ok=True)

    processed = load_all_datasets(source="processed")
    raw = load_all_datasets(source="raw")

    kpis = compute_all_kpis(processed)
    anomalies = run_anomaly_detection(processed)
    dq_raw = run_quality_audit(raw, stage="raw", save_report=False)

    # Prepare datasets for all 6 required report types
    prod_df = processed["production"].copy()
    prod_df["production_date"] = pd.to_datetime(prod_df["production_date"])
    weekly_qual = (
        prod_df.assign(week=prod_df["production_date"].dt.to_period("W").astype(str))
        .groupby("week", as_index=False)
        .agg(units_produced=("units_produced", "sum"), units_failed=("units_failed", "sum"))
    )
    weekly_qual["defect_rate_pct"] = (weekly_qual["units_failed"] / weekly_qual["units_produced"] * 100).round(2)

    dq_rows = [
        {
            "dataset": ds_name,
            "total_records": info["total_records"],
            "valid_records": info["valid_records"],
            "invalid_records": info["invalid_records"],
            "data_quality_score": info["data_quality_score"],
        }
        for ds_name, info in dq_raw["datasets"].items()
    ]
    dq_table = pd.DataFrame(dq_rows)

    specs = [
        (
            "daily_production_report",
            "Daily Production Performance Report",
            kpis["production"]["summary"],
            kpis["production"]["daily_volume"].tail(30).assign(
                production_date=lambda d: d["production_date"].dt.strftime("%Y-%m-%d")
            ),
            ("production_date", "units_produced", "Recent Daily Production Volume"),
        ),
        (
            "weekly_quality_report",
            "Weekly Quality & Defect Rate Report",
            kpis["quality"]["summary"],
            weekly_qual.tail(20),
            ("week", "defect_rate_pct", "Weekly Defect Rate (%)"),
        ),
        (
            "monthly_factory_performance_report",
            "Monthly Factory Performance Report",
            kpis["production"]["summary"],
            kpis["factory_performance"],
            ("factory_id", "first_pass_yield_pct", "Factory First Pass Yield (%)"),
        ),
        (
            "supplier_performance_report",
            "Supplier Delivery & Quality Report",
            kpis["supplier"]["summary"],
            kpis["supplier"]["by_supplier"],
            ("supplier_id", "avg_quality_rating", "Supplier Quality Rating (0-100)"),
        ),
        (
            "data_quality_report",
            "Enterprise Data Quality Audit Report",
            dq_raw["summary"],
            dq_table,
            ("dataset", "data_quality_score", "Raw Data Quality Score (%) by Dataset"),
        ),
        (
            "anomaly_investigation_report",
            "Statistical Anomaly Investigation Report",
            anomalies["summary"],
            anomalies["machine_anomalies"][
                ["machine_id", "factory_id", "temperature", "vibration_level", "downtime_hours", "anomaly_reason"]
            ].head(100),
            ("factory_id", "temperature", "Top Anomalous Machine Temperatures (C)"),
        ),
    ]

    manifest: Dict[str, Dict[str, str]] = {}
    for slug, title, summary_metrics, table_df, (x_col, y_col, chart_title) in specs:
        csv_path = output_dir / f"{slug}.csv"
        table_df.to_csv(csv_path, index=False)

        chart_path = None
        if not table_df.empty and x_col in table_df.columns and y_col in table_df.columns:
            chart_path = _save_bar_chart(table_df, x_col, y_col, chart_title, charts_dir / f"{slug}.png")

        xlsx_path = export_excel_report(slug, title, summary_metrics, table_df, chart_path, output_dir)
        pdf_path = export_pdf_report(slug, title, summary_metrics, table_df, chart_path, output_dir)

        manifest[slug] = {
            "csv": str(csv_path),
            "excel": str(xlsx_path),
            "pdf": str(pdf_path),
        }
        logger.info("Generated report '%s' (CSV, Excel, PDF)", slug)

    return manifest


if __name__ == "__main__":
    outputs = generate_all_reports()
    for name, files in outputs.items():
        print(f"{name}: {files}")
