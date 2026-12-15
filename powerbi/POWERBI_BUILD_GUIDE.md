# Power BI Desktop Build Guide (`.pbix`)

Follow this checklist in **Power BI Desktop** to build and save `powerbi/SalesPerformanceDashboard.pbix` using the reconciled dataset and DAX measures.

> **Note:** A live offline interactive preview (`dashboard/index.html`) is already included in this repository with identical KPIs, slicers, and reconciled numbers so you can inspect and verify every metric without Power BI Desktop installed.

---

## Step 1: Connect Data
1. Open **Power BI Desktop** -> **Get Data** -> **Blank Query** -> **Advanced Editor**.
2. Paste Option A (CSV) or Option B (Oracle `VW_POWERBI_SALES_MODEL`) from [power_query_m.pq](power_query_m.pq).
3. Rename the query to `FACT_SALES` (or split into `FACT_SALES`, `DIM_DATE`, `DIM_PRODUCT`, `DIM_CUSTOMER`, `DIM_REGION` when connecting directly to Oracle).
4. Mark `DIM_DATE` as a **Date Table** (`full_date`) for Time Intelligence (`MoM Sales Growth %`, `YTD Sales`).

## Step 2: Add DAX Measures
Create a `_Measures` display table and paste the measures from [dax_measures.dax](dax_measures.dax):
- `Total Sales` (Currency `$#,##0.00`)
- `Total Profit` (Currency `$#,##0.00`)
- `Profit Margin %` (Percentage `0.00%`)
- `Total Orders` (Whole Number `#,##0`)
- `Average Order Value` (Currency `$#,##0.00`)
- `MoM Sales Growth %` (Percentage `+0.00%;-0.00%;0.00%`)

## Step 3: Build Visual Layout (Page 1: Executive Sales Performance)

### Top Row — 6 KPI Cards
1. **Total Sales**
2. **Total Profit**
3. **Profit Margin %**
4. **Total Orders**
5. **Average Order Value**
6. **MoM Sales Growth %**

### Left Filter Pane / Header Bar — 4 Slicers
1. **Region Slicer** (`DIM_REGION[region_name]` — Tile or Dropdown)
2. **Date / Year Slicer** (`DIM_DATE[year_num]` & `DIM_DATE[year_month]`)
3. **Category Slicer** (`DIM_PRODUCT[category]`)
4. **Segment Slicer** (`DIM_CUSTOMER[segment]`)

### Main Visual Canvas (with Drill-Down Hierarchies)
1. **Monthly Sales & Profit Trend** (Line and Clustered Column Chart)
   - Axis hierarchy: `Year` -> `Quarter` -> `Month` (`year_month`)
   - Values: `[Total Sales]`, `[Total Profit]`
2. **Regional Performance** (Clustered Bar Chart + Map/Filled Map)
   - Axis hierarchy: `Region` -> `State` -> `City`
   - Values: `[Total Sales]`, Tooltip: `[Profit Margin %]`, `[Regional Sales Share %]`
3. **Top 10 Products by Sales** (Horizontal Bar Chart)
   - Axis: `product_name`, Value: `[Total Sales]`
   - Visual Filter: `Product Sales Rank <= 10` (or Top N = 10 by `[Total Sales]`)
4. **Category -> Sub-Category -> Product Drill-Down Matrix**
   - Rows: `category` -> `sub_category` -> `product_name`
   - Values: `[Total Sales]`, `[Total Profit]`, `[Profit Margin %]`, `[Total Units Sold]`

## Step 4: Reconciliation Verification in Power BI
Compare Power BI unfiltered KPI cards against `reports/reconciliation_report.md`:
- `Total Sales` matches `clean_retail_sales.csv` and Oracle `VW_SALES_EXECUTIVE_KPI` within **0.1%** (exact 0.00% variance expected).
- Filter `Region = West` (and `East`, `Central`, `South`) and verify each regional card matches `VW_REGIONAL_PERFORMANCE`.

Save the completed workbook as `powerbi/SalesPerformanceDashboard.pbix`.
