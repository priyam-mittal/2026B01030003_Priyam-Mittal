-- ============================================================================
-- 03_analytical_queries.sql
-- Core Oracle SQL Analytics: Joins, GROUP BY, Window Functions
-- ============================================================================

-- 1. Executive KPI Summary
SELECT
    COUNT(*)                                                     AS total_line_items,
    COUNT(DISTINCT f.order_id)                                   AS total_orders,
    SUM(f.quantity)                                              AS total_units_sold,
    ROUND(SUM(f.sales_amount), 2)                                AS total_sales,
    ROUND(SUM(f.profit_amount), 2)                               AS total_profit,
    ROUND(SUM(f.profit_amount) * 100 / NULLIF(SUM(f.sales_amount), 0), 2) AS profit_margin_pct,
    ROUND(SUM(f.sales_amount) / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS avg_order_value
FROM FACT_SALES f;

-- 2. Top 10 Products by Total Sales (DENSE_RANK + Revenue Share Window Function)
WITH product_metrics AS (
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
ranked_products AS (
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
    FROM product_metrics
)
SELECT *
FROM ranked_products
WHERE revenue_rank <= 10
ORDER BY revenue_rank;

-- 3. Monthly Sales Trend with Running YTD Total and MoM Growth % (LAG + SUM OVER)
WITH monthly_sales AS (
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
FROM monthly_sales
ORDER BY year_num, month_num;

-- 4. Regional Performance & Ranking (with Category Breakdown)
SELECT
    RANK() OVER (ORDER BY SUM(f.sales_amount) DESC) AS region_rank,
    r.region_name                                   AS region,
    COUNT(DISTINCT f.order_id)                      AS total_orders,
    ROUND(SUM(f.sales_amount), 2)                   AS total_sales,
    ROUND(SUM(f.profit_amount), 2)                  AS total_profit,
    ROUND(SUM(f.profit_amount) * 100 / NULLIF(SUM(f.sales_amount), 0), 2) AS profit_margin_pct,
    ROUND(SUM(f.sales_amount) * 100 / SUM(SUM(f.sales_amount)) OVER (), 2) AS sales_share_pct
FROM FACT_SALES f
JOIN DIM_REGION r ON f.region_key = r.region_key
GROUP BY r.region_name
ORDER BY total_sales DESC;

-- 5. Regional Top Category Ranking (PARTITION BY region)
SELECT
    r.region_name AS region,
    p.category,
    ROUND(SUM(f.sales_amount), 2) AS category_sales,
    RANK() OVER (PARTITION BY r.region_name ORDER BY SUM(f.sales_amount) DESC) AS category_rank_in_region
FROM FACT_SALES f
JOIN DIM_REGION r  ON f.region_key = r.region_key
JOIN DIM_PRODUCT p ON f.product_key = p.product_key
GROUP BY r.region_name, p.category
ORDER BY r.region_name, category_rank_in_region;
