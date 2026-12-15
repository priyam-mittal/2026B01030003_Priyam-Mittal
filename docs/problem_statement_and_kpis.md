# Project 1: Sales Performance Dashboard

**Domain:** Retail and E-Commerce  
**Tech Stack:** Python (`pandas`), Oracle SQL, Power BI  

---

## 1. Problem Statement

Retail and e-commerce leadership lacks a single reconciled source of truth for revenue, profitability, regional performance, and product demand. Raw order exports from transactional systems and third-party marketplaces (e.g., Kaggle Retail / Superstore CSV extracts) suffer from:
- Duplicate order-line records caused by batch export retries
- Missing customer, product, or region attributes (`NULL`s)
- Negative quantities or sales amounts from unflagged return/void entries or ingestion corruption
- Inconsistent date formats (`YYYY-MM-DD`, `MM/DD/YYYY`, `DD-Mon-YYYY`, and invalid calendar dates)
- Unreconciled discrepancies between raw CSV extracts, SQL data warehouse tables, and BI dashboard visuals

**Objective:** Build an automated, auditable end-to-end analytics pipeline that ingests and cleans raw retail sales CSV data with `pandas`, loads a normalized star schema in Oracle SQL, computes analytical metrics using SQL joins, `GROUP BY`, and window functions, and delivers an interactive Power BI Executive Dashboard reconciled within **0.1%** of the valid source totals.

---

## 2. Core Business Questions

1. **Revenue & Profitability:** What are total sales, net profit, profit margin, and average order value (AOV) across the reporting period?
2. **Product Performance:** Which **Top 10 products** drive the highest revenue and profit, and how concentrated is revenue among top SKUs?
3. **Temporal Trends:** How do monthly sales and orders trend over time, and what is the Month-over-Month (MoM) growth rate?
4. **Regional Mix:** How do North, South, East, West (and sub-regions/states) compare in sales share, order volume, and margin?
5. **Customer & Segment Contribution:** Which customer segments (Consumer, Corporate, Home Office) and categories (Technology, Furniture, Office Supplies) yield the highest margins?

---

## 3. KPI Definitions & Formulas

At least **5 core KPIs** (6 implemented across SQL views, Power BI DAX, and the interactive dashboard):

| # | KPI Name | Business Definition | Formula / Calculation | Target / Acceptance Criteria |
|---|----------|---------------------|-----------------------|------------------------------|
| 1 | **Total Sales (Revenue)** | Gross recognized sales across valid order lines | `SUM(sales_amount)` | Reconciles within `<= 0.1%` across CSV, SQL, and BI |
| 2 | **Total Profit** | Net profit earned after product cost and discounts | `SUM(profit_amount)` | Reconciles across SQL and BI |
| 3 | **Profit Margin (%)** | Share of revenue retained as profit | `SUM(profit_amount) / SUM(sales_amount) * 100` | Accurate to 2 decimal places under any slicer |
| 4 | **Total Orders** | Count of unique customer orders | `COUNT(DISTINCT order_id)` | Matches SQL `VW_SALES_EXECUTIVE_KPI` |
| 5 | **Average Order Value (AOV)** | Average revenue generated per distinct order | `SUM(sales_amount) / COUNT(DISTINCT order_id)` | Dynamic across Region, Category, Segment, Date |
| 6 | **MoM Sales Growth (%)** | Month-over-month percentage change in revenue | `(Current_Month_Sales - Prior_Month_Sales) / Prior_Month_Sales * 100` | Computed via Oracle `LAG()` and DAX `DATEADD` |

---

## 4. Slicer & Drill-Down Design

At least **3 slicers** (4 implemented):
1. **Region Slicer** (`Region` -> `State` / `City` hierarchy drill-down)
2. **Order Date / Year-Month Slicer** (`Year` -> `Quarter` -> `Month` drill-down)
3. **Product Category Slicer** (`Category` -> `Sub-Category` -> `Product Name` drill-down)
4. **Customer Segment Slicer** (`Consumer`, `Corporate`, `Home Office`)

---

## 5. Measurable Acceptance Criteria

- [x] **Data Quality:** Nulls, duplicate `order_id + product_id` lines, negative/zero amounts, and malformed dates are detected, quarantined/resolved, and documented in `reports/data_quality_report.md`.
- [x] **Reconciliation:** Row counts and `SUM(sales_amount)` match between cleaned CSV, SQL warehouse (`FACT_SALES`), and Power BI/dashboard outputs within **0.1%** (exact 0.0000% variance targeted).
- [x] **Analytical Accuracy:** Top 10 products and monthly revenue trend match between `pandas`, Oracle SQL window-function queries, and dashboard visuals.
- [x] **Dashboard Completeness:** At least 5 KPI cards, 3+ slicers (including Region slicer), trend chart, regional chart, and Top 10 products visual with drill-down.
