# Project 1: Sales Performance Dashboard

**Domain:** Retail & E-Commerce  
**Stack:** Python (`pandas`, `numpy`, `matplotlib`), Oracle SQL (`DDL`, `MERGE`, `GROUP BY`, Window Functions, Views), Power BI (`DAX`, `Power Query M`), Automated Testing (`unittest`)

---

## Overview

An industry-grade, end-to-end **Sales Performance Dashboard** analytics pipeline that ingests raw Kaggle-style retail order CSVs, cleans and quarantines data anomalies in `pandas`, models a normalized **Kimball Star Schema** in Oracle SQL, reconciles row counts and total sales across all layers within **0.1%**, and delivers Power BI assets alongside an offline interactive executive dashboard.

---

## Architecture & Star Schema

![Star Schema Diagram](docs/star_schema.png)

- **Fact Table:** `FACT_SALES` (order-line grain: `order_id + product_key`)
- **Dimension Tables:** `DIM_DATE`, `DIM_PRODUCT`, `DIM_CUSTOMER`, `DIM_REGION`
- **Analytical Views:** `VW_SALES_EXECUTIVE_KPI`, `VW_TOP_10_PRODUCTS`, `VW_MONTHLY_SALES_TREND`, `VW_REGIONAL_PERFORMANCE`, `VW_POWERBI_SALES_MODEL`

---

## Project Structure

```text
sales-performance-dashboard/
├── dashboard/
│   ├── index.html                        # Offline interactive dashboard (6 KPIs, 4 slicers, drill-down)
│   └── data/                             # Auto-generated reconciled JSON/JS payload
├── data/
│   ├── raw/retail_sales_raw.csv          # Kaggle-style retail sales CSV (with dirty test cases)
│   └── processed/
│       ├── clean_retail_sales.csv        # Standardized, validated fact CSV
│       ├── quarantine_rows.csv           # Rejected records with quarantine_reason
│       └── sales_warehouse.db            # Local SQLite star-schema verification mirror
├── docs/
│   ├── problem_statement_and_kpis.md     # Problem statement, KPI formulas, acceptance criteria
│   ├── star_schema.md                    # Mermaid ER & data flow diagrams
│   ├── star_schema.png                   # Generated visual ER diagram
│   └── demo_video_script.md              # 3-4 minute portfolio walkthrough storyboard
├── notebooks/
│   └── sales_cleaning_and_eda.ipynb      # Interactive cleaning, EDA & reconciliation notebook
├── powerbi/
│   ├── dax_measures.dax                  # 6+ KPI, MoM, YTD, and Top 10 ranking DAX measures
│   ├── power_query_m.pq                  # Power Query M scripts (CSV & Oracle View options)
│   └── POWERBI_BUILD_GUIDE.md            # Step-by-step guide to build & save .pbix
├── reports/
│   ├── data_quality_report.md            # Automated cleaning & anomaly breakdown
│   ├── reconciliation_report.md          # CSV vs SQL vs Dashboard parity proof (<= 0.1%)
│   ├── insights_summary.md               # Data-driven executive insights
│   └── figures/                          # Publication-ready PNG charts
├── sql/oracle/
│   ├── 01_ddl_star_schema.sql            # Oracle staging + star schema DDL
│   ├── 02_load_and_transform.sql         # Idempotent MERGE load into DIM_* and FACT_SALES
│   ├── 03_analytical_queries.sql         # Joins, GROUP BY, DENSE_RANK, LAG, SUM OVER
│   ├── 04_views_and_reconciliation.sql   # Power BI views & reconciliation audit query
│   └── retail_sales.ctl                  # SQL*Loader control file
├── src/
│   ├── generate_sample_data.py           # Deterministic Kaggle-style CSV generator
│   ├── clean_sales.py                    # pandas cleaning, validation, quarantine & DQ report
│   ├── warehouse_loader.py               # Star-schema loader (local SQLite + optional oracledb)
│   ├── reconcile.py                      # Cross-layer reconciliation engine
│   ├── visualize.py                      # ER diagram, executive charts & insights generator
│   └── run_pipeline.py                   # Single-command end-to-end orchestrator
└── tests/
    └── test_sales_pipeline.py            # Automated tests for all test cases & acceptance criteria
```

---

## Quick Start

### 1. Run the Full End-to-End Pipeline
```bash
python -m src.run_pipeline
```
To run against your own downloaded Kaggle Retail Sales CSV:
```bash
python -m src.run_pipeline --input path/to/kaggle_retail_sales.csv
```

### 2. Run the Automated Test Suite
```bash
python -m unittest discover -s tests -v
```

### 3. Open the Interactive Dashboard
Open [dashboard/index.html](dashboard/index.html) directly in any browser (works offline—no server required) to test all **6 KPI cards**, **4 slicers** (`Region`, `Category`, `Segment`, `Year`), **Top 10 products**, **Monthly Trend**, and **Region/Category drill-downs**.

### 4. Deploy to Oracle Database & Power BI Desktop
1. Execute `sql/oracle/01_ddl_star_schema.sql` in Oracle Database.
2. Load `data/processed/clean_retail_sales.csv` using `sqlldr` with `sql/oracle/retail_sales.ctl` (or set `ORACLE_USER`, `ORACLE_PASSWORD`, `ORACLE_DSN` before running `python -m src.run_pipeline`).
3. Run `sql/oracle/02_load_and_transform.sql` and `sql/oracle/04_views_and_reconciliation.sql`.
4. Follow [powerbi/POWERBI_BUILD_GUIDE.md](powerbi/POWERBI_BUILD_GUIDE.md) to connect Power BI Desktop and save `SalesPerformanceDashboard.pbix`.

---

## Key Test Cases & Acceptance Criteria Verified

| Test Case / Criterion | Implementation | Verification |
|---|---|---|
| Null & duplicate rows | Imputes recoverable fields; quarantines critical nulls, exact & `(order_id, product_id)` duplicates | `test_null_and_duplicate_handling` |
| Negative / zero amounts | Quarantines `quantity <= 0`, `unit_price <= 0`, `sales_amount <= 0` | `test_negative_and_zero_amounts_quarantined` |
| Date format errors | Multi-format parser (`YYYY-MM-DD`, `MM/DD/YYYY`, `DD-Mon-YYYY`); quarantines invalid dates like `2024-02-30` | `test_mixed_and_invalid_date_formats` |
| Region slicer | Normalizes whitespace/casing (`" west "` -> `"West"`) and reconciles regional totals | `test_region_slicer_normalization_and_warehouse_parity` |
| Top 10 & Monthly Trend | Validated parity between `pandas` and Oracle-equivalent SQL views (`DENSE_RANK`, `LAG`, `SUM OVER`) | `reports/reconciliation_report.md` |
| Total Sales <= 0.1% variance | Automated cross-layer check across CSV, SQL `FACT_SALES`, and Dashboard payload | `test_reconciliation_within_0_1_percent` |
| >= 5 KPIs & >= 3 slicers | 6 KPI cards + 4 interactive slicers + drill-down | `test_dashboard_has_at_least_5_kpis_and_3_slicers` |
