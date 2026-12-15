"""Generate a deterministic Kaggle-style retail & e-commerce sales CSV with realistic anomalies.

The generated dataset mirrors standard Kaggle retail/superstore order-line schemas while
deliberately injecting test cases for:
- Exact and key-level duplicate rows
- Null values in critical and non-critical columns
- Negative or zero quantities and sales amounts
- Mixed date formats (YYYY-MM-DD, MM/DD/YYYY, DD-Mon-YYYY) and invalid dates
- Whitespace and casing inconsistencies in categorical fields (e.g. Region)
"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta
from pathlib import Path
import random
import numpy as np
import pandas as pd

PRODUCTS = [
    ("PROD-1001", "Canon imageCLASS MF743Cdw Laser Printer", "Technology", "Machines", 649.99, 0.24),
    ("PROD-1002", "HP LaserJet Pro M404dn Printer", "Technology", "Machines", 399.50, 0.22),
    ("PROD-1003", "Cisco 8841 IP Conference Phone", "Technology", "Phones", 289.00, 0.21),
    ("PROD-1004", "Apple iPad Pro 11-inch Enterprise", "Technology", "Phones", 799.00, 0.19),
    ("PROD-1005", "Logitech MX Master 3S Wireless Mouse", "Technology", "Accessories", 99.99, 0.34),
    ("PROD-1006", "Samsung 34-inch Ultrawide Monitor", "Technology", "Accessories", 549.00, 0.23),
    ("PROD-1007", "Fellowes Powershred 99Ci Shredder", "Technology", "Machines", 329.00, 0.26),
    ("PROD-1008", "Poly Voyager Focus 2 Headset", "Technology", "Accessories", 219.00, 0.29),
    ("PROD-2001", "HON Ignition 2.0 Ergonomic Task Chair", "Furniture", "Chairs", 449.00, 0.18),
    ("PROD-2002", "Steelcase Series 1 Office Chair", "Furniture", "Chairs", 489.00, 0.17),
    ("PROD-2003", "Bretford Adjustable Standing Desk", "Furniture", "Tables", 629.00, 0.12),
    ("PROD-2004", "Bush Business Furniture L-Desk", "Furniture", "Tables", 559.00, 0.10),
    ("PROD-2005", "Sauder 5-Shelf Commercial Bookcase", "Furniture", "Bookcases", 239.00, 0.14),
    ("PROD-2006", "Safco Modular Reception Sofa", "Furniture", "Chairs", 719.00, 0.15),
    ("PROD-2007", "Lorell Relevance Conference Table", "Furniture", "Tables", 499.00, 0.11),
    ("PROD-2008", "Luxor Mobile AV Utility Cart", "Furniture", "Furnishings", 159.00, 0.22),
    ("PROD-3001", "Avery Heavy-Duty 3-Ring Binder (12pk)", "Office Supplies", "Binders", 64.50, 0.42),
    ("PROD-3002", "GBC CombBind C210E Binding System", "Office Supplies", "Binders", 349.00, 0.36),
    ("PROD-3003", "Hammermill Copy Plus Paper (10-Ream)", "Office Supplies", "Paper", 58.00, 0.38),
    ("PROD-3004", "3M Post-it Super Sticky Notes Cube", "Office Supplies", "Paper", 24.50, 0.44),
    ("PROD-3005", "Fellowes Bankers Box Stor/File (12pk)", "Office Supplies", "Storage", 49.90, 0.32),
    ("PROD-3006", "Rubbermaid Commercial Rolling Cart", "Office Supplies", "Storage", 189.00, 0.27),
    ("PROD-3007", "Sharpie Permanent Markers Bulk (36ct)", "Office Supplies", "Art", 29.99, 0.45),
    ("PROD-3008", "Swingline Electric Heavy Stapler", "Office Supplies", "Fasteners", 119.00, 0.33),
]

REGIONS = {
    "West": [("California", "San Francisco", "94105"), ("California", "Los Angeles", "90012"), ("Washington", "Seattle", "98101"), ("Colorado", "Denver", "80202")],
    "East": [("New York", "New York City", "10001"), ("Pennsylvania", "Philadelphia", "19103"), ("Massachusetts", "Boston", "02108"), ("New Jersey", "Newark", "07102")],
    "Central": [("Illinois", "Chicago", "60601"), ("Texas", "Dallas", "75201"), ("Texas", "Houston", "77002"), ("Minnesota", "Minneapolis", "55401")],
    "South": [("Florida", "Miami", "33131"), ("Georgia", "Atlanta", "30303"), ("North Carolina", "Charlotte", "28202"), ("Tennessee", "Nashville", "37201")],
}

SEGMENTS = ["Consumer", "Corporate", "Home Office"]
SHIP_MODES = ["Standard Class", "Second Class", "First Class", "Same Day"]
FIRST_NAMES = ["Ava", "Liam", "Noah", "Emma", "Sophia", "Mason", "Olivia", "Ethan", "Mia", "Lucas", "Amelia", "Logan", "Harper", "Elijah", "Priya", "Arjun", "Elena", "Marcus", "Chloe", "Daniel"]
LAST_NAMES = ["Patel", "Johnson", "Williams", "Chen", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee", "Thompson"]


def generate_retail_sales_csv(output_path: Path, n_clean_rows: int = 2400, seed: int = 42) -> Path:
    """Create a realistic dirty Kaggle-style retail sales CSV for testing and analytics."""
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    customers = []
    for idx in range(1, 181):
        cid = f"CUST-{1000 + idx}"
        cname = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
        seg = rng.choices(SEGMENTS, weights=[0.50, 0.32, 0.18], k=1)[0]
        reg = rng.choices(["West", "East", "Central", "South"], weights=[0.32, 0.28, 0.22, 0.18], k=1)[0]
        state, city, postal = rng.choice(REGIONS[reg])
        customers.append((cid, cname, seg, reg, state, city, postal))

    start_date = datetime(2024, 1, 1)
    total_days = 730  # 2024-01-01 through 2025-12-30

    rows: list[dict[str, object]] = []
    order_seq = 10000

    # Generate multi-line orders with realistic seasonality (Q4 surge + steady 2025 growth)
    while len(rows) < n_clean_rows:
        order_seq += 1
        order_id = f"ORD-2025-{order_seq}"

        # Bias slightly toward Q4 & 2025 for realistic retail seasonality
        day_offset = int(np_rng.integers(0, total_days))
        order_dt = start_date + timedelta(days=day_offset)
        if order_dt.month in (11, 12) or order_dt.year == 2025:
            pass
        elif rng.random() < 0.22:
            # Shift some orders into Q4 holiday season
            holiday_year = rng.choice([2024, 2025])
            order_dt = datetime(holiday_year, rng.choice([10, 11, 12]), rng.randint(1, 28))

        ship_dt = order_dt + timedelta(days=rng.randint(1, 6))
        cid, cname, seg, reg, state, city, postal = rng.choice(customers)
        ship_mode = rng.choices(SHIP_MODES, weights=[0.58, 0.20, 0.15, 0.07], k=1)[0]

        n_lines = rng.choices([1, 2, 3], weights=[0.62, 0.28, 0.10], k=1)[0]
        chosen_products = rng.sample(PRODUCTS, k=n_lines)

        for prod_id, prod_name, cat, sub_cat, unit_price, base_margin in chosen_products:
            if len(rows) >= n_clean_rows:
                break
            qty = int(rng.choices([1, 2, 3, 4, 5, 7], weights=[0.32, 0.28, 0.18, 0.10, 0.08, 0.04], k=1)[0])
            discount = float(rng.choices([0.0, 0.05, 0.10, 0.15, 0.20], weights=[0.52, 0.16, 0.16, 0.08, 0.08], k=1)[0])

            gross = qty * unit_price
            sales = round(gross * (1.0 - discount), 2)
            # Cost derived from base_margin; high discounts erode margin realistically
            cost = round(gross * (1.0 - base_margin), 2)
            profit = round(sales - cost, 2)

            # Inject mixed valid date formats (test case: date format standardization)
            fmt_roll = rng.random()
            if fmt_roll < 0.70:
                order_date_str = order_dt.strftime("%Y-%m-%d")
                ship_date_str = ship_dt.strftime("%Y-%m-%d")
            elif fmt_roll < 0.88:
                order_date_str = order_dt.strftime("%m/%d/%Y")
                ship_date_str = ship_dt.strftime("%m/%d/%Y")
            else:
                order_date_str = order_dt.strftime("%d-%b-%Y")
                ship_date_str = ship_dt.strftime("%d-%b-%Y")

            # Inject minor whitespace/casing variations in Region to test normalization
            reg_str = reg
            if rng.random() < 0.04:
                reg_str = f" {reg.lower()} "
            elif rng.random() < 0.03:
                reg_str = reg.upper()

            rows.append(
                {
                    "Order ID": order_id,
                    "Order Date": order_date_str,
                    "Ship Date": ship_date_str,
                    "Ship Mode": ship_mode,
                    "Customer ID": cid,
                    "Customer Name": cname,
                    "Segment": seg,
                    "Region": reg_str,
                    "State": state,
                    "City": city,
                    "Postal Code": postal,
                    "Product ID": prod_id,
                    "Category": cat,
                    "Sub-Category": sub_cat,
                    "Product Name": prod_name,
                    "Quantity": qty,
                    "Unit Price": unit_price,
                    "Discount": discount,
                    "Sales": sales,
                    "Profit": profit,
                }
            )

    # --- Inject deliberate dirty test cases ---
    # 1. Exact duplicate rows (18 rows)
    exact_dupes = [dict(rows[i]) for i in rng.sample(range(len(rows)), 18)]

    # 2. Key-level duplicates (same Order ID + Product ID, slightly stale whitespace) (10 rows)
    key_dupes = []
    for i in rng.sample(range(len(rows)), 10):
        dup = dict(rows[i])
        dup["Customer Name"] = f"  {dup['Customer Name']}  "
        key_dupes.append(dup)

    # 3. Null values in critical fields (order_date, region, product_id, sales without unit_price) (16 rows)
    null_rows = []
    for idx in range(16):
        bad = dict(rows[idx * 10])
        bad["Order ID"] = f"ORD-ERR-NULL-{idx + 1}"
        if idx % 4 == 0:
            bad["Region"] = None
        elif idx % 4 == 1:
            bad["Order Date"] = None
        elif idx % 4 == 2:
            bad["Product ID"] = None
        else:
            bad["Sales"] = None
            bad["Unit Price"] = None
        null_rows.append(bad)

    # 4. Recoverable missing values (missing Customer Name or missing Discount, or missing Sales derivable from Qty*UnitPrice*(1-Discount)) (12 rows)
    for idx in range(12):
        target_idx = 50 + idx * 15
        if idx < 4:
            rows[target_idx]["Customer Name"] = None
        elif idx < 8:
            rows[target_idx]["Discount"] = None
        else:
            rows[target_idx]["Sales"] = None

    # 5. Negative / zero amounts and quantities (14 rows)
    neg_rows = []
    for idx in range(14):
        bad = dict(rows[100 + idx * 5])
        bad["Order ID"] = f"ORD-ERR-NEG-{idx + 1}"
        if idx % 3 == 0:
            bad["Sales"] = -abs(float(bad["Sales"]))
        elif idx % 3 == 1:
            bad["Quantity"] = -abs(int(bad["Quantity"]))
        else:
            bad["Quantity"] = 0
            bad["Sales"] = 0.0
        neg_rows.append(bad)

    # 6. Invalid date format errors (10 rows)
    bad_date_rows = []
    bad_dates = ["2024-02-30", "2025-13-45", "invalid-date", "99/99/2024", "31-Feb-2025"]
    for idx in range(10):
        bad = dict(rows[200 + idx * 5])
        bad["Order ID"] = f"ORD-ERR-DATE-{idx + 1}"
        bad["Order Date"] = bad_dates[idx % len(bad_dates)]
        bad_date_rows.append(bad)

    all_rows = rows + exact_dupes + key_dupes + null_rows + neg_rows + bad_date_rows
    df = pd.DataFrame(all_rows)
    # Shuffle deterministically so dirty rows are scattered throughout the raw CSV
    df = df.sample(frac=1.0, random_state=seed).reset_index(drop=True)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False)
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate raw Kaggle-style retail sales CSV.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/raw/retail_sales_raw.csv"),
        help="Destination path for raw CSV.",
    )
    parser.add_argument("--rows", type=int, default=2400, help="Target clean row count before dirty injections.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed.")
    args = parser.parse_args()

    out = generate_retail_sales_csv(args.output, n_clean_rows=args.rows, seed=args.seed)
    print(f"Generated raw dataset at {out}")


if __name__ == "__main__":
    main()
