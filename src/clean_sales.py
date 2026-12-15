"""Clean, validate, and standardize Kaggle-style retail sales CSV data using pandas.

Produces:
- Clean dataset ready for Oracle SQL loading and Power BI consumption
- Quarantine CSV of rejected records with explicit reasons
- Structured Data Quality Report (Markdown + JSON metrics)
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
from typing import Any

import numpy as np
import pandas as pd

# Flexible column alias mapping so both the project's generated CSV and standard
# Kaggle Superstore / Retail Sales CSVs work out-of-the-box.
COLUMN_ALIASES: dict[str, list[str]] = {
    "order_id": ["order id", "order_id", "orderid", "transaction_id"],
    "order_date": ["order date", "order_date", "orderdate", "date"],
    "ship_date": ["ship date", "ship_date", "shipdate"],
    "ship_mode": ["ship mode", "ship_mode", "shipmode"],
    "customer_id": ["customer id", "customer_id", "customerid"],
    "customer_name": ["customer name", "customer_name", "customername"],
    "segment": ["segment", "customer segment", "customer_segment"],
    "region": ["region", "sales region", "territory"],
    "state": ["state", "province"],
    "city": ["city"],
    "postal_code": ["postal code", "postal_code", "zip", "zipcode"],
    "product_id": ["product id", "product_id", "productid", "sku"],
    "category": ["category", "product category"],
    "sub_category": ["sub-category", "sub_category", "subcategory"],
    "product_name": ["product name", "product_name", "productname"],
    "quantity": ["quantity", "qty", "units"],
    "unit_price": ["unit price", "unit_price", "price", "price per unit"],
    "discount_pct": ["discount", "discount_pct", "discount %"],
    "sales_amount": ["sales", "sales_amount", "total amount", "revenue", "amount"],
    "profit_amount": ["profit", "profit_amount", "net profit"],
}

VALID_DATE_FORMATS = (
    "%Y-%m-%d",
    "%m/%d/%Y",
    "%d-%b-%Y",
    "%Y/%m/%d",
    "%d/%m/%Y",
    "%b %d, %Y",
)

OUTPUT_COLUMNS = [
    "order_id",
    "order_date",
    "ship_date",
    "date_key",
    "ship_date_key",
    "year_num",
    "quarter_num",
    "month_num",
    "month_name",
    "year_month",
    "ship_mode",
    "customer_id",
    "customer_name",
    "segment",
    "region",
    "state",
    "city",
    "postal_code",
    "product_id",
    "category",
    "sub_category",
    "product_name",
    "quantity",
    "unit_price",
    "discount_pct",
    "sales_amount",
    "cost_amount",
    "profit_amount",
]


@dataclass
class DataQualitySummary:
    raw_row_count: int
    clean_row_count: int
    quarantined_row_count: int
    exact_duplicates_removed: int
    key_duplicates_removed: int
    null_critical_rows_quarantined: int
    invalid_date_rows_quarantined: int
    negative_or_zero_rows_quarantined: int
    imputed_customer_names: int
    imputed_discounts: int
    derived_sales_rows: int
    clean_total_sales: float
    clean_total_profit: float
    clean_distinct_orders: int
    min_order_date: str
    max_order_date: str


def _normalize_col_name(name: str) -> str:
    return re.sub(r"\s+", " ", str(name).strip().lower())


def standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Map raw CSV headers onto canonical snake_case schema names."""
    lookup: dict[str, str] = {}
    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            lookup[_normalize_col_name(alias)] = canonical

    rename_map: dict[str, str] = {}
    for col in df.columns:
        norm = _normalize_col_name(col)
        if norm in lookup:
            rename_map[col] = lookup[norm]
        else:
            rename_map[col] = norm.replace(" ", "_").replace("-", "_")

    standardized = df.rename(columns=rename_map).copy()

    # Fill optional structural columns with sensible defaults if an external Kaggle CSV omits them
    defaults: dict[str, Any] = {
        "ship_mode": "Standard Class",
        "customer_name": "Unknown Customer",
        "segment": "Consumer",
        "state": "Unknown",
        "city": "Unknown",
        "postal_code": "00000",
        "sub_category": "General",
        "discount_pct": 0.0,
    }
    for col, default_val in defaults.items():
        if col not in standardized.columns:
            standardized[col] = default_val

    if "customer_id" not in standardized.columns:
        standardized["customer_id"] = [f"CUST-AUTO-{i+1}" for i in range(len(standardized))]
    if "product_name" not in standardized.columns and "product_id" in standardized.columns:
        standardized["product_name"] = standardized["product_id"].astype(str)
    if "ship_date" not in standardized.columns and "order_date" in standardized.columns:
        standardized["ship_date"] = standardized["order_date"]

    return standardized


