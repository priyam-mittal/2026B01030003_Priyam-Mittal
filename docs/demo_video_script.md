# Demo Video Script & Walkthrough Guide (3-4 Minutes)

Use this storyboard when recording your portfolio walkthrough (`Loom`, `OBS`, or `Clipchamp`):

## 0:00 - 0:30 | Problem & Architecture
- Show `README.md` and `docs/star_schema.png`.
- Explain the business need: retail leadership needs a reconciled Sales Performance Dashboard built on dirty Kaggle-style CSV order exports.
- Walk through the end-to-end stack: **Python (`pandas`) -> Oracle SQL Star Schema -> Power BI Dashboard**.

## 0:30 - 1:30 | Python Data Cleaning & Data Quality Report
- Open `src/clean_sales.py` and run `python -m src.run_pipeline`.
- Highlight the 4 key data quality rules handled automatically:
  1. Exact & order-line duplicate removal
  2. Missing `customer_id`, `region`, or `product_id` imputation/quarantine
  3. Negative/zero `quantity` and `sales_amount` validation
  4. Mixed & invalid date parsing (`MM/DD/YYYY`, `YYYY-MM-DD`, `DD-Mon-YYYY`, `2024-02-30`)
- Open `reports/data_quality_report.md` to show exact row counts before/after cleaning.

## 1:30 - 2:30 | Oracle SQL Star Schema & Window Functions
- Open `sql/oracle/01_ddl_star_schema.sql` and `sql/oracle/03_analytical_queries.sql`.
- Highlight:
  - Star schema (`FACT_SALES`, `DIM_DATE`, `DIM_PRODUCT`, `DIM_CUSTOMER`, `DIM_REGION`)
  - `GROUP BY` aggregations and window functions (`DENSE_RANK()` for Top 10 Products, `LAG()` for MoM growth %, `SUM() OVER` for running YTD revenue)
  - Reconciliation query confirming `0.00%` variance vs cleaned CSV.

## 2:30 - 3:30 | Power BI Dashboard & Test Case Verification
- Open Power BI Desktop (`powerbi/SalesPerformanceDashboard.pbip` or `.pbix`) or `dashboard/index.html`.
- Demonstrate:
  - **6 KPI Cards** (Total Sales, Total Profit, Profit Margin %, Total Orders, AOV, MoM Growth %)
  - **Region Slicer** + **Category Slicer** + **Segment Slicer** + **Date Slicer**
  - **Drill-down** from Category -> Sub-Category -> Product Name and Region -> State -> City.
- Run `python -m unittest discover -s tests -v` to show all automated test cases passing.
