"""Generate visual ER star-schema diagram, executive charts, and data-driven insights summary."""

from __future__ import annotations

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import pandas as pd

from src.warehouse_loader import query_warehouse_views

PALETTE = {
    "navy": "#1B365D",
    "teal": "#008080",
    "amber": "#D97706",
    "slate": "#475569",
    "blue": "#2563EB",
    "green": "#059669",
    "bg": "#F8FAFC",
    "grid": "#E2E8F0",
}


def generate_star_schema_diagram(output_path: Path) -> Path:
    """Render an executive Star Schema ER diagram PNG using matplotlib."""
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(13, 8), dpi=180)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    ax.text(
        50, 96,
        "Retail Sales Star Schema (Oracle SQL & Power BI Model)",
        ha="center", va="center", fontsize=16, fontweight="bold", color=PALETTE["navy"],
    )
    ax.text(
        50, 92.5,
        "Grain: One row per validated order line (order_id + product_id)",
        ha="center", va="center", fontsize=10, color=PALETTE["slate"],
    )

    def draw_table(x: float, y: float, w: float, h: float, title: str, header_color: str, cols: list[str]) -> None:
        box = patches.FancyBboxPatch(
            (x, y), w, h,
            boxstyle="round,pad=0.4,rounding_size=1.2",
            linewidth=1.4, edgecolor=header_color, facecolor="#F8FAFC", zorder=2,
        )
        ax.add_patch(box)
        header = patches.FancyBboxPatch(
            (x, y + h - 5.5), w, 5.5,
            boxstyle="round,pad=0.4,rounding_size=1.2",
            linewidth=0, facecolor=header_color, zorder=3,
        )
        ax.add_patch(header)
        ax.text(x + w / 2, y + h - 2.75, title, ha="center", va="center", fontsize=10.5, fontweight="bold", color="#FFFFFF", zorder=4)
        start_y = y + h - 8.2
        step = (h - 7.5) / max(len(cols), 1)
        for i, col in enumerate(cols):
            ax.text(x + 1.4, start_y - i * step, col, ha="left", va="center", fontsize=8.4, color="#1E293B", family="monospace", zorder=4)

    # Center FACT_SALES
    draw_table(
        35, 29, 30, 44,
        "FACT_SALES",
        PALETTE["navy"],
        [
            "PK  sales_key (NUMBER)",
            "    order_id (VARCHAR2)",
            "FK  date_key -> DIM_DATE",
            "FK  ship_date_key -> DIM_DATE",
            "FK  product_key -> DIM_PRODUCT",
            "FK  customer_key -> DIM_CUSTOMER",
            "FK  region_key -> DIM_REGION",
            "    ship_mode (VARCHAR2)",
            "    quantity (NUMBER)",
            "    unit_price / discount_pct",
            "    sales_amount (NUMBER)",
            "    cost_amount / profit_amount",
        ],
    )

    # Top-Left DIM_DATE
    draw_table(
        3, 61, 25, 26,
        "DIM_DATE",
        PALETTE["teal"],
        [
            "PK  date_key (YYYYMMDD)",
            "    full_date (DATE)",
            "    year_num / quarter_num",
            "    month_num / month_name",
            "    year_month (YYYY-MM)",
            "    day_name / is_weekend",
        ],
    )

    # Top-Right DIM_PRODUCT
    draw_table(
        72, 61, 25, 26,
        "DIM_PRODUCT",
        PALETTE["blue"],
        [
            "PK  product_key (NUMBER)",
            "UK  product_id (VARCHAR2)",
            "    product_name (VARCHAR2)",
            "    category (VARCHAR2)",
            "    sub_category (VARCHAR2)",
            "    standard_price (NUMBER)",
        ],
    )

    # Bottom-Left DIM_CUSTOMER
    draw_table(
        3, 12, 25, 24,
        "DIM_CUSTOMER",
        PALETTE["green"],
        [
            "PK  customer_key (NUMBER)",
            "UK  customer_id (VARCHAR2)",
            "    customer_name (VARCHAR2)",
            "    segment (VARCHAR2)",
        ],
    )

    # Bottom-Right DIM_REGION
    draw_table(
        72, 12, 25, 24,
        "DIM_REGION",
        PALETTE["amber"],
        [
            "PK  region_key (NUMBER)",
            "    region_name (VARCHAR2)",
            "    state_name (VARCHAR2)",
            "    city_name / postal_code",
        ],
    )

    # Relationship lines (1-to-Many)
    connectors = [
        ((28.5, 72), (34.5, 62), "1 : N"),
        ((71.5, 72), (65.5, 62), "1 : N"),
        ((28.5, 25), (34.5, 42), "1 : N"),
        ((71.5, 25), (65.5, 42), "1 : N"),
    ]
    for (x1, y1), (x2, y2), label in connectors:
        ax.annotate(
            "", xy=(x2, y2), xytext=(x1, y1),
            arrowprops=dict(arrowstyle="-|>", color=PALETTE["slate"], lw=1.6),
            zorder=1,
        )
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 1.8, label, ha="center", va="center", fontsize=8, fontweight="bold", color=PALETTE["slate"])

    plt.tight_layout()
    fig.savefig(output_path, bbox_inches="tight")
    plt.close(fig)
    return output_path


