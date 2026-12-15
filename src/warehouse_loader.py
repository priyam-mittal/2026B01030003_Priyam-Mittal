"""Load cleaned retail sales data into a star-schema SQL warehouse.

Supports:
1. Local SQLite Star Schema mirror (`data/processed/sales_warehouse.db`) with exact
   table/view parity to the Oracle SQL scripts in `sql/oracle/` for zero-config
   execution and automated reconciliation.
2. Optional live Oracle Database loading via `oracledb` when connection env vars
   (`ORACLE_USER`, `ORACLE_PASSWORD`, `ORACLE_DSN`) are provided.
"""

from __future__ import annotations

from contextlib import closing
import os
from pathlib import Path
import sqlite3
import pandas as pd

SQLITE_STAR_SCHEMA_DDL = """
DROP VIEW IF EXISTS VW_REGIONAL_PERFORMANCE;
DROP VIEW IF EXISTS VW_MONTHLY_SALES_TREND;
DROP VIEW IF EXISTS VW_TOP_10_PRODUCTS;
DROP VIEW IF EXISTS VW_SALES_EXECUTIVE_KPI;

DROP TABLE IF EXISTS FACT_SALES;
DROP TABLE IF EXISTS DIM_REGION;
DROP TABLE IF EXISTS DIM_CUSTOMER;
DROP TABLE IF EXISTS DIM_PRODUCT;
DROP TABLE IF EXISTS DIM_DATE;

CREATE TABLE DIM_DATE (
    date_key     INTEGER PRIMARY KEY,
    full_date    TEXT NOT NULL UNIQUE,
    year_num     INTEGER NOT NULL,
    quarter_num  INTEGER NOT NULL,
    month_num    INTEGER NOT NULL,
    month_name   TEXT NOT NULL,
    year_month   TEXT NOT NULL,
    day_name     TEXT NOT NULL,
    is_weekend   TEXT NOT NULL
);

CREATE TABLE DIM_PRODUCT (
    product_key    INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id     TEXT NOT NULL UNIQUE,
    product_name   TEXT NOT NULL,
    category       TEXT NOT NULL,
    sub_category   TEXT NOT NULL,
    standard_price REAL NOT NULL
);

CREATE TABLE DIM_CUSTOMER (
    customer_key   INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id    TEXT NOT NULL UNIQUE,
    customer_name  TEXT NOT NULL,
    segment        TEXT NOT NULL
);

CREATE TABLE DIM_REGION (
    region_key   INTEGER PRIMARY KEY AUTOINCREMENT,
    region_name  TEXT NOT NULL,
    state_name   TEXT NOT NULL,
    city_name    TEXT NOT NULL,
    postal_code  TEXT NOT NULL,
    UNIQUE(region_name, state_name, city_name, postal_code)
);

CREATE TABLE FACT_SALES (
    sales_key      INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id       TEXT NOT NULL,
    date_key       INTEGER NOT NULL REFERENCES DIM_DATE(date_key),
    ship_date_key  INTEGER NOT NULL REFERENCES DIM_DATE(date_key),
    product_key    INTEGER NOT NULL REFERENCES DIM_PRODUCT(product_key),
    customer_key   INTEGER NOT NULL REFERENCES DIM_CUSTOMER(customer_key),
    region_key     INTEGER NOT NULL REFERENCES DIM_REGION(region_key),
    ship_mode      TEXT NOT NULL,
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price     REAL NOT NULL CHECK (unit_price > 0),
    discount_pct   REAL NOT NULL CHECK (discount_pct >= 0),
    sales_amount   REAL NOT NULL CHECK (sales_amount > 0),
    cost_amount    REAL NOT NULL,
    profit_amount  REAL NOT NULL,
    UNIQUE(order_id, product_key)
);

CREATE INDEX IX_FACT_DATE     ON FACT_SALES(date_key);
CREATE INDEX IX_FACT_PRODUCT  ON FACT_SALES(product_key);
CREATE INDEX IX_FACT_CUSTOMER ON FACT_SALES(customer_key);
CREATE INDEX IX_FACT_REGION   ON FACT_SALES(region_key);

CREATE VIEW VW_SALES_EXECUTIVE_KPI AS
SELECT
    COUNT(*)                                                     AS total_line_items,
    COUNT(DISTINCT f.order_id)                                   AS total_orders,
    SUM(f.quantity)                                              AS total_units_sold,
    ROUND(SUM(f.sales_amount), 2)                                AS total_sales,
    ROUND(SUM(f.profit_amount), 2)                               AS total_profit,
    ROUND(SUM(f.profit_amount) * 100.0 / SUM(f.sales_amount), 2) AS profit_margin_pct,
    ROUND(SUM(f.sales_amount) / COUNT(DISTINCT f.order_id), 2)   AS avg_order_value
FROM FACT_SALES f;

CREATE VIEW VW_TOP_10_PRODUCTS AS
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
        ROUND(SUM(f.profit_amount) * 100.0 / SUM(f.sales_amount), 2) AS profit_margin_pct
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
        ROUND(total_sales * 100.0 / SUM(total_sales) OVER (), 2) AS sales_share_pct
    FROM product_agg
)
SELECT *
FROM ranked
WHERE revenue_rank <= 10
ORDER BY revenue_rank;

CREATE VIEW VW_MONTHLY_SALES_TREND AS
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
    ROUND(monthly_profit * 100.0 / monthly_sales, 2) AS profit_margin_pct,
    ROUND(
        SUM(monthly_sales) OVER (
            PARTITION BY year_num
            ORDER BY month_num
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ),
        2
    ) AS ytd_running_sales,
    ROUND(
        (monthly_sales - LAG(monthly_sales) OVER (ORDER BY year_num, month_num)) * 100.0
        / NULLIF(LAG(monthly_sales) OVER (ORDER BY year_num, month_num), 0),
        2
    ) AS mom_growth_pct
FROM monthly
ORDER BY year_num, month_num;

CREATE VIEW VW_REGIONAL_PERFORMANCE AS
SELECT
    RANK() OVER (ORDER BY SUM(f.sales_amount) DESC)              AS region_rank,
    r.region_name                                                AS region,
    COUNT(DISTINCT f.order_id)                                   AS total_orders,
    COUNT(*)                                                     AS line_items,
    SUM(f.quantity)                                              AS total_units,
    ROUND(SUM(f.sales_amount), 2)                                AS total_sales,
    ROUND(SUM(f.profit_amount), 2)                               AS total_profit,
    ROUND(SUM(f.profit_amount) * 100.0 / SUM(f.sales_amount), 2) AS profit_margin_pct,
    ROUND(SUM(f.sales_amount) / COUNT(DISTINCT f.order_id), 2)   AS avg_order_value,
    ROUND(SUM(f.sales_amount) * 100.0 / SUM(SUM(f.sales_amount)) OVER (), 2) AS sales_share_pct
FROM FACT_SALES f
JOIN DIM_REGION r ON f.region_key = r.region_key
GROUP BY r.region_name
ORDER BY total_sales DESC;
"""