def parse_flexible_date(series: pd.Series) -> pd.Series:
    """Parse mixed date formats safely; invalid dates become NaT."""
    parsed = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    remaining_mask = series.notna() & (series.astype(str).str.strip() != "")

    for fmt in VALID_DATE_FORMATS:
        if not remaining_mask.any():
            break
        candidate = pd.to_datetime(
            series.loc[remaining_mask].astype(str).str.strip(),
            format=fmt,
            errors="coerce",
        )
        valid_now = candidate.notna()
        if valid_now.any():
            parsed.loc[candidate.index[valid_now]] = candidate.loc[valid_now]
            remaining_mask.loc[candidate.index[valid_now]] = False

    # Final fallback for ISO timestamps with time components
    if remaining_mask.any():
        fallback = pd.to_datetime(
            series.loc[remaining_mask].astype(str).str.strip(),
            format="ISO8601",
            errors="coerce",
        )
        valid_fb = fallback.notna()
        if valid_fb.any():
            parsed.loc[fallback.index[valid_fb]] = fallback.loc[valid_fb]

    return parsed


def _clean_text_column(series: pd.Series, title_case: bool = False) -> pd.Series:
    cleaned = series.where(series.notna(), None)
    def _norm(val: Any) -> Any:
        if val is None or (isinstance(val, float) and np.isnan(val)):
            return None
        s = re.sub(r"\s+", " ", str(val).strip())
        if not s or s.lower() in {"nan", "none", "null", "na", "n/a"}:
            return None
        return s.title() if title_case else s
    return cleaned.map(_norm)


