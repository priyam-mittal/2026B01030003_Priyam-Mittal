"""Cross-layer reconciliation between Cleaned CSV, SQL Star Schema, and Dashboard JSON.

Verifies measurable acceptance criteria:
- Row counts match across CSV, SQL FACT_SALES, and Dashboard data
- Total Sales matches within 0.1% tolerance across all layers
- Top 10 products and monthly trends match between pandas and SQL views
- Per-region slicer totals reconcile exactly
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
import pandas as pd

from src.warehouse_loader import query_warehouse_views

TOLERANCE_PCT = 0.1  # Measurable acceptance criterion: within 0.1%


def _pct_diff(a: float, b: float) -> float:
    if a == 0 and b == 0:
        return 0.0
    if a == 0:
        return 100.0
    return abs(a - b) / abs(a) * 100.0


def run_reconciliation(
    clean_csv_path: Path,
    db_path: Path,
    dashboard_json_path: Path,
    report_md_path: Path,
    results_json_path: Path,
) -> dict[str, Any]:
    """Execute end-to-end reconciliation checks and generate audit reports."""
    clean_df = pd.read_csv(clean_csv_path)
    views = query_warehouse_views(db_path)

    with open(dashboard_json_path, "r", encoding="utf-8") as f:
        dash = json.load(f)

    # Layer 1: pandas (Cleaned CSV)
    csv_rows = int(len(clean_df))
    csv_orders = int(clean_df["order_id"].nunique())
    csv_sales = round(float(clean_df["sales_amount"].sum()), 2)
    csv_profit = round(float(clean_df["profit_amount"].sum()), 2)

    # Layer 2: SQL Star Schema (VW_SALES_EXECUTIVE_KPI)
    sql_kpi = views["executive_kpi"].iloc[0]
    sql_rows = int(sql_kpi["total_line_items"])
    sql_orders = int(sql_kpi["total_orders"])
    sql_sales = round(float(sql_kpi["total_sales"]), 2)
    sql_profit = round(float(sql_kpi["total_profit"]), 2)

    # Layer 3: Dashboard JSON payload (aggregates & raw line items)
    dash_kpis = dash["kpis"]
    dash_rows = int(len(dash["records"]))
    dash_orders = int(dash_kpis["total_orders"])
    dash_sales = round(float(dash_kpis["total_sales"]), 2)
    dash_profit = round(float(dash_kpis["total_profit"]), 2)

    # Check Top 10 Products parity (pandas vs SQL VW_TOP_10_PRODUCTS)
    pd_top10 = (
        clean_df.groupby("product_id", as_index=False)["sales_amount"]
        .sum()
        .sort_values(["sales_amount", "product_id"], ascending=[False, True])
        .head(10)
    )
    sql_top10 = views["top_10_products"]
    top10_ids_match = list(pd_top10["product_id"]) == list(sql_top10["product_id"])
    top10_sales_diff_pct = _pct_diff(
        float(pd_top10["sales_amount"].sum()),
        float(sql_top10["total_sales"].sum()),
    )

    # Check Monthly Trend parity (pandas vs SQL VW_MONTHLY_SALES_TREND)
    pd_monthly = (
        clean_df.groupby("year_month", as_index=False)["sales_amount"]
        .sum()
        .sort_values("year_month")
    )
    sql_monthly = views["monthly_trend"].sort_values("year_month")
    monthly_periods_match = list(pd_monthly["year_month"]) == list(sql_monthly["year_month"])
    monthly_max_diff_pct = max(
        _pct_diff(float(a), float(b))
        for a, b in zip(pd_monthly["sales_amount"], sql_monthly["monthly_sales"])
    )

    # Check Regional Slicer parity (pandas vs SQL VW_REGIONAL_PERFORMANCE)
    pd_region = clean_df.groupby("region", as_index=False)["sales_amount"].sum().sort_values("region")
    sql_region = views["regional_performance"].sort_values("region")
    region_names_match = list(pd_region["region"]) == list(sql_region["region"])
    region_max_diff_pct = max(
        _pct_diff(float(a), float(b))
        for a, b in zip(pd_region["sales_amount"], sql_region["total_sales"])
    )

    csv_vs_sql_sales_diff_pct = _pct_diff(csv_sales, sql_sales)
    csv_vs_dash_sales_diff_pct = _pct_diff(csv_sales, dash_sales)

    checks = [
        {
            "check": "Row Count Parity (CSV vs SQL vs Dashboard)",
            "expected": csv_rows,
            "sql_value": sql_rows,
            "dashboard_value": dash_rows,
            "passed": (csv_rows == sql_rows == dash_rows),
        },
        {
            "check": "Distinct Orders Parity (CSV vs SQL vs Dashboard)",
            "expected": csv_orders,
            "sql_value": sql_orders,
            "dashboard_value": dash_orders,
            "passed": (csv_orders == sql_orders == dash_orders),
        },
        {
            "check": "Total Sales Variance <= 0.1% (CSV vs SQL)",
            "expected": csv_sales,
            "sql_value": sql_sales,
            "variance_pct": round(csv_vs_sql_sales_diff_pct, 6),
            "passed": csv_vs_sql_sales_diff_pct <= TOLERANCE_PCT,
        },
        {
            "check": "Total Sales Variance <= 0.1% (CSV vs Dashboard)",
            "expected": csv_sales,
            "dashboard_value": dash_sales,
            "variance_pct": round(csv_vs_dash_sales_diff_pct, 6),
            "passed": csv_vs_dash_sales_diff_pct <= TOLERANCE_PCT,
        },
        {
            "check": "Total Profit Variance <= 0.1% (CSV vs SQL vs Dashboard)",
            "expected": csv_profit,
            "sql_value": sql_profit,
            "dashboard_value": dash_profit,
            "passed": _pct_diff(csv_profit, sql_profit) <= TOLERANCE_PCT and _pct_diff(csv_profit, dash_profit) <= TOLERANCE_PCT,
        },
        {
            "check": "Top 10 Products Ranking & Sales Parity",
            "top10_ids_match": top10_ids_match,
            "variance_pct": round(top10_sales_diff_pct, 6),
            "passed": top10_ids_match and top10_sales_diff_pct <= TOLERANCE_PCT,
        },
        {
            "check": "Monthly Trend Periods & Sales Parity",
            "monthly_periods_match": monthly_periods_match,
            "max_variance_pct": round(monthly_max_diff_pct, 6),
            "passed": monthly_periods_match and monthly_max_diff_pct <= TOLERANCE_PCT,
        },
        {
            "check": "Region Slicer Totals Parity",
            "region_names_match": region_names_match,
            "max_variance_pct": round(region_max_diff_pct, 6),
            "passed": region_names_match and region_max_diff_pct <= TOLERANCE_PCT,
        },
    ]

    all_passed = all(c["passed"] for c in checks)
    results = {
        "all_passed": all_passed,
        "tolerance_pct": TOLERANCE_PCT,
        "layers": {
            "cleaned_csv": {"rows": csv_rows, "orders": csv_orders, "total_sales": csv_sales, "total_profit": csv_profit},
            "sql_warehouse": {"rows": sql_rows, "orders": sql_orders, "total_sales": sql_sales, "total_profit": sql_profit},
            "dashboard_json": {"rows": dash_rows, "orders": dash_orders, "total_sales": dash_sales, "total_profit": dash_profit},
        },
        "checks": checks,
    }

    results_json_path.parent.mkdir(parents=True, exist_ok=True)
    results_json_path.write_text(json.dumps(results, indent=2), encoding="utf-8")

    # Write Markdown audit report
    md_lines = [
        "# Cross-Layer Reconciliation Report",
        "",
        f"**Status:** {'PASS' if all_passed else 'FAIL'} (Acceptance threshold: `<= {TOLERANCE_PCT}%` sales variance)",
        "",
        "## 1. Layer Totals Comparison",
        "",
        "| Layer | Line Items | Distinct Orders | Total Sales | Total Profit |",
        "|-------|------------|-----------------|-------------|--------------|",
        f"| Cleaned CSV (`pandas`) | {csv_rows:,} | {csv_orders:,} | ${csv_sales:,.2f} | ${csv_profit:,.2f} |",
        f"| SQL Star Schema (`FACT_SALES`) | {sql_rows:,} | {sql_orders:,} | ${sql_sales:,.2f} | ${sql_profit:,.2f} |",
        f"| Dashboard Output (`dashboard_data.json`) | {dash_rows:,} | {dash_orders:,} | ${dash_sales:,.2f} | ${dash_profit:,.2f} |",
        "",
        "## 2. Automated Verification Checks",
        "",
        "| Check | Result | Details |",
        "|-------|--------|---------|",
    ]
    for c in checks:
        status = "PASS" if c["passed"] else "FAIL"
        detail = ", ".join(f"{k}={v}" for k, v in c.items() if k not in ("check", "passed"))
        md_lines.append(f"| {c['check']} | {status} | `{detail}` |")

    report_md_path.parent.mkdir(parents=True, exist_ok=True)
    report_md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return results
