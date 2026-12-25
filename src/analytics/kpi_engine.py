"""Manufacturing KPI calculation engine across Production, Quality, Machine, and Supplier domains."""

from __future__ import annotations

from typing import Any, Dict

import numpy as np
import pandas as pd

from src.data_ingestion.loader import load_all_datasets
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Documented KPI formula catalog for governance and reporting
KPI_FORMULAS: Dict[str, str] = {
    "Production Efficiency (%)": "(Total Units Produced / Expected Shift Capacity Baseline) or (Actual Throughput / Standard Throughput) * 100",
    "Production Target Achievement (%)": "(Actual Daily Output / Factory Daily Production Capacity) * 100",
    "First Pass Yield (%)": "(Total Units Passed / Total Units Produced) * 100",
    "Defect Rate (%)": "(Total Units Failed / Total Units Produced) * 100",
    "Rejection Rate (%)": "(Failed Inspections / Total Inspections) * 100",
    "Machine Availability (%)": "(Operating Hours / (Operating Hours + Downtime Hours)) * 100",
    "On-Time Delivery Rate (%)": "(Deliveries with delivery_date <= expected_delivery_date / Total Deliveries) * 100",
    "Quantity Shortage Rate (%)": "((Quantity Ordered - Quantity Received) / Quantity Ordered) * 100",
}


def calculate_production_kpis(
    production_df: pd.DataFrame,
    factories_df: pd.DataFrame,
) -> Dict[str, Any]:
    """Compute overall and segmented Production KPIs."""
    if production_df.empty:
        raise ValueError("Cannot compute production KPIs on an empty DataFrame.")

    df = production_df.copy()
    df["production_date"] = pd.to_datetime(df["production_date"])
    df["month"] = df["production_date"].dt.to_period("M").astype(str)

    total_produced = int(df["units_produced"].sum())
    total_passed = int(df["units_passed"].sum())
    total_failed = int(df["units_failed"].sum())

    # Standard shift throughput benchmark = 72 units/hour (~576 units per 8h shift)
    standard_units_per_hour = 72.0
    expected_units = float((df["production_duration"] * standard_units_per_hour).sum())
    production_efficiency = round((total_produced / expected_units) * 100.0, 2) if expected_units > 0 else 0.0

    # Daily output vs sum of factory daily capacities across active production days
    daily_volume = (
        df.groupby("production_date", as_index=False)
        .agg(
            units_produced=("units_produced", "sum"),
            units_passed=("units_passed", "sum"),
            units_failed=("units_failed", "sum"),
        )
        .sort_values("production_date")
    )
    daily_volume["yield_pct"] = (daily_volume["units_passed"] / daily_volume["units_produced"] * 100).round(2)

    total_daily_capacity = float(factories_df["production_capacity"].sum())
    avg_daily_output = float(np.mean(daily_volume["units_produced"].to_numpy()))
    target_achievement = round((avg_daily_output / total_daily_capacity) * 100.0, 2) if total_daily_capacity > 0 else 0.0

    monthly_trends = (
        df.groupby("month", as_index=False)
        .agg(
            batches=("production_id", "count"),
            units_produced=("units_produced", "sum"),
            units_passed=("units_passed", "sum"),
            units_failed=("units_failed", "sum"),
            avg_duration_hr=("production_duration", "mean"),
        )
        .sort_values("month")
    )
    monthly_trends["yield_pct"] = (monthly_trends["units_passed"] / monthly_trends["units_produced"] * 100).round(2)
    monthly_trends["defect_rate_pct"] = (monthly_trends["units_failed"] / monthly_trends["units_produced"] * 100).round(2)
    monthly_trends["avg_duration_hr"] = monthly_trends["avg_duration_hr"].round(2)

    return {
        "summary": {
            "total_units_produced": total_produced,
            "total_units_passed": total_passed,
            "total_units_failed": total_failed,
            "production_efficiency_pct": production_efficiency,
            "target_achievement_pct": target_achievement,
            "avg_daily_volume": round(avg_daily_output, 1),
        },
        "daily_volume": daily_volume,
        "monthly_trends": monthly_trends,
    }


def analyze_production_trends(production_df: pd.DataFrame) -> pd.DataFrame:
    """Analyze monthly production volume, yield, and month-over-month growth."""
    df = production_df.copy()
    df["month"] = pd.to_datetime(df["production_date"]).dt.to_period("M").astype(str)
    trends = (
        df.groupby("month", as_index=False)
        .agg(
            total_batches=("production_id", "count"),
            units_produced=("units_produced", "sum"),
            units_passed=("units_passed", "sum"),
            units_failed=("units_failed", "sum"),
        )
        .sort_values("month")
    )
    trends["first_pass_yield_pct"] = (trends["units_passed"] / trends["units_produced"] * 100).round(2)
    trends["defect_rate_pct"] = (trends["units_failed"] / trends["units_produced"] * 100).round(2)
    trends["mom_volume_change_pct"] = (trends["units_produced"].pct_change() * 100).round(2)
    return trends


