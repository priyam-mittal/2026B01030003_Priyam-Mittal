-- ============================================================================
-- 02_load_and_transform.sql
-- Idempotent MERGE load from STG_RETAIL_SALES into Dimensions and FACT_SALES
-- ============================================================================

-- 1. Populate DIM_DATE from both order_date and ship_date
MERGE INTO DIM_DATE tgt
USING (
    SELECT DISTINCT
        TO_NUMBER(TO_CHAR(dt, 'YYYYMMDD')) AS date_key,
        dt AS full_date,
        EXTRACT(YEAR FROM dt) AS year_num,
        TO_NUMBER(TO_CHAR(dt, 'Q')) AS quarter_num,
        EXTRACT(MONTH FROM dt) AS month_num,
        TO_CHAR(dt, 'Mon', 'NLS_DATE_LANGUAGE=ENGLISH') AS month_name,
        TO_CHAR(dt, 'YYYY-MM') AS year_month,
        TO_CHAR(dt, 'Dy', 'NLS_DATE_LANGUAGE=ENGLISH') AS day_name,
        CASE WHEN TO_CHAR(dt, 'DY', 'NLS_DATE_LANGUAGE=ENGLISH') IN ('SAT', 'SUN') THEN 'Y' ELSE 'N' END AS is_weekend
    FROM (
        SELECT TRUNC(order_date) AS dt FROM STG_RETAIL_SALES
        UNION
        SELECT TRUNC(ship_date) AS dt FROM STG_RETAIL_SALES
    )
) src
ON (tgt.date_key = src.date_key)
WHEN NOT MATCHED THEN
    INSERT (date_key, full_date, year_num, quarter_num, month_num, month_name, year_month, day_name, is_weekend)
    VALUES (src.date_key, src.full_date, src.year_num, src.quarter_num, src.month_num, src.month_name, src.year_month, src.day_name, src.is_weekend);

-- 2. Populate DIM_PRODUCT
MERGE INTO DIM_PRODUCT tgt
USING (
    SELECT
        product_id,
        MAX(product_name) AS product_name,
        MAX(category) AS category,
        MAX(sub_category) AS sub_category,
        ROUND(MEDIAN(unit_price), 2) AS standard_price
    FROM STG_RETAIL_SALES
    GROUP BY product_id
) src
ON (tgt.product_id = src.product_id)
WHEN MATCHED THEN
    UPDATE SET
        tgt.product_name = src.product_name,
        tgt.category = src.category,
        tgt.sub_category = src.sub_category,
        tgt.standard_price = src.standard_price
WHEN NOT MATCHED THEN
    INSERT (product_id, product_name, category, sub_category, standard_price)
    VALUES (src.product_id, src.product_name, src.category, src.sub_category, src.standard_price);

-- 3. Populate DIM_CUSTOMER
MERGE INTO DIM_CUSTOMER tgt
USING (
    SELECT
        customer_id,
        MAX(customer_name) AS customer_name,
        MAX(segment) AS segment
    FROM STG_RETAIL_SALES
    GROUP BY customer_id
) src
ON (tgt.customer_id = src.customer_id)
WHEN MATCHED THEN
    UPDATE SET
        tgt.customer_name = src.customer_name,
        tgt.segment = src.segment
WHEN NOT MATCHED THEN
    INSERT (customer_id, customer_name, segment)
    VALUES (src.customer_id, src.customer_name, src.segment);

-- 4. Populate DIM_REGION
MERGE INTO DIM_REGION tgt
USING (
    SELECT DISTINCT region, state, city, postal_code
    FROM STG_RETAIL_SALES
) src
ON (
    tgt.region_name = src.region
    AND tgt.state_name = src.state
    AND tgt.city_name = src.city
    AND tgt.postal_code = src.postal_code
)
WHEN NOT MATCHED THEN
    INSERT (region_name, state_name, city_name, postal_code)
    VALUES (src.region, src.state, src.city, src.postal_code);

-- 5. Load FACT_SALES (deduplicated at order_id + product_key grain)
MERGE INTO FACT_SALES tgt
USING (
    SELECT
        s.order_id,
        TO_NUMBER(TO_CHAR(s.order_date, 'YYYYMMDD')) AS date_key,
        TO_NUMBER(TO_CHAR(s.ship_date, 'YYYYMMDD')) AS ship_date_key,
        p.product_key,
        c.customer_key,
        r.region_key,
        s.ship_mode,
        s.quantity,
        s.unit_price,
        s.discount_pct,
        s.sales_amount,
        s.cost_amount,
        s.profit_amount
    FROM STG_RETAIL_SALES s
    JOIN DIM_PRODUCT p  ON s.product_id = p.product_id
    JOIN DIM_CUSTOMER c ON s.customer_id = c.customer_id
    JOIN DIM_REGION r   ON s.region = r.region_name
                       AND s.state = r.state_name
                       AND s.city = r.city_name
                       AND s.postal_code = r.postal_code
) src
ON (tgt.order_id = src.order_id AND tgt.product_key = src.product_key)
WHEN MATCHED THEN
    UPDATE SET
        tgt.quantity = src.quantity,
        tgt.sales_amount = src.sales_amount,
        tgt.cost_amount = src.cost_amount,
        tgt.profit_amount = src.profit_amount
WHEN NOT MATCHED THEN
    INSERT (
        order_id, date_key, ship_date_key, product_key, customer_key, region_key,
        ship_mode, quantity, unit_price, discount_pct, sales_amount, cost_amount, profit_amount
    )
    VALUES (
        src.order_id, src.date_key, src.ship_date_key, src.product_key, src.customer_key, src.region_key,
        src.ship_mode, src.quantity, src.unit_price, src.discount_pct, src.sales_amount, src.cost_amount, src.profit_amount
    );

COMMIT;