def clean_sales_dataframe(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, DataQualitySummary]:
    """Clean raw sales dataframe and return (clean_df, quarantine_df, summary)."""
    raw_count = len(raw_df)
    df = standardize_columns(raw_df)

    # Normalize string columns
    for col in ("order_id", "customer_id", "customer_name", "product_id", "product_name", "postal_code"):
        if col in df.columns:
            df[col] = _clean_text_column(df[col], title_case=False)

    for col in ("region", "category", "sub_category", "segment", "ship_mode", "state", "city"):
        if col in df.columns:
            df[col] = _clean_text_column(df[col], title_case=True)

    # Coerce numeric columns
    for num_col in ("quantity", "unit_price", "discount_pct", "sales_amount", "profit_amount"):
        if num_col in df.columns:
            df[num_col] = pd.to_numeric(df[num_col], errors="coerce")

    # Impute recoverable non-critical nulls
    imputed_customer_names = int(df["customer_name"].isna().sum())
    df["customer_name"] = df["customer_name"].fillna("Unknown Customer")

    imputed_discounts = int(df["discount_pct"].isna().sum())
    df["discount_pct"] = df["discount_pct"].fillna(0.0).clip(lower=0.0, upper=0.95)

    # Derive sales_amount when missing but quantity & unit_price exist
    can_derive_sales = (
        df["sales_amount"].isna()
        & df["quantity"].notna()
        & df["unit_price"].notna()
    )
    derived_sales_rows = int(can_derive_sales.sum())
    if derived_sales_rows > 0:
        df.loc[can_derive_sales, "sales_amount"] = (
            df.loc[can_derive_sales, "quantity"]
            * df.loc[can_derive_sales, "unit_price"]
            * (1.0 - df.loc[can_derive_sales, "discount_pct"])
        ).round(2)

    # Derive unit_price if missing but sales_amount & positive quantity exist
    if "unit_price" not in df.columns:
        df["unit_price"] = np.nan
    can_derive_unit_price = (
        df["unit_price"].isna()
        & df["sales_amount"].notna()
        & df["quantity"].notna()
        & (df["quantity"] > 0)
    )
    if can_derive_unit_price.any():
        denom = df.loc[can_derive_unit_price, "quantity"] * (1.0 - df.loc[can_derive_unit_price, "discount_pct"]).replace(0, 1.0)
        df.loc[can_derive_unit_price, "unit_price"] = (df.loc[can_derive_unit_price, "sales_amount"] / denom).round(2)

    # Parse dates
    df["_parsed_order_date"] = parse_flexible_date(df["order_date"])
    df["_parsed_ship_date"] = parse_flexible_date(df["ship_date"])
    # If ship_date missing/invalid while order_date is valid, fall back to order_date
    missing_ship = df["_parsed_ship_date"].isna() & df["_parsed_order_date"].notna()
    df.loc[missing_ship, "_parsed_ship_date"] = df.loc[missing_ship, "_parsed_order_date"]

    quarantine_frames: list[pd.DataFrame] = []

    def _quarantine(mask: pd.Series, reason: str) -> None:
        nonlocal df
        if mask.any():
            q = df.loc[mask].copy()
            q["quarantine_reason"] = reason
            quarantine_frames.append(q)
            df = df.loc[~mask].copy()

    # Step 1: Exact duplicate rows (check across core raw business columns)
    exact_dup_mask = df.duplicated(keep="first")
    exact_dups_removed = int(exact_dup_mask.sum())
    _quarantine(exact_dup_mask, "Exact duplicate row")

    # Step 2: Critical null check
    critical_null_mask = (
        df["order_id"].isna()
        | df["product_id"].isna()
        | df["region"].isna()
        | df["order_date"].isna()
        | df["sales_amount"].isna()
        | df["quantity"].isna()
    )
    null_critical_count = int(critical_null_mask.sum())
    _quarantine(critical_null_mask, "Missing critical field (order_id, product_id, region, order_date, quantity, or sales_amount)")

    # Step 3: Invalid / unparseable order_date
    invalid_date_mask = df["_parsed_order_date"].isna()
    invalid_date_count = int(invalid_date_mask.sum())
    _quarantine(invalid_date_mask, "Invalid or unparseable order_date")

    # Step 4: Negative or zero quantity / unit_price / sales_amount
    neg_or_zero_mask = (
        (df["quantity"] <= 0)
        | (df["sales_amount"] <= 0)
        | (df["unit_price"].notna() & (df["unit_price"] <= 0))
    )
    neg_count = int(neg_or_zero_mask.sum())
    _quarantine(neg_or_zero_mask, "Negative or zero quantity, unit_price, or sales_amount")

    # Step 5: Business-key deduplication on (order_id, product_id)
    key_dup_mask = df.duplicated(subset=["order_id", "product_id"], keep="first")
    key_dups_removed = int(key_dup_mask.sum())
    _quarantine(key_dup_mask, "Duplicate business key (order_id, product_id)")

    # Standardize final clean columns
    df["order_date"] = df["_parsed_order_date"].dt.strftime("%Y-%m-%d")
    df["ship_date"] = df["_parsed_ship_date"].dt.strftime("%Y-%m-%d")
    df["date_key"] = df["_parsed_order_date"].dt.strftime("%Y%m%d").astype(int)
    df["ship_date_key"] = df["_parsed_ship_date"].dt.strftime("%Y%m%d").astype(int)
    df["year_num"] = df["_parsed_order_date"].dt.year.astype(int)
    df["quarter_num"] = df["_parsed_order_date"].dt.quarter.astype(int)
    df["month_num"] = df["_parsed_order_date"].dt.month.astype(int)
    df["month_name"] = df["_parsed_order_date"].dt.strftime("%b")
    df["year_month"] = df["_parsed_order_date"].dt.strftime("%Y-%m")

    df["quantity"] = df["quantity"].round().astype(int)
    df["unit_price"] = df["unit_price"].round(2)
    df["discount_pct"] = df["discount_pct"].round(4)
    df["sales_amount"] = df["sales_amount"].round(2)

    if "profit_amount" not in df.columns or df["profit_amount"].isna().any():
        # If an external dataset lacks profit, assume a conservative 20% baseline margin where missing
        missing_profit = df["profit_amount"].isna() if "profit_amount" in df.columns else pd.Series(True, index=df.index)
        if "profit_amount" not in df.columns:
            df["profit_amount"] = (df["sales_amount"] * 0.20).round(2)
        else:
            df.loc[missing_profit, "profit_amount"] = (df.loc[missing_profit, "sales_amount"] * 0.20).round(2)

    df["profit_amount"] = df["profit_amount"].round(2)
    df["cost_amount"] = (df["sales_amount"] - df["profit_amount"]).round(2)
    df["postal_code"] = df["postal_code"].fillna("00000").astype(str).str.replace(r"\.0$", "", regex=True)

    clean_df = df[OUTPUT_COLUMNS].sort_values(["order_date", "order_id", "product_id"]).reset_index(drop=True)

    if quarantine_frames:
        quarantine_df = pd.concat(quarantine_frames, ignore_index=True)
        drop_helper_cols = [c for c in ("_parsed_order_date", "_parsed_ship_date") if c in quarantine_df.columns]
        if drop_helper_cols:
            quarantine_df = quarantine_df.drop(columns=drop_helper_cols)
    else:
        quarantine_df = pd.DataFrame(columns=list(df.columns) + ["quarantine_reason"])

    summary = DataQualitySummary(
        raw_row_count=raw_count,
        clean_row_count=len(clean_df),
        quarantined_row_count=len(quarantine_df),
        exact_duplicates_removed=exact_dups_removed,
        key_duplicates_removed=key_dups_removed,
        null_critical_rows_quarantined=null_critical_count,
        invalid_date_rows_quarantined=invalid_date_count,
        negative_or_zero_rows_quarantined=neg_count,
        imputed_customer_names=imputed_customer_names,
        imputed_discounts=imputed_discounts,
        derived_sales_rows=derived_sales_rows,
        clean_total_sales=round(float(clean_df["sales_amount"].sum()), 2) if len(clean_df) else 0.0,
        clean_total_profit=round(float(clean_df["profit_amount"].sum()), 2) if len(clean_df) else 0.0,
        clean_distinct_orders=int(clean_df["order_id"].nunique()) if len(clean_df) else 0,
        min_order_date=str(clean_df["order_date"].min()) if len(clean_df) else "",
        max_order_date=str(clean_df["order_date"].max()) if len(clean_df) else "",
    )
    return clean_df, quarantine_df, summary


