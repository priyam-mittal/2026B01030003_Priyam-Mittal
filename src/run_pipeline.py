"""End-to-end orchestration runner for the Sales Performance Dashboard project."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import pandas as pd

from src.clean_sales import run_cleaning
from src.generate_sample_data import generate_retail_sales_csv
from src.reconcile import run_reconciliation
from src.visualize import generate_executive_charts_and_insights, generate_star_schema_diagram
from src.warehouse_loader import (
    load_oracle_staging_if_configured,
    load_sqlite_warehouse,
    query_warehouse_views,
)


def export_dashboard_payload(clean_df: pd.DataFrame, db_path: Path, output_json: Path) -> Path:
    """Export pre-verified KPIs, view summaries, and sliced records for the interactive HTML dashboard."""
    views = query_warehouse_views(db_path)
    exec_kpi = views["executive_kpi"].iloc[0].to_dict()
    monthly_df = views["monthly_trend"]
    latest_mom = float(monthly_df["mom_growth_pct"].dropna().iloc[-1]) if monthly_df["mom_growth_pct"].dropna().any() else 0.0

    # Compact records array for client-side dynamic slicers (Region, Category, Segment, Year-Month)
    compact_cols = [
        "order_id", "order_date", "year_num", "quarter_num", "year_month",
        "region", "state", "city", "category", "sub_category",
        "product_id", "product_name", "segment", "ship_mode",
        "quantity", "discount_pct", "sales_amount", "profit_amount",
    ]
    records = clean_df[compact_cols].to_dict(orient="records")

    payload = {
        "kpis": {
            "total_line_items": int(exec_kpi["total_line_items"]),
            "total_orders": int(exec_kpi["total_orders"]),
            "total_units_sold": int(exec_kpi["total_units_sold"]),
            "total_sales": round(float(exec_kpi["total_sales"]), 2),
            "total_profit": round(float(exec_kpi["total_profit"]), 2),
            "profit_margin_pct": round(float(exec_kpi["profit_margin_pct"]), 2),
            "avg_order_value": round(float(exec_kpi["avg_order_value"]), 2),
            "latest_mom_growth_pct": round(latest_mom, 2),
        },
        "slicers": {
            "regions": sorted(clean_df["region"].unique().tolist()),
            "categories": sorted(clean_df["category"].unique().tolist()),
            "segments": sorted(clean_df["segment"].unique().tolist()),
            "years": sorted([int(y) for y in clean_df["year_num"].unique().tolist()]),
        },
        "views": {
            "top_10_products": views["top_10_products"].to_dict(orient="records"),
            "monthly_trend": views["monthly_trend"].fillna(0.0).to_dict(orient="records"),
            "regional_performance": views["regional_performance"].to_dict(orient="records"),
        },
        "records": records,
    }

    output_json.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload)
    output_json.write_text(serialized, encoding="utf-8")
    # Also emit a JS wrapper so dashboard/index.html works directly over file:// without CORS blocks
    output_js = output_json.with_suffix(".js")
    output_js.write_text(f"window.DASHBOARD_DATA = {serialized};\n", encoding="utf-8")
    return output_json


def run_full_pipeline(
    project_root: Path,
    input_csv: Path | None = None,
    regenerate_sample: bool = True,
) -> dict[str, object]:
    """Run data generation (optional), cleaning, warehouse load, reconciliation, and visualization."""
    raw_csv = input_csv or (project_root / "data/raw/retail_sales_raw.csv")
    if input_csv is None and (regenerate_sample or not raw_csv.exists()):
        generate_retail_sales_csv(raw_csv, n_clean_rows=2400, seed=42)

    clean_csv = project_root / "data/processed/clean_retail_sales.csv"
    quarantine_csv = project_root / "data/processed/quarantine_rows.csv"
    dq_report_md = project_root / "reports/data_quality_report.md"
    dq_metrics_json = project_root / "reports/data_quality_metrics.json"

    clean_df, _, dq_summary = run_cleaning(
        raw_csv, clean_csv, quarantine_csv, dq_report_md, dq_metrics_json
    )

    db_path = project_root / "data/processed/sales_warehouse.db"
    load_sqlite_warehouse(clean_df, db_path)
    oracle_loaded = load_oracle_staging_if_configured(clean_df)

    dashboard_json = project_root / "dashboard/data/dashboard_data.json"
    export_dashboard_payload(clean_df, db_path, dashboard_json)

    recon_results = run_reconciliation(
        clean_csv_path=clean_csv,
        db_path=db_path,
        dashboard_json_path=dashboard_json,
        report_md_path=project_root / "reports/reconciliation_report.md",
        results_json_path=project_root / "reports/reconciliation_results.json",
    )

    generate_star_schema_diagram(project_root / "docs/star_schema.png")
    generate_executive_charts_and_insights(
        clean_df=clean_df,
        db_path=db_path,
        figures_dir=project_root / "reports/figures",
        insights_md_path=project_root / "reports/insights_summary.md",
    )

    return {
        "dq_summary": dq_summary,
        "reconciliation": recon_results,
        "oracle_loaded": oracle_loaded,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run full Sales Performance Dashboard pipeline.")
    parser.add_argument("--input", type=Path, default=None, help="Optional custom Kaggle retail sales CSV path.")
    parser.add_argument("--use-existing", action="store_true", help="Do not regenerate sample raw CSV if it exists.")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    result = run_full_pipeline(root, input_csv=args.input, regenerate_sample=not args.use_existing)
    recon = result["reconciliation"]
    dq = result["dq_summary"]
    print(f"Pipeline complete: {dq.clean_row_count} clean rows, {dq.quarantined_row_count} quarantined.")
    print(f"Total Sales: ${dq.clean_total_sales:,.2f} | Reconciliation Passed: {recon['all_passed']}")


if __name__ == "__main__":
    main()
