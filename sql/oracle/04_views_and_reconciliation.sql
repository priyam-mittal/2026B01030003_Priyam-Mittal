-- ============================================================================
-- 04_views_and_reconciliation.sql
-- Power BI Consumption Views & Staging-to-Warehouse Reconciliation Check
-- ============================================================================

CREATE OR REPLACE VIEW VW_SALES_EXECUTIVE_KPI AS
SELECT
    COUNT(*)                                                     AS total_line_items,
    COUNT(DISTINCT f.order_id)                                   AS total_orders,
    SUM(f.quantity)                                              AS total_units_sold,
    ROUND(SUM(f.sales_amount), 2)                                AS total_sales,
    ROUND(SUM(f.profit_amount), 2)                               AS total_profit,
    ROUND(SUM(f.profit_amount) * 100 / NULLIF(SUM(f.sales_amount), 0), 2) AS profit_margin_pct,
    ROUND(SUM(f.sales_amount) / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS avg_order_value
FROM FACT_SALES f;

CREATE OR REPLACE VIEW VW_TOP_10_PRODUCTS AS
WITH product_agg AS (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        p.sub_category,
        SUM(f.quantity)                AS units_sold,
        COUNT(DISTINCT f.order_id)     AS order_count,
        ROUND(SUM(f.sales_amount), 2)  AS total_sales,
        ROUND(SUM(f.profit_amount), 2) AS total_profit,
        ROUND(SUM(f.profit_amount) * 100 / NULLIF(SUM(f.sales_amount), 0), 2) AS profit_margin_pct
    FROM FACT_SALES f
    JOIN DIM_PRODUCT p ON f.product_key = p.product_key
    GROUP BY p.product_id, p.product_name, p.category, p.sub_category
),
ranked AS (
    SELECT
        DENSE_RANK() OVER (ORDER BY total_sales DESC, product_id ASC) AS revenue_rank,
        product_id,
        product_name,
        category,
        sub_category,
        units_sold,
        order_count,
        total_sales,
        total_profit,
        profit_margin_pct,
        ROUND(total_sales * 100 / SUM(total_sales) OVER (), 2) AS sales_share_pct
    FROM product_agg
)
SELECT *
FROM ranked
WHERE revenue_rank <= 10;

CREATE OR REPLACE VIEW VW_MONTHLY_SALES_TREND AS
WITH monthly AS (
    SELECT
        d.year_num,
        d.month_num,
        d.year_month,
        COUNT(DISTINCT f.order_id)     AS order_count,
        SUM(f.quantity)                AS units_sold,
        ROUND(SUM(f.sales_amount), 2)  AS monthly_sales,
        ROUND(SUM(f.profit_amount), 2) AS monthly_profit
    FROM FACT_SALES f
    JOIN DIM_DATE d ON f.date_key = d.date_key
    GROUP BY d.year_num, d.month_num, d.year_month
)
SELECT
    year_num,
    month_num,
    year_month,
    order_count,
    units_sold,
    monthly_sales,
    monthly_profit,
    ROUND(monthly_profit * 100 / NULLIF(monthly_sales, 0), 2) AS profit_margin_pct,
    ROUND(
        SUM(monthly_sales) OVER (
            PARTITION BY year_num
            ORDER BY month_num
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ),
        2
    ) AS ytd_running_sales,
    ROUND(
        (monthly_sales - LAG(monthly_sales) OVER (ORDER BY year_num, month_num)) * 100
        / NULLIF(LAG(monthly_sales) OVER (ORDER BY year_num, month_num), 0),
        2
    ) AS mom_growth_pct
FROM monthly;

CREATE OR REPLACE VIEW VW_REGIONAL_PERFORMANCE AS
SELECT
    RANK() OVER (ORDER BY SUM(f.sales_amount) DESC)              AS region_rank,
    r.region_name                                                AS region,
    COUNT(DISTINCT f.order_id)                                   AS total_orders,
    COUNT(*)                                                     AS line_items,
    SUM(f.quantity)                                              AS total_units,
    ROUND(SUM(f.sales_amount), 2)                                AS total_sales,
    ROUND(SUM(f.profit_amount), 2)                               AS total_profit,
    ROUND(SUM(f.profit_amount) * 100 / NULLIF(SUM(f.sales_amount), 0), 2) AS profit_margin_pct,
    ROUND(SUM(f.sales_amount) / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS avg_order_value,
    ROUND(SUM(f.sales_amount) * 100 / SUM(SUM(f.sales_amount)) OVER (), 2) AS sales_share_pct
FROM FACT_SALES f
JOIN DIM_REGION r ON f.region_key = r.region_key
GROUP BY r.region_name;

-- Denormalized reporting view for Power BI DirectQuery/Import convenience
CREATE OR REPLACE VIEW VW_POWERBI_SALES_MODEL AS
SELECT
    f.sales_key,
    f.order_id,
    d.full_date     AS order_date,
    d.year_num,
    d.quarter_num,
    d.month_num,
    d.month_name,
    d.year_month,
    sd.full_date    AS ship_date,
    f.ship_mode,
    c.customer_id,
    c.customer_name,
    c.segment,
    r.region_name   AS region,
    r.state_name    AS state,
    r.city_name     AS city,
    r.postal_code,
    p.product_id,
    p.product_name,
    p.category,
    p.sub_category,
    f.quantity,
    f.unit_price,
    f.discount_pct,
    f.sales_amount,
    f.cost_amount,
    f.profit_amount
FROM FACT_SALES f
JOIN DIM_DATE     d  ON f.date_key      = d.date_key
JOIN DIM_DATE     sd ON f.ship_date_key = sd.date_key
JOIN DIM_PRODUCT  p  ON f.product_key   = p.product_key
JOIN DIM_CUSTOMER c  ON f.customer_key  = c.customer_key
JOIN DIM_REGION   r  ON f.region_key    = r.region_key;

-- Staging vs Fact Reconciliation Audit Query (Acceptance Criterion <= 0.1% variance)
SELECT
    stg.stg_rows,
    fct.fact_rows,
    stg.stg_total_sales,
    fct.fact_total_sales,
    ROUND(ABS(stg.stg_total_sales - fct.fact_total_sales) * 100 / NULLIF(stg.stg_total_sales, 0), 6) AS sales_variance_pct,
    CASE
        WHEN stg.stg_rows = fct.fact_rows
         AND ABS(stg.stg_total_sales - fct.fact_total_sales) * 100 / NULLIF(stg.stg_total_sales, 0) <= 0.1
        THEN 'PASS'
        ELSE 'FAIL'
    END AS reconciliation_status
FROM (
    SELECT COUNT(*) AS stg_rows, ROUND(SUM(sales_amount), 2) AS stg_total_sales
    FROM STG_RETAIL_SALES
) stg
CROSS JOIN (
    SELECT COUNT(*) AS fact_rows, ROUND(SUM(sales_amount), 2) AS fact_total_sales
    FROM FACT_SALES
) fct;