def load_sqlite_warehouse(clean_df: pd.DataFrame, db_path: Path) -> Path:
    """Populate local SQLite star-schema warehouse from cleaned dataframe."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    with closing(sqlite3.connect(db_path)) as conn:
        conn.executescript(SQLITE_STAR_SCHEMA_DDL)

        # 1. Build DIM_DATE covering both order_date and ship_date
        order_dates = pd.to_datetime(clean_df["order_date"])
        ship_dates = pd.to_datetime(clean_df["ship_date"])
        all_dates = pd.concat([order_dates, ship_dates]).drop_duplicates().sort_values()

        dim_date_rows = [
            (
                int(dt.strftime("%Y%m%d")),
                dt.strftime("%Y-%m-%d"),
                int(dt.year),
                int((dt.month - 1) // 3 + 1),
                int(dt.month),
                dt.strftime("%b"),
                dt.strftime("%Y-%m"),
                dt.strftime("%a"),
                "Y" if dt.weekday() >= 5 else "N",
            )
            for dt in all_dates
        ]
        conn.executemany(
            """
            INSERT INTO DIM_DATE (
                date_key, full_date, year_num, quarter_num, month_num,
                month_name, year_month, day_name, is_weekend
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            dim_date_rows,
        )

        # 2. Build DIM_PRODUCT
        dim_product_df = (
            clean_df.groupby("product_id", as_index=False)
            .agg(
                product_name=("product_name", "first"),
                category=("category", "first"),
                sub_category=("sub_category", "first"),
                standard_price=("unit_price", "median"),
            )
        )
        conn.executemany(
            """
            INSERT INTO DIM_PRODUCT (product_id, product_name, category, sub_category, standard_price)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (r.product_id, r.product_name, r.category, r.sub_category, round(float(r.standard_price), 2))
                for r in dim_product_df.itertuples(index=False)
            ],
        )

        # 3. Build DIM_CUSTOMER
        dim_customer_df = (
            clean_df.groupby("customer_id", as_index=False)
            .agg(customer_name=("customer_name", "first"), segment=("segment", "first"))
        )
        conn.executemany(
            "INSERT INTO DIM_CUSTOMER (customer_id, customer_name, segment) VALUES (?, ?, ?)",
            [
                (r.customer_id, r.customer_name, r.segment)
                for r in dim_customer_df.itertuples(index=False)
            ],
        )

        # 4. Build DIM_REGION
        dim_region_df = clean_df[["region", "state", "city", "postal_code"]].drop_duplicates()
        conn.executemany(
            "INSERT INTO DIM_REGION (region_name, state_name, city_name, postal_code) VALUES (?, ?, ?, ?)",
            [
                (r.region, r.state, r.city, str(r.postal_code))
                for r in dim_region_df.itertuples(index=False)
            ],
        )

        # Fetch surrogate key lookup maps
        product_map = dict(conn.execute("SELECT product_id, product_key FROM DIM_PRODUCT").fetchall())
        customer_map = dict(conn.execute("SELECT customer_id, customer_key FROM DIM_CUSTOMER").fetchall())
        region_map = {
            (reg, st, ct, pc): rk
            for rk, reg, st, ct, pc in conn.execute(
                "SELECT region_key, region_name, state_name, city_name, postal_code FROM DIM_REGION"
            ).fetchall()
        }

        # 5. Populate FACT_SALES
        fact_rows = [
            (
                r.order_id,
                int(r.date_key),
                int(r.ship_date_key),
                int(product_map[r.product_id]),
                int(customer_map[r.customer_id]),
                int(region_map[(r.region, r.state, r.city, str(r.postal_code))]),
                r.ship_mode,
                int(r.quantity),
                float(r.unit_price),
                float(r.discount_pct),
                float(r.sales_amount),
                float(r.cost_amount),
                float(r.profit_amount),
            )
            for r in clean_df.itertuples(index=False)
        ]
        conn.executemany(
            """
            INSERT INTO FACT_SALES (
                order_id, date_key, ship_date_key, product_key, customer_key, region_key,
                ship_mode, quantity, unit_price, discount_pct, sales_amount, cost_amount, profit_amount
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            fact_rows,
        )
        conn.commit()

    return db_path


def query_warehouse_views(db_path: Path) -> dict[str, pd.DataFrame]:
    """Read analytical views directly from the SQL star-schema warehouse."""
    with closing(sqlite3.connect(db_path)) as conn:
        return {
            "executive_kpi": pd.read_sql_query("SELECT * FROM VW_SALES_EXECUTIVE_KPI", conn),
            "top_10_products": pd.read_sql_query("SELECT * FROM VW_TOP_10_PRODUCTS", conn),
            "monthly_trend": pd.read_sql_query("SELECT * FROM VW_MONTHLY_SALES_TREND", conn),
            "regional_performance": pd.read_sql_query("SELECT * FROM VW_REGIONAL_PERFORMANCE", conn),
        }


def load_oracle_staging_if_configured(clean_df: pd.DataFrame) -> bool:
    """Optionally push cleaned records into Oracle STG_RETAIL_SALES if env vars are set."""
    user = os.getenv("ORACLE_USER")
    password = os.getenv("ORACLE_PASSWORD")
    dsn = os.getenv("ORACLE_DSN")
    if not (user and password and dsn):
        return False

    try:
        import oracledb  # type: ignore
    except ImportError:
        return False

    cols = [
        "order_id", "order_date", "ship_date", "ship_mode",
        "customer_id", "customer_name", "segment",
        "region", "state", "city", "postal_code",
        "product_id", "category", "sub_category", "product_name",
        "quantity", "unit_price", "discount_pct", "sales_amount", "cost_amount", "profit_amount",
    ]
    records = clean_df[cols].values.tolist()
    with oracledb.connect(user=user, password=password, dsn=dsn) as conn:
        with conn.cursor() as cur:
            cur.execute("TRUNCATE TABLE STG_RETAIL_SALES")
            cur.executemany(
                """
                INSERT INTO STG_RETAIL_SALES (
                    order_id, order_date, ship_date, ship_mode,
                    customer_id, customer_name, segment,
                    region, state, city, postal_code,
                    product_id, category, sub_category, product_name,
                    quantity, unit_price, discount_pct, sales_amount, cost_amount, profit_amount
                ) VALUES (
                    :1, TO_DATE(:2, 'YYYY-MM-DD'), TO_DATE(:3, 'YYYY-MM-DD'), :4,
                    :5, :6, :7,
                    :8, :9, :10, :11,
                    :12, :13, :14, :15,
                    :16, :17, :18, :19, :20, :21
                )
                """,
                records,
            )
        conn.commit()
    return True