def generate_executive_charts_and_insights(
    clean_df: pd.DataFrame,
    db_path: Path,
    figures_dir: Path,
    insights_md_path: Path,
) -> list[Path]:
    """Generate 4 high-res analytical charts and an insights summary markdown file."""
    figures_dir.mkdir(parents=True, exist_ok=True)
    views = query_warehouse_views(db_path)

    plt.rcParams.update({
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.8,
        "font.size": 10,
    })

    saved_paths: list[Path] = []

    # 1. Monthly Sales & Profit Trend
    monthly = views["monthly_trend"]
    fig, ax1 = plt.subplots(figsize=(12, 5.2), dpi=160)
    x = range(len(monthly))
    ax1.bar(x, monthly["monthly_sales"], color="#93C5FD", alpha=0.85, label="Monthly Sales ($)")
    ax1.plot(x, monthly["monthly_sales"], color=PALETTE["navy"], marker="o", linewidth=2, label="Sales Trend")
    ax1.plot(x, monthly["monthly_profit"], color=PALETTE["green"], marker="s", linewidth=2, label="Monthly Profit ($)")
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(monthly["year_month"], rotation=45, ha="right", fontsize=8.5)
    ax1.set_ylabel("USD ($)", fontweight="bold")
    ax1.set_title("Monthly Sales & Profit Trend (Reconciled from VW_MONTHLY_SALES_TREND)", fontsize=13, fontweight="bold", color=PALETTE["navy"], pad=12)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    ax1.legend(loc="upper left")
    fig.tight_layout()
    p1 = figures_dir / "01_monthly_sales_trend.png"
    fig.savefig(p1)
    plt.close(fig)
    saved_paths.append(p1)

    # 2. Regional Sales & Margin Performance
    reg = views["regional_performance"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8), dpi=160)
    colors = [PALETTE["navy"], PALETTE["blue"], PALETTE["teal"], PALETTE["amber"]][: len(reg)]
    bars = ax1.bar(reg["region"], reg["total_sales"], color=colors)
    ax1.set_title("Total Sales by Region", fontsize=12, fontweight="bold", color=PALETTE["navy"])
    ax1.set_ylabel("Total Sales ($)")
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    for b, share in zip(bars, reg["sales_share_pct"]):
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height(), f"${b.get_height():,.0f}\n({share:.1f}%)", ha="center", va="bottom", fontsize=8.5)

    bars2 = ax2.bar(reg["region"], reg["profit_margin_pct"], color=PALETTE["green"])
    ax2.set_title("Profit Margin (%) by Region", fontsize=12, fontweight="bold", color=PALETTE["navy"])
    ax2.set_ylabel("Profit Margin (%)")
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    for b in bars2:
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height(), f"{b.get_height():.1f}%", ha="center", va="bottom", fontsize=9)

    fig.tight_layout()
    p2 = figures_dir / "02_regional_performance.png"
    fig.savefig(p2)
    plt.close(fig)
    saved_paths.append(p2)

    # 3. Top 10 Products by Revenue
    top10 = views["top_10_products"].sort_values("total_sales", ascending=True)
    fig, ax = plt.subplots(figsize=(11.5, 5.5), dpi=160)
    short_names = [n if len(n) <= 38 else n[:35] + "..." for n in top10["product_name"]]
    bars = ax.barh(short_names, top10["total_sales"], color=PALETTE["blue"])
    ax.set_title("Top 10 Products by Total Sales (VW_TOP_10_PRODUCTS)", fontsize=13, fontweight="bold", color=PALETTE["navy"], pad=10)
    ax.set_xlabel("Total Sales ($)")
    ax.grid(axis="x", linestyle="--", alpha=0.4)
    for b, margin in zip(bars, top10["profit_margin_pct"]):
        ax.text(b.get_width() * 1.01, b.get_y() + b.get_height() / 2, f"${b.get_width():,.0f} ({margin:.1f}% margin)", va="center", fontsize=8.5)
    ax.set_xlim(0, float(top10["total_sales"].max()) * 1.24)
    fig.tight_layout()
    p3 = figures_dir / "03_top_10_products.png"
    fig.savefig(p3)
    plt.close(fig)
    saved_paths.append(p3)

    # 4. Category & Customer Segment Mix
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8), dpi=160)
    cat_df = clean_df.groupby("category", as_index=False).agg(sales=("sales_amount", "sum"), profit=("profit_amount", "sum")).sort_values("sales", ascending=False)
    seg_df = clean_df.groupby("segment", as_index=False).agg(sales=("sales_amount", "sum"), profit=("profit_amount", "sum")).sort_values("sales", ascending=False)

    ax1.bar(cat_df["category"], cat_df["sales"], label="Sales", color=PALETTE["navy"])
    ax1.bar(cat_df["category"], cat_df["profit"], label="Profit", color=PALETTE["green"])
    ax1.set_title("Sales vs Profit by Category", fontsize=12, fontweight="bold", color=PALETTE["navy"])
    ax1.legend()
    ax1.grid(axis="y", linestyle="--", alpha=0.4)

    ax2.bar(seg_df["segment"], seg_df["sales"], label="Sales", color=PALETTE["teal"])
    ax2.bar(seg_df["segment"], seg_df["profit"], label="Profit", color=PALETTE["amber"])
    ax2.set_title("Sales vs Profit by Customer Segment", fontsize=12, fontweight="bold", color=PALETTE["navy"])
    ax2.legend()
    ax2.grid(axis="y", linestyle="--", alpha=0.4)

    fig.tight_layout()
    p4 = figures_dir / "04_category_segment_mix.png"
    fig.savefig(p4)
    plt.close(fig)
    saved_paths.append(p4)

    # Build data-driven insights summary
    exec_kpi = views["executive_kpi"].iloc[0]
    top_prod_desc = views["top_10_products"].iloc[0]
    best_region = reg.iloc[0]
    peak_month = monthly.sort_values("monthly_sales", ascending=False).iloc[0]
    top_cat = cat_df.iloc[0]
    top_seg = seg_df.iloc[0]
    top10_share = float(views["top_10_products"]["sales_share_pct"].sum())

    # Highest margin category
    cat_df["margin_pct"] = cat_df["profit"] / cat_df["sales"] * 100.0
    highest_margin_cat = cat_df.sort_values("margin_pct", ascending=False).iloc[0]

    insights = [
        "# Executive Insights Summary",
        "",
        "Key findings derived from reconciled `FACT_SALES` warehouse views (`VW_SALES_EXECUTIVE_KPI`, `VW_TOP_10_PRODUCTS`, `VW_MONTHLY_SALES_TREND`, `VW_REGIONAL_PERFORMANCE`):",
        "",
        "## 1. Headline Performance",
        f"- **Total Reconciled Sales:** ${float(exec_kpi['total_sales']):,.2f} across **{int(exec_kpi['total_orders']):,}** distinct orders and **{int(exec_kpi['total_line_items']):,}** order lines.",
        f"- **Total Net Profit & Margin:** ${float(exec_kpi['total_profit']):,.2f} (**{float(exec_kpi['profit_margin_pct']):.2f}%** overall profit margin).",
        f"- **Average Order Value (AOV):** ${float(exec_kpi['avg_order_value']):,.2f} per order.",
        "",
        "## 2. Top Products & Concentration",
        f"- **#1 Revenue Driver:** `{top_prod_desc['product_name']}` ({top_prod_desc['category']}) generated **${float(top_prod_desc['total_sales']):,.2f}** ({float(top_prod_desc['sales_share_pct']):.2f}% of total sales) across {int(top_prod_desc['units_sold']):,} units.",
        f"- **Top 10 Concentration:** The Top 10 products account for **{top10_share:.2f}%** of total company revenue.",
        "",
        "## 3. Regional Performance",
        f"- **Leading Region:** **{best_region['region']}** leads with **${float(best_region['total_sales']):,.2f}** ({float(best_region['sales_share_pct']):.2f}% share) and **{float(best_region['profit_margin_pct']):.2f}%** profit margin.",
        "",
        "## 4. Monthly Seasonality & Trend",
        f"- **Peak Revenue Month:** **{peak_month['year_month']}** achieved **${float(peak_month['monthly_sales']):,.2f}** in sales across {int(peak_month['order_count']):,} orders.",
        "",
        "## 5. Category & Segment Opportunities",
        f"- **Largest Revenue Category:** **{top_cat['category']}** (${float(top_cat['sales']):,.2f}), while **{highest_margin_cat['category']}** delivers the strongest profit margin (**{float(highest_margin_cat['margin_pct']):.2f}%**).",
        f"- **Primary Customer Segment:** **{top_seg['segment']}** accounts for **${float(top_seg['sales']):,.2f}** in sales.",
        "",
        "## 6. Recommended Actions",
        "1. **Protect High-Margin Categories:** Bundle high-margin Office Supplies and Technology accessories with lower-margin Furniture orders to lift blended margin.",
        "2. **Q4 Inventory Readiness:** Pre-allocate stock for the Top 10 SKUs ahead of the peak Q4 demand spike.",
        "3. **Discount Governance:** Monitor orders with >15% discounts in lower-margin Furniture sub-categories (`Tables`, `Bookcases`) to prevent margin compression.",
    ]
    insights_md_path.parent.mkdir(parents=True, exist_ok=True)
    insights_md_path.write_text("\n".join(insights) + "\n", encoding="utf-8")

    return saved_paths