def write_data_quality_report(
    summary: DataQualitySummary,
    quarantine_df: pd.DataFrame,
    report_md_path: Path,
    metrics_json_path: Path,
) -> None:
    """Persist markdown and JSON data quality reports."""
    report_md_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_json_path.parent.mkdir(parents=True, exist_ok=True)

    metrics_json_path.write_text(json.dumps(asdict(summary), indent=2), encoding="utf-8")

    retention_pct = (summary.clean_row_count / summary.raw_row_count * 100.0) if summary.raw_row_count else 0.0
    reason_counts = (
        quarantine_df["quarantine_reason"].value_counts().to_dict()
        if len(quarantine_df) and "quarantine_reason" in quarantine_df.columns
        else {}
    )

    lines = [
        "# Data Quality Report",
        "",
        "Automated profiling, cleaning, and quarantine summary generated by `src/clean_sales.py`.",
        "",
        "## 1. Record Volume & Completeness Summary",
        "",
        "| Metric | Value |",
        "|--------|-------|",
        f"| Raw Input Rows | {summary.raw_row_count:,} |",
        f"| Clean Validated Rows | {summary.clean_row_count:,} ({retention_pct:.2f}%) |",
        f"| Quarantined Rows | {summary.quarantined_row_count:,} |",
        f"| Clean Distinct Orders | {summary.clean_distinct_orders:,} |",
        f"| Clean Total Sales | ${summary.clean_total_sales:,.2f} |",
        f"| Clean Total Profit | ${summary.clean_total_profit:,.2f} |",
        f"| Reporting Date Range | {summary.min_order_date} to {summary.max_order_date} |",
        "",
        "## 2. Anomaly Detection & Remediation Breakdown",
        "",
        "| Check / Remediation Rule | Count | Action Taken |",
        "|--------------------------|-------|--------------|",
        f"| Exact Duplicate Rows | {summary.exact_duplicates_removed:,} | Quarantined duplicate occurrences |",
        f"| Business Key Duplicates (`order_id + product_id`) | {summary.key_duplicates_removed:,} | Retained first valid line, quarantined duplicates |",
        f"| Critical Null Fields | {summary.null_critical_rows_quarantined:,} | Quarantined rows missing required keys/amounts |",
        f"| Invalid / Unparseable `order_date` | {summary.invalid_date_rows_quarantined:,} | Quarantined after multi-format parser check |",
        f"| Negative or Zero Amounts / Quantities | {summary.negative_or_zero_rows_quarantined:,} | Quarantined invalid negative/zero records |",
        f"| Missing `customer_name` | {summary.imputed_customer_names:,} | Imputed `'Unknown Customer'` |",
        f"| Missing `discount_pct` | {summary.imputed_discounts:,} | Imputed `0.0` |",
        f"| Missing `sales_amount` (recoverable) | {summary.derived_sales_rows:,} | Derived from `quantity * unit_price * (1 - discount_pct)` |",
        "",
        "## 3. Quarantine Reasons Breakdown",
        "",
    ]
    if reason_counts:
        lines.append("| Quarantine Reason | Rows |")
        lines.append("|-------------------|------|")
        for reason, cnt in reason_counts.items():
            lines.append(f"| {reason} | {cnt:,} |")
    else:
        lines.append("No rows were quarantined.")

    lines.extend([
        "",
        "## 4. Standardized Formats Applied",
        "- All dates normalized to ISO-8601 (`YYYY-MM-DD`) and integer surrogate `date_key` (`YYYYMMDD`).",
        "- Categorical text (`region`, `category`, `sub_category`, `segment`, `ship_mode`) trimmed and title-cased.",
        "- Numeric columns rounded deterministically (`sales_amount`, `profit_amount`, `cost_amount`, `unit_price` to 2 decimals).",
    ])

    report_md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_cleaning(
    input_csv: Path,
    clean_csv: Path,
    quarantine_csv: Path,
    report_md: Path,
    metrics_json: Path,
) -> tuple[pd.DataFrame, pd.DataFrame, DataQualitySummary]:
    raw_df = pd.read_csv(input_csv)
    clean_df, quarantine_df, summary = clean_sales_dataframe(raw_df)

    clean_csv.parent.mkdir(parents=True, exist_ok=True)
    quarantine_csv.parent.mkdir(parents=True, exist_ok=True)
    clean_df.to_csv(clean_csv, index=False)
    quarantine_df.to_csv(quarantine_csv, index=False)
    write_data_quality_report(summary, quarantine_df, report_md, metrics_json)
    return clean_df, quarantine_df, summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean raw retail sales CSV and emit data quality report.")
    parser.add_argument("--input", type=Path, default=Path("data/raw/retail_sales_raw.csv"))
    parser.add_argument("--output", type=Path, default=Path("data/processed/clean_retail_sales.csv"))
    parser.add_argument("--quarantine", type=Path, default=Path("data/processed/quarantine_rows.csv"))
    parser.add_argument("--report", type=Path, default=Path("reports/data_quality_report.md"))
    parser.add_argument("--metrics", type=Path, default=Path("reports/data_quality_metrics.json"))
    args = parser.parse_args()

    _, _, summary = run_cleaning(args.input, args.output, args.quarantine, args.report, args.metrics)
    print(
        f"Cleaned {summary.raw_row_count} raw rows -> {summary.clean_row_count} valid rows "
        f"({summary.quarantined_row_count} quarantined). Total Sales: ${summary.clean_total_sales:,.2f}"
    )


if __name__ == "__main__":
    main()
