# Star Schema & Data Model Architecture

## 1. Overview

The analytics layer follows a **Kimball Star Schema** designed for Oracle Database (`FACT_SALES` at order-line grain) and consumed directly by Power BI (`DirectQuery` or `Import` via analytical views).

- **Fact Grain:** One row per valid `order_id` + `product_id` line item.
- **Dimensions:**
  - `DIM_DATE` — Calendar attributes (`date_key`, `full_date`, `year_num`, `quarter_num`, `month_num`, `month_name`, `year_month`, `day_of_week`, `is_weekend`)
  - `DIM_PRODUCT` — Product catalog (`product_key`, `product_id`, `product_name`, `category`, `sub_category`, `unit_price`)
  - `DIM_CUSTOMER` — Customer master (`customer_key`, `customer_id`, `customer_name`, `segment`)
  - `DIM_REGION` — Geography hierarchy (`region_key`, `region_name`, `state_name`, `city_name`, `postal_code`)

---

## 2. Entity-Relationship (Star Schema) Diagram

```mermaid
erDiagram
    FACT_SALES {
        NUMBER sales_key PK
        VARCHAR2 order_id
        NUMBER date_key FK
        NUMBER ship_date_key FK
        NUMBER product_key FK
        NUMBER customer_key FK
        NUMBER region_key FK
        VARCHAR2 ship_mode
        NUMBER quantity
        NUMBER unit_price
        NUMBER discount_pct
        NUMBER sales_amount
        NUMBER cost_amount
        NUMBER profit_amount
        TIMESTAMP loaded_at
    }

    DIM_DATE {
        NUMBER date_key PK
        DATE full_date
        NUMBER year_num
        NUMBER quarter_num
        NUMBER month_num
        VARCHAR2 month_name
        VARCHAR2 year_month
        VARCHAR2 day_name
        CHAR is_weekend
    }

    DIM_PRODUCT {
        NUMBER product_key PK
        VARCHAR2 product_id UK
        VARCHAR2 product_name
        VARCHAR2 category
        VARCHAR2 sub_category
        NUMBER standard_price
    }

    DIM_CUSTOMER {
        NUMBER customer_key PK
        VARCHAR2 customer_id UK
        VARCHAR2 customer_name
        VARCHAR2 segment
    }

    DIM_REGION {
        NUMBER region_key PK
        VARCHAR2 region_name
        VARCHAR2 state_name
        VARCHAR2 city_name
        VARCHAR2 postal_code
    }

    DIM_DATE ||--o{ FACT_SALES : "order_date (date_key)"
    DIM_PRODUCT ||--o{ FACT_SALES : "product_key"
    DIM_CUSTOMER ||--o{ FACT_SALES : "customer_key"
    DIM_REGION ||--o{ FACT_SALES : "region_key"
```

---

## 3. Staging & Reconciliation Flow

```mermaid
flowchart LR
    A["Raw Kaggle Retail Sales CSV"] --> B["Python pandas Cleaning (src/clean_sales.py)"]
    B --> C["Quarantined Invalid Rows (data/processed/quarantine_rows.csv)"]
    B --> D["Cleaned Fact CSV (data/processed/clean_retail_sales.csv)"]
    B --> E["Data Quality Report (reports/data_quality_report.md)"]
    D --> F["Oracle Staging Table (STG_RETAIL_SALES)"]
    F --> G["Oracle Star Schema (DIM_* + FACT_SALES)"]
    G --> H["Oracle Analytical Views (VW_*)"]
    H --> I["Power BI Dashboard (.pbix / .pbip) & HTML Preview"]
    D --> J["Reconciliation Audit (src/reconcile.py)"]
    G --> J
    I --> J
```
