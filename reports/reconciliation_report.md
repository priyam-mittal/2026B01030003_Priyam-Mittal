# Cross-Layer Reconciliation Report

**Status:** PASS (Acceptance threshold: `<= 0.1%` sales variance)

## 1. Layer Totals Comparison

| Layer | Line Items | Distinct Orders | Total Sales | Total Profit |
|-------|------------|-----------------|-------------|--------------|
| Cleaned CSV (`pandas`) | 2,400 | 1,634 | $1,822,346.65 | $289,728.19 |
| SQL Star Schema (`FACT_SALES`) | 2,400 | 1,634 | $1,822,346.65 | $289,728.19 |
| Dashboard Output (`dashboard_data.json`) | 2,400 | 1,634 | $1,822,346.65 | $289,728.19 |

## 2. Automated Verification Checks

| Check | Result | Details |
|-------|--------|---------|
| Row Count Parity (CSV vs SQL vs Dashboard) | PASS | `expected=2400, sql_value=2400, dashboard_value=2400` |
| Distinct Orders Parity (CSV vs SQL vs Dashboard) | PASS | `expected=1634, sql_value=1634, dashboard_value=1634` |
| Total Sales Variance <= 0.1% (CSV vs SQL) | PASS | `expected=1822346.65, sql_value=1822346.65, variance_pct=0.0` |
| Total Sales Variance <= 0.1% (CSV vs Dashboard) | PASS | `expected=1822346.65, dashboard_value=1822346.65, variance_pct=0.0` |
| Total Profit Variance <= 0.1% (CSV vs SQL vs Dashboard) | PASS | `expected=289728.19, sql_value=289728.19, dashboard_value=289728.19` |
| Top 10 Products Ranking & Sales Parity | PASS | `top10_ids_match=True, variance_pct=0.0` |
| Monthly Trend Periods & Sales Parity | PASS | `monthly_periods_match=True, max_variance_pct=0.0` |
| Region Slicer Totals Parity | PASS | `region_names_match=True, max_variance_pct=0.0` |