def calculate_factory_performance(
    production_df: pd.DataFrame,
    factories_df: pd.DataFrame,
) -> pd.DataFrame:
    """Calculate factory-level throughput, efficiency, yield, and capacity utilization."""
    daily_fac = (
        production_df.groupby(["factory_id", "production_date"], as_index=False)["units_produced"]
        .sum()
        .groupby("factory_id", as_index=False)["units_produced"]
        .mean()
        .rename(columns={"units_produced": "avg_daily_output"})
    )

    fac_agg = (
        production_df.groupby("factory_id", as_index=False)
        .agg(
            total_batches=("production_id", "count"),
            units_produced=("units_produced", "sum"),
            units_passed=("units_passed", "sum"),
            units_failed=("units_failed", "sum"),
            avg_duration_hr=("production_duration", "mean"),
        )
    )

    merged = factories_df.merge(fac_agg, on="factory_id", how="left").merge(daily_fac, on="factory_id", how="left")
    merged["first_pass_yield_pct"] = (merged["units_passed"] / merged["units_produced"] * 100).round(2)
    merged["defect_rate_pct"] = (merged["units_failed"] / merged["units_produced"] * 100).round(2)
    merged["capacity_utilization_pct"] = (merged["avg_daily_output"] / merged["production_capacity"] * 100).round(2)
    merged["avg_daily_output"] = merged["avg_daily_output"].round(1)
    merged["avg_duration_hr"] = merged["avg_duration_hr"].round(2)
    return merged.sort_values("first_pass_yield_pct", ascending=False).reset_index(drop=True)


def generate_quality_summary(
    production_df: pd.DataFrame,
    inspections_df: pd.DataFrame,
) -> Dict[str, Any]:
    """Compute Quality KPIs across inspections, categories, factories, and lines."""
    total_produced = int(production_df["units_produced"].sum())
    total_passed = int(production_df["units_passed"].sum())
    total_failed = int(production_df["units_failed"].sum())

    defect_rate = round((total_failed / max(total_produced, 1)) * 100.0, 2)
    first_pass_yield = round((total_passed / max(total_produced, 1)) * 100.0, 2)

    total_insp = len(inspections_df)
    failed_insp = int((inspections_df["inspection_status"] == "Fail").sum())
    rejection_rate = round((failed_insp / max(total_insp, 1)) * 100.0, 2)

    defects_by_category = (
        inspections_df[inspections_df["defect_type"] != "None"]
        .groupby("defect_type", as_index=False)
        .agg(events=("inspection_id", "count"), total_defects=("defect_count", "sum"))
        .sort_values("total_defects", ascending=False)
        .reset_index(drop=True)
    )

    defects_by_factory = (
        production_df.groupby("factory_id", as_index=False)
        .agg(units_produced=("units_produced", "sum"), units_failed=("units_failed", "sum"))
    )
    defects_by_factory["defect_rate_pct"] = (
        defects_by_factory["units_failed"] / defects_by_factory["units_produced"] * 100
    ).round(2)

    defects_by_line = (
        production_df.groupby(["factory_id", "production_line"], as_index=False)
        .agg(units_produced=("units_produced", "sum"), units_failed=("units_failed", "sum"))
    )
    defects_by_line["defect_rate_pct"] = (
        defects_by_line["units_failed"] / defects_by_line["units_produced"] * 100
    ).round(2)
    defects_by_line = defects_by_line.sort_values("defect_rate_pct", ascending=False).reset_index(drop=True)

    return {
        "summary": {
            "defect_rate_pct": defect_rate,
            "first_pass_yield_pct": first_pass_yield,
            "rejection_rate_pct": rejection_rate,
            "total_inspections": total_insp,
            "failed_inspections": failed_insp,
        },
        "defects_by_category": defects_by_category,
        "defects_by_factory": defects_by_factory,
        "defects_by_line": defects_by_line,
    }


def calculate_machine_kpis(machine_df: pd.DataFrame) -> Dict[str, Any]:
    """Compute Machine Availability, Downtime, Operating Hours, and abnormal reading counts."""
    total_op = float(machine_df["operating_hours"].sum())
    total_down = float(machine_df["downtime_hours"].sum())
    availability = round((total_op / max(total_op + total_down, 1e-6)) * 100.0, 2)
    avg_op = round(float(np.mean(machine_df["operating_hours"].to_numpy())), 2)
    avg_down = round(float(np.mean(machine_df["downtime_hours"].to_numpy())), 2)

    # Operational warning thresholds (>85C temperature, >5.0 mm/s vibration, or Degraded status)
    abnormal_mask = (
        (machine_df["temperature"] > 85.0)
        | (machine_df["vibration_level"] > 5.0)
        | (machine_df["machine_status"] == "Degraded")
    )

    by_factory = (
        machine_df.groupby("factory_id", as_index=False)
        .agg(
            telemetry_logs=("machine_id", "count"),
            avg_operating_hours=("operating_hours", "mean"),
            total_downtime_hours=("downtime_hours", "sum"),
            avg_temperature=("temperature", "mean"),
            avg_vibration=("vibration_level", "mean"),
        )
        .round(2)
    )
    by_factory["availability_pct"] = (
        by_factory["avg_operating_hours"]
        / (by_factory["avg_operating_hours"] + (by_factory["total_downtime_hours"] / by_factory["telemetry_logs"]))
        * 100
    ).round(2)

    return {
        "summary": {
            "machine_availability_pct": availability,
            "total_downtime_hours": round(total_down, 2),
            "avg_operating_hours": avg_op,
            "avg_downtime_hours": avg_down,
            "abnormal_machine_readings": int(abnormal_mask.sum()),
        },
        "by_factory": by_factory,
    }


