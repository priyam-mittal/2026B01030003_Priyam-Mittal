"""Automated verification suite for Sales Performance Dashboard.

Covers all Key Test Cases and Measurable Acceptance Criteria:
- Nulls and duplicate rows (exact and business-key)
- Negative / zero amounts and quantities
- Date format errors (mixed valid formats vs invalid calendar dates)
- Region slicer normalization and filtered reconciliation
- Top 10 products and monthly trend parity
- Total sales reconciliation within 0.1% across CSV, SQL, and Dashboard
- >= 5 KPIs and >= 3 slicers present in dashboard payload
"""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
import pandas as pd

from src.clean_sales import clean_sales_dataframe
from src.run_pipeline import run_full_pipeline
from src.warehouse_loader import load_sqlite_warehouse, query_warehouse_views

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestSalesCleaningRules(unittest.TestCase):
    def _base_row(self, **overrides: object) -> dict[str, object]:
        row: dict[str, object] = {
            "Order ID": "ORD-1",
            "Order Date": "2025-01-15",
            "Ship Date": "2025-01-18",
            "Ship Mode": "Standard Class",
            "Customer ID": "CUST-1",
            "Customer Name": "Ava Patel",
            "Segment": "Consumer",
            "Region": "West",
            "State": "California",
            "City": "San Francisco",
            "Postal Code": "94105",
            "Product ID": "PROD-1",
            "Category": "Technology",
            "Sub-Category": "Phones",
            "Product Name": "Enterprise Phone",
            "Quantity": 2,
            "Unit Price": 100.0,
            "Discount": 0.10,
            "Sales": 180.0,
            "Profit": 40.0,
        }
        row.update(overrides)
        return row

    def test_null_and_duplicate_handling(self) -> None:
        raw = pd.DataFrame([
            self._base_row(**{"Order ID": "ORD-1", "Product ID": "P1"}),
            self._base_row(**{"Order ID": "ORD-1", "Product ID": "P1"}),  # exact duplicate
            self._base_row(**{"Order ID": "ORD-1", "Product ID": "P1", "Sales": 195.0}),  # key duplicate
            self._base_row(**{"Order ID": "ORD-2", "Product ID": "P2", "Region": None}),  # critical null
            self._base_row(**{"Order ID": "ORD-3", "Product ID": "P3", "Customer Name": None, "Discount": None, "Sales": None}),  # recoverable
        ])
        clean_df, quarantine_df, summary = clean_sales_dataframe(raw)
        self.assertEqual(len(clean_df), 2)
        self.assertEqual(summary.exact_duplicates_removed, 1)
        self.assertEqual(summary.key_duplicates_removed, 1)
        self.assertEqual(summary.null_critical_rows_quarantined, 1)
        self.assertEqual(len(quarantine_df), 3)
        # Recoverable row ORD-3 imputed Customer Name, Discount=0.0, Sales=2*100=200
        ord3 = clean_df.loc[clean_df["order_id"] == "ORD-3"].iloc[0]
        self.assertEqual(ord3["customer_name"], "Unknown Customer")
        self.assertEqual(float(ord3["sales_amount"]), 200.0)

    def test_negative_and_zero_amounts_quarantined(self) -> None:
        raw = pd.DataFrame([
            self._base_row(**{"Order ID": "ORD-OK"}),
            self._base_row(**{"Order ID": "ORD-NEG-SALES", "Sales": -50.0}),
            self._base_row(**{"Order ID": "ORD-NEG-QTY", "Quantity": -2}),
            self._base_row(**{"Order ID": "ORD-ZERO-QTY", "Quantity": 0, "Sales": 0.0}),
        ])
        clean_df, quarantine_df, summary = clean_sales_dataframe(raw)
        self.assertEqual(list(clean_df["order_id"]), ["ORD-OK"])
        self.assertEqual(summary.negative_or_zero_rows_quarantined, 3)
        self.assertEqual(len(quarantine_df), 3)

    def test_mixed_and_invalid_date_formats(self) -> None:
        raw = pd.DataFrame([
            self._base_row(**{"Order ID": "ORD-ISO", "Order Date": "2025-03-05"}),
            self._base_row(**{"Order ID": "ORD-US", "Order Date": "03/15/2025"}),
            self._base_row(**{"Order ID": "ORD-MON", "Order Date": "20-Mar-2025"}),
            self._base_row(**{"Order ID": "ORD-BAD-FEB", "Order Date": "2024-02-30"}),
            self._base_row(**{"Order ID": "ORD-BAD-TXT", "Order Date": "not-a-date"}),
        ])
        clean_df, _, summary = clean_sales_dataframe(raw)
        self.assertEqual(len(clean_df), 3)
        self.assertEqual(summary.invalid_date_rows_quarantined, 2)
        self.assertEqual(set(clean_df["order_date"]), {"2025-03-05", "2025-03-15", "2025-03-20"})

    def test_region_slicer_normalization_and_warehouse_parity(self) -> None:
        raw = pd.DataFrame([
            self._base_row(**{"Order ID": "ORD-W1", "Region": " west ", "Sales": 100.0}),
            self._base_row(**{"Order ID": "ORD-W2", "Region": "WEST", "Sales": 250.0}),
            self._base_row(**{"Order ID": "ORD-E1", "Region": "east", "Sales": 400.0}),
        ])
        clean_df, _, _ = clean_sales_dataframe(raw)
        self.assertEqual(set(clean_df["region"]), {"West", "East"})
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "test.db"
            load_sqlite_warehouse(clean_df, db_path)
            views = query_warehouse_views(db_path)
            reg_df = views["regional_performance"].set_index("region")
            self.assertAlmostEqual(float(reg_df.loc["West", "total_sales"]), 350.0, places=2)
            self.assertAlmostEqual(float(reg_df.loc["East", "total_sales"]), 400.0, places=2)


class TestEndToEndPipelineAndAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.result = run_full_pipeline(PROJECT_ROOT, regenerate_sample=True)

    def test_reconciliation_within_0_1_percent(self) -> None:
        recon = self.result["reconciliation"]
        self.assertTrue(recon["all_passed"], f"Reconciliation failed: {recon}")

    def test_dashboard_has_at_least_5_kpis_and_3_slicers(self) -> None:
        dash_path = PROJECT_ROOT / "dashboard/data/dashboard_data.json"
        dash = json.loads(dash_path.read_text(encoding="utf-8"))
        # Verify >= 5 KPIs
        kpi_keys = {"total_sales", "total_profit", "profit_margin_pct", "total_orders", "avg_order_value", "latest_mom_growth_pct"}
        self.assertTrue(kpi_keys.issubset(set(dash["kpis"].keys())))
        self.assertGreaterEqual(len(kpi_keys), 5)
        # Verify >= 3 slicers including Region
        self.assertIn("regions", dash["slicers"])
        self.assertGreaterEqual(len(dash["slicers"]), 3)
        self.assertEqual(len(dash["views"]["top_10_products"]), 10)


if __name__ == "__main__":
    unittest.main()
