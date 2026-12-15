-- SQL*Loader Control File for loading data/processed/clean_retail_sales.csv into STG_RETAIL_SALES
-- Usage: sqlldr userid=user/pass@dsn control=sql/oracle/retail_sales.ctl log=retail_sales.log

OPTIONS (SKIP=1, DIRECT=TRUE, ERRORS=50)
LOAD DATA
INFILE 'data/processed/clean_retail_sales.csv'
TRUNCATE
INTO TABLE STG_RETAIL_SALES
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
    order_id       CHAR,
    order_date     DATE "YYYY-MM-DD",
    ship_date      DATE "YYYY-MM-DD",
    date_key       FILLER,
    ship_date_key  FILLER,
    year_num       FILLER,
    quarter_num    FILLER,
    month_num      FILLER,
    month_name     FILLER,
    year_month     FILLER,
    ship_mode      CHAR,
    customer_id    CHAR,
    customer_name  CHAR,
    segment        CHAR,
    region         CHAR,
    state          CHAR,
    city           CHAR,
    postal_code    CHAR,
    product_id     CHAR,
    category       CHAR,
    sub_category   CHAR,
    product_name   CHAR,
    quantity       INTEGER EXTERNAL,
    unit_price     DECIMAL EXTERNAL,
    discount_pct   DECIMAL EXTERNAL,
    sales_amount   DECIMAL EXTERNAL,
    cost_amount    DECIMAL EXTERNAL,
    profit_amount  DECIMAL EXTERNAL
)