def calculate_supplier_kpis(suppliers_df: pd.DataFrame) -> Dict[str, Any]:
    """Compute Supplier On-Time Delivery Rate, Quality Rating, Shortage, and implied defect rate."""
    df = suppliers_df.copy()
    del_dt = pd.to_datetime(df["delivery_date"])
    exp_dt = pd.to_datetime(df["expected_delivery_date"])
    df["on_time"] = del_dt <= exp_dt
    df["shortage_units"] = (df["quantity_ordered"] - df["quantity_received"]).clip(lower=0)

    otd_rate = round(float(df["on_time"].mean() * 100.0), 2)
    avg_rating = round(float(np.mean(df["quality_rating"].to_numpy())), 2)
    total_shortage = int(df["shortage_units"].sum())
    total_ordered = int(df["quantity_ordered"].sum())
    # Implied supplier defect/non-conformance rate = 100 - quality_rating
    supplier_defect_rate = round(100.0 - avg_rating, 2)

    by_supplier = (
        df.groupby(["supplier_id", "supplier_name", "component_name"], as_index=False)
        .agg(
            deliveries=("supplier_id", "count"),
            on_time_rate_pct=("on_time", lambda s: round(float(s.mean() * 100.0), 2)),
            avg_quality_rating=("quality_rating", "mean"),
            quantity_ordered=("quantity_ordered", "sum"),
            quantity_shortage=("shortage_units", "sum"),
        )
    )
    by_supplier["avg_quality_rating"] = by_supplier["avg_quality_rating"].round(2)
    by_supplier["supplier_defect_rate_pct"] = (100.0 - by_supplier["avg_quality_rating"]).round(2)
    by_supplier["shortage_pct"] = (
        by_supplier["quantity_shortage"] / by_supplier["quantity_ordered"] * 100
    ).round(2)
    by_supplier = by_supplier.sort_values("avg_quality_rating", ascending=True).reset_index(drop=True)

    return {
        "summary": {
            "on_time_delivery_rate_pct": otd_rate,
            "avg_supplier_quality_rating": avg_rating,
            "total_quantity_shortage": total_shortage,
            "shortage_rate_pct": round((total_shortage / max(total_ordered, 1)) * 100.0, 2),
            "supplier_defect_rate_pct": supplier_defect_rate,
        },
        "by_supplier": by_supplier,
    }


def compute_all_kpis(datasets: Dict[str, pd.DataFrame] | None = None) -> Dict[str, Any]:
    """Run all four KPI engines on processed datasets."""
    data = datasets or load_all_datasets(source="processed")
    prod_kpis = calculate_production_kpis(data["production"], data["factories"])
    factory_perf = calculate_factory_performance(data["production"], data["factories"])
    quality_kpis = generate_quality_summary(data["production"], data["quality_inspections"])
    machine_kpis = calculate_machine_kpis(data["machine_performance"])
    supplier_kpis = calculate_supplier_kpis(data["suppliers"])

    logger.info(
        "KPI computation complete: FPY=%.2f%%, DefectRate=%.2f%%, Availability=%.2f%%, OTD=%.2f%%",
        quality_kpis["summary"]["first_pass_yield_pct"],
        quality_kpis["summary"]["defect_rate_pct"],
        machine_kpis["summary"]["machine_availability_pct"],
        supplier_kpis["summary"]["on_time_delivery_rate_pct"],
    )

    return {
        "formulas": KPI_FORMULAS,
        "production": prod_kpis,
        "factory_performance": factory_perf,
        "quality": quality_kpis,
        "machine": machine_kpis,
        "supplier": supplier_kpis,
    }


if __name__ == "__main__":
    kpis = compute_all_kpis()
    print("=== EXECUTIVE KPI SUMMARY ===")
    print("Production:", kpis["production"]["summary"])
    print("Quality:   ", kpis["quality"]["summary"])
    print("Machine:   ", kpis["machine"]["summary"])
    print("Supplier:  ", kpis["supplier"]["summary"])
    print("\n=== FACTORY PERFORMANCE ===")
    print(kpis["factory_performance"][["factory_id", "factory_name", "first_pass_yield_pct", "defect_rate_pct", "capacity_utilization_pct"]].to_string(index=False))
