"""Day 2 (M2): the 2019-2022 sales and profit review, computed from the validated DuckDB database.

    python src/analysis.py

Reads outputs/sh.duckdb (built by src/load_and_validate.py) on a read-only connection and writes
  reports/data/m2_results.json   every number used in the memo, dashboard and slides
  reports/figures/*.png          the charts, and the KPI dashboard (dashboard.png)
Margins use costed rows only (DQ-04: 2,804 sales have no cost row), so profit and its revenue cover the same rows.
src/check_results.py re-computes the headline numbers independently from the raw CSVs.
"""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

import duckdb
import matplotlib.pyplot as plt
import numpy as np

import viz

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
DATA, FIG = ROOT / "reports" / "data", ROOT / "reports" / "figures"
DATA.mkdir(parents=True, exist_ok=True)
FIG.mkdir(parents=True, exist_ok=True)

con = duckdb.connect(str(ROOT / "outputs" / "sh.duckdb"), read_only=True,
                     config={"enable_external_access": False})

# One enriched base: sale-level rows with labels, cost (NULL when no cost row, DQ-04) and promotion flag (DQ-03).
con.execute("""CREATE TEMP VIEW base AS
    SELECT s.time_id, year(s.time_id) AS year, strftime(s.time_id, '%Y-%m') AS ym, s.cust_id, s.prod_id,
           p.prod_name, p.prod_category AS category, ch.channel_desc AS channel, co.country_name AS country,
           co.country_region AS region, s.promo_id <> 999 AS promoted, s.amount_sold AS amount,
           c.unit_cost::DECIMAL(12, 2) * s.quantity_sold AS cost   -- DECIMAL: exact, run-to-run identical sums
    FROM sales s JOIN products p USING (prod_id) JOIN channels ch USING (channel_id)
    JOIN customers cu USING (cust_id) JOIN countries co ON co.country_id = cu.country_id
    LEFT JOIN costs c USING (prod_id, time_id, promo_id, channel_id)""")


def rows(sql: str) -> list[dict]:
    cursor = con.execute(sql)
    names = [d[0] for d in cursor.description]
    return [{n: float(v) if isinstance(v, Decimal) else v for n, v in zip(names, r)} for r in cursor.fetchall()]


def one(sql: str):
    value = con.execute(sql).fetchall()[0][0]
    return float(value) if isinstance(value, Decimal) else value


# Control totals: stop if the base view does not reconcile to the source.
assert one("SELECT COUNT(*) FROM base") == 918843, "row count does not match the control total"
assert round(one("SELECT SUM(amount) FROM base"), 2) == 98205831.21, "amount does not match the control total"

MARGIN = ("SUM(amount - cost) AS profit, SUM(amount) FILTER (cost IS NOT NULL) AS costed_revenue, "
          "100 * SUM(amount - cost) / SUM(amount) FILTER (cost IS NOT NULL) AS margin_pct")
R = {}
R["kpi"] = rows(f"""SELECT COUNT(*) AS sales_rows, SUM(amount) AS revenue, {MARGIN},
    COUNT(*) FILTER (cost IS NULL) AS uncosted_rows, SUM(amount) FILTER (cost IS NULL) AS uncosted_revenue,
    COUNT(DISTINCT cust_id) AS buyers, AVG(amount) AS avg_ticket FROM base""")[0]
R["kpi"]["customers_in_table"] = one("SELECT COUNT(*) FROM customers")

R["annual"] = rows(f"""SELECT year, SUM(amount) AS revenue, COUNT(*) AS sales_rows, {MARGIN},
    100 * (SUM(amount) / LAG(SUM(amount)) OVER (ORDER BY year) - 1) AS growth_pct
    FROM base GROUP BY year ORDER BY year""")
R["monthly"] = rows("SELECT ym, SUM(amount) AS revenue FROM base GROUP BY ym ORDER BY ym")
R["monthly_by_channel"] = rows("SELECT ym, channel, SUM(amount) AS revenue FROM base GROUP BY ym, channel ORDER BY ym, channel")

for dim in ("channel", "category", "region"):
    R[dim] = rows(f"""SELECT {dim}, SUM(amount) AS revenue, 100 * SUM(amount) / SUM(SUM(amount)) OVER () AS share_pct,
        COUNT(*) AS sales_rows, AVG(amount) AS avg_ticket, {MARGIN},
        SUM(amount) FILTER (year = 2021) AS revenue_2021, SUM(amount) FILTER (year = 2022) AS revenue_2022
        FROM base GROUP BY {dim} ORDER BY revenue DESC, {dim}""")

R["top_countries"] = rows("""SELECT country, SUM(amount) AS revenue, 100 * SUM(amount) / SUM(SUM(amount)) OVER () AS share_pct
    FROM base GROUP BY country ORDER BY revenue DESC, country LIMIT 5""")
R["top_products"] = rows("""SELECT prod_name AS product, category, SUM(amount) AS revenue,
    100 * SUM(amount) / SUM(SUM(amount)) OVER () AS share_pct FROM base
    GROUP BY prod_name, category ORDER BY revenue DESC, product LIMIT 10""")
R["top10_product_share_pct"] = sum(p["share_pct"] for p in R["top_products"])

R["promotion"] = rows(f"""SELECT CASE WHEN promoted THEN 'Promotion' ELSE 'No promotion' END AS promotion,
    COUNT(*) AS sales_rows, 100 * COUNT(*) / SUM(COUNT(*)) OVER () AS row_share_pct, SUM(amount) AS revenue,
    100 * SUM(amount) / SUM(SUM(amount)) OVER () AS revenue_share_pct, AVG(amount) AS avg_ticket, {MARGIN}
    FROM base GROUP BY promoted ORDER BY promoted""")
# Like-for-like: the same product in the same channel, with vs without promotion (removes mix effects).
R["promotion_like_for_like"] = rows("""WITH pc AS (
        SELECT prod_id, channel, AVG(amount) FILTER (promoted) AS promo_ticket,
               AVG(amount) FILTER (NOT promoted) AS base_ticket, COUNT(*) FILTER (promoted) AS promo_rows
        FROM base GROUP BY prod_id, channel HAVING promo_ticket IS NOT NULL AND base_ticket IS NOT NULL)
    SELECT COUNT(*) AS product_channel_pairs, SUM(promo_rows) AS promo_rows,
           100 * (SUM(promo_ticket * promo_rows) / SUM(base_ticket * promo_rows) - 1) AS weighted_ticket_diff_pct FROM pc""")[0]

# 2021 -> 2022 growth bridge: which categories and channels added the +18.4%.
for dim in ("category", "channel"):
    R[f"bridge_{dim}"] = rows(f"""SELECT {dim}, SUM(amount) FILTER (year = 2022) - SUM(amount) FILTER (year = 2021) AS change,
        100 * (SUM(amount) FILTER (year = 2022) / SUM(amount) FILTER (year = 2021) - 1) AS growth_pct
        FROM base GROUP BY {dim} ORDER BY change DESC, {dim}""")

# Customers: RFM as of the last sale date, quartile scores (4 = best), tie-broken by customer id.
con.execute("""CREATE TEMP TABLE buyers AS
    WITH c AS (SELECT cust_id, date_diff('day', MAX(time_id), (SELECT MAX(time_id) FROM base)) AS recency_days,
                      COUNT(*) AS purchases, SUM(amount) AS spend FROM base GROUP BY cust_id)
    SELECT c.*, 5 - NTILE(4) OVER (ORDER BY recency_days, cust_id) AS r,
           NTILE(4) OVER (ORDER BY purchases, cust_id) AS f, NTILE(4) OVER (ORDER BY spend, cust_id) AS m,
           d.affinity_card
    FROM c LEFT JOIN supplementary_demographics d USING (cust_id)""")
con.execute("""CREATE TEMP VIEW segmented AS SELECT *, CASE
        WHEN r >= 3 AND f >= 3 AND m >= 3 THEN 'Champions'
        WHEN r <= 2 AND m >= 3 THEN 'At-risk high value'
        WHEN r >= 3 THEN 'Recent, lower value'
        ELSE 'Lapsed, lower value' END AS segment FROM buyers""")
R["segments"] = rows("""SELECT segment, COUNT(*) AS buyers, 100 * COUNT(*) / SUM(COUNT(*)) OVER () AS buyer_share_pct,
    SUM(spend) AS revenue, 100 * SUM(spend) / SUM(SUM(spend)) OVER () AS revenue_share_pct,
    AVG(spend) AS avg_spend, AVG(purchases) AS avg_purchases, MEDIAN(recency_days) AS median_recency_days
    FROM segmented GROUP BY segment ORDER BY revenue DESC""")
R["pareto"] = rows("""WITH ranked AS (SELECT spend, ROW_NUMBER() OVER (ORDER BY spend DESC, cust_id) AS n,
        COUNT(*) OVER () AS total, SUM(spend) OVER () AS all_spend FROM buyers)
    SELECT 100.0 * n / total AS buyer_pct, 100 * SUM(spend) OVER (ORDER BY n) / all_spend AS cum_revenue_pct
    FROM ranked ORDER BY n""")
R["pareto_points"] = {f"top_{k}pct": next(p["cum_revenue_pct"] for p in R["pareto"] if p["buyer_pct"] >= k)
                      for k in (1, 10, 20, 50)}
R["active_2022"] = rows("""SELECT COUNT(DISTINCT cust_id) FILTER (year = 2022) AS buyers_2022,
    COUNT(DISTINCT cust_id) FILTER (year = 2021) AS buyers_2021,
    COUNT(DISTINCT cust_id) FILTER (year = 2021 AND cust_id IN (SELECT cust_id FROM base WHERE year = 2022)) AS retained_2021_to_2022
    FROM base""")[0]
R["buyers_by_year"] = rows("""SELECT year, COUNT(DISTINCT cust_id) AS buyers, SUM(amount) AS revenue,
    SUM(amount) / COUNT(DISTINCT cust_id) AS revenue_per_buyer, COUNT(*) / COUNT(DISTINCT cust_id) AS purchases_per_buyer
    FROM base GROUP BY year ORDER BY year""")
# Channel x category change 2021 -> 2022: what is behind the Internet surge and the Direct Sales decline.
R["bridge_channel_category"] = rows("""SELECT channel, category,
    SUM(amount) FILTER (year = 2021) AS revenue_2021, SUM(amount) FILTER (year = 2022) AS revenue_2022,
    COALESCE(SUM(amount) FILTER (year = 2022), 0) - COALESCE(SUM(amount) FILTER (year = 2021), 0) AS change
    FROM base WHERE channel IN ('Internet', 'Direct Sales') GROUP BY channel, category ORDER BY channel, change DESC""")
R["internet_share_by_year"] = rows("""SELECT year, 100 * SUM(amount) FILTER (channel = 'Internet') / SUM(amount) AS internet_share_pct,
    100 * SUM(amount) FILTER (channel = 'Direct Sales') / SUM(amount) AS direct_share_pct FROM base GROUP BY year ORDER BY year""")
# Affinity card is known only for buyers who appear in supplementary_demographics.
R["affinity"] = rows("""SELECT CASE affinity_card WHEN 1 THEN 'Card holder' WHEN 0 THEN 'No card' ELSE 'Unknown' END AS affinity,
    COUNT(*) AS buyers, AVG(spend) AS avg_spend, AVG(purchases) AS avg_purchases, SUM(spend) / SUM(purchases) AS avg_ticket,
    MEDIAN(spend) AS median_spend FROM buyers GROUP BY 1 ORDER BY 1""")

def rounded(value):
    """Ratios and averages are doubles; 6 decimals keeps the file byte-identical between runs."""
    if isinstance(value, float):
        return round(value, 6)
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    if isinstance(value, list):
        return [rounded(v) for v in value]
    return value


(DATA / "m2_results.json").write_text(json.dumps(rounded(R), indent=2, default=float) + "\n")

# ------------------------------------------------------------------ charts
k = R["kpi"]
years = [a["year"] for a in R["annual"]]

fig, ax = plt.subplots(figsize=(7, 3.6))
bars = ax.bar([str(y) for y in years], [a["revenue"] for a in R["annual"]], color=viz.BLUE, width=0.6)
for bar, a in zip(bars, R["annual"]):
    label = f"${a['revenue'] / 1e6:.2f}M" + ("" if a["growth_pct"] is None else f"\n{a['growth_pct']:+.1f}%")
    ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height(), label, ha="center", va="bottom", fontsize=9, color=viz.INK)
ax.set_title("Revenue by year: 2022 broke out to a record $28.1M (+18.4%)")
viz.money_axis(ax); viz.clean(ax); ax.set_ylim(0, 33e6)
viz.save(fig, FIG / "revenue_by_year.png")

fig, ax = plt.subplots(figsize=(9, 3.6))
for ch in ("Direct Sales", "Partners", "Internet"):
    series = [m["revenue"] for m in R["monthly_by_channel"] if m["channel"] == ch]
    ax.plot(range(len(series)), series, color=viz.CHANNEL_COLORS[ch], label=ch)
    ax.text(len(series) - 0.5, series[-1], f" {ch}", color=viz.INK_2, va="center", fontsize=9)
ticks = [i for i, m in enumerate(R["monthly"]) if m["ym"].endswith("-01")]
ax.set_xticks(ticks, [R["monthly"][i]["ym"][:4] for i in ticks])
ax.set_title("Monthly revenue by channel (Tele Sales: 2019 only, 0.3%, omitted)", pad=28)
viz.money_axis(ax); viz.clean(ax); ax.set_xlim(-1, 56); viz.legend_above(ax)
viz.save(fig, FIG / "monthly_by_channel.png")

fig, axes = plt.subplots(1, 2, figsize=(10, 3.4))
cats = [c["category"] for c in R["category"]]
axes[0].barh(cats[::-1], [c["revenue"] for c in R["category"]][::-1], color=viz.BLUE, height=0.6)
for i, c in enumerate(R["category"][::-1]):
    axes[0].text(c["revenue"], i, f" {c['share_pct']:.1f}%", va="center", fontsize=9, color=viz.INK)
axes[0].set_title("Revenue by category (share of total)")
viz.money_axis(axes[0], "x"); viz.clean(axes[0], "x"); axes[0].set_xlim(0, 37e6)
axes[1].barh(cats[::-1], [c["margin_pct"] for c in R["category"]][::-1], color=viz.BLUE, height=0.6)
for i, c in enumerate(R["category"][::-1]):
    axes[1].text(c["margin_pct"], i, f" {c['margin_pct']:.1f}%", va="center", fontsize=9, color=viz.INK)
axes[1].axvline(k["margin_pct"], color=viz.MUTED, linewidth=1, linestyle="--")
axes[1].text(k["margin_pct"] + 0.3, len(cats) - 0.45, f"overall {k['margin_pct']:.1f}%", color=viz.INK_2, fontsize=8, ha="left")
axes[1].set_title("Margin % by category (costed rows)")
axes[1].set_xlim(0, 30); viz.percent_axis(axes[1]); viz.clean(axes[1], "x")
viz.save(fig, FIG / "category_revenue_margin.png")

def bridge_chart(dim: str, title: str, path: Path, xlim: tuple[float, float]) -> None:
    """Diverging bars: blue = added revenue, red = lost revenue, 2022 vs 2021."""
    bridge = [b for b in R[f"bridge_{dim}"] if b["change"] is not None]
    fig, ax = plt.subplots(figsize=(7, 0.55 * len(bridge) + 0.9))
    ax.barh([b[dim] for b in bridge][::-1], [b["change"] for b in bridge][::-1],
            color=[viz.BLUE if b["change"] >= 0 else viz.RED for b in bridge][::-1], height=0.6)
    for i, b in enumerate(bridge[::-1]):
        label = f"{viz.signed_millions(b['change'])} ({b['growth_pct']:+.0f}%)"
        # Labels sit right of the bar end, or right of zero for losses, so they never meet the category axis.
        ax.text(max(b["change"], 0), i, f" {label}", va="center", fontsize=9, color=viz.INK, ha="left")
    ax.axvline(0, color=viz.AXIS, linewidth=1)
    ax.set_title(title)
    viz.money_axis(ax, "x"); viz.clean(ax, "x"); ax.set_xlim(*xlim)
    viz.save(fig, path)


bridge_chart("category", "Where 2022's +$4.37M came from: change vs 2021 by category",
             FIG / "growth_bridge_category.png", (-1.6e6, 2.9e6))
bridge_chart("channel", "Internet added $4.8M in 2022 while Direct Sales shrank",
             FIG / "growth_bridge_channel.png", (-2.2e6, 6.6e6))

fig, ax = plt.subplots(figsize=(6, 3.6))
ax.plot([p["buyer_pct"] for p in R["pareto"]], [p["cum_revenue_pct"] for p in R["pareto"]], color=viz.BLUE)
for share in (10, 20):
    y = R["pareto_points"][f"top_{share}pct"]
    ax.plot([share], [y], "o", color=viz.BLUE, markersize=6, markeredgecolor=viz.SURFACE, markeredgewidth=2)
    ax.text(share + 2, y - 4, f"top {share}% of buyers = {y:.0f}% of revenue", fontsize=9, color=viz.INK)
ax.set_xlabel("% of buyers, highest spend first"); ax.set_ylabel("cumulative % of revenue")
ax.set_title("Revenue concentration across 7,059 buyers")
ax.set_xlim(0, 100); ax.set_ylim(0, 102); viz.clean(ax)
viz.save(fig, FIG / "customer_concentration.png")

# KPI dashboard: four stat tiles + four charts on one page.
fig = plt.figure(figsize=(16, 9.5))
grid = fig.add_gridspec(3, 4, height_ratios=[0.38, 1, 1], hspace=0.6, wspace=0.35)
tiles = [("Revenue 2019-2022", f"${k['revenue'] / 1e6:.1f}M", f"{k['sales_rows']:,} sales"),
         ("2022 revenue", f"${R['annual'][-1]['revenue'] / 1e6:.2f}M", f"{R['annual'][-1]['growth_pct']:+.1f}% vs 2021"),
         ("Profit (costed sales)", f"${k['profit'] / 1e6:.2f}M", f"margin {k['margin_pct']:.1f}%"),
         ("Buyers", f"{k['buyers']:,}", f"of {k['customers_in_table']:,} customers")]
for i, (title, value, sub) in enumerate(tiles):
    ax = fig.add_subplot(grid[0, i]); ax.axis("off")
    ax.text(0, 1.0, title, fontsize=11, color=viz.INK_2, va="top")
    ax.text(0, 0.5, value, fontsize=26, fontweight="bold", color=viz.INK, va="center")
    ax.text(0, 0.0, sub, fontsize=10, color=viz.INK_2, va="bottom")
ax = fig.add_subplot(grid[1, :2])
ax.bar([str(y) for y in years], [a["revenue"] for a in R["annual"]], color=viz.BLUE, width=0.6)
for x, a in enumerate(R["annual"]):
    ax.text(x, a["revenue"], f"${a['revenue'] / 1e6:.1f}M" + ("" if a["growth_pct"] is None else f" ({a['growth_pct']:+.1f}%)"),
            ha="center", va="bottom", fontsize=9)
ax.set_title("Revenue by year"); viz.money_axis(ax); viz.clean(ax); ax.set_ylim(0, 33e6)
ax = fig.add_subplot(grid[1, 2:])
for ch in ("Direct Sales", "Partners", "Internet"):
    series = [m["revenue"] for m in R["monthly_by_channel"] if m["channel"] == ch]
    ax.plot(range(len(series)), series, color=viz.CHANNEL_COLORS[ch], label=ch, linewidth=1.8)
ax.set_xticks(ticks, [R["monthly"][i]["ym"][:4] for i in ticks])
ax.set_title("Monthly revenue by channel", pad=24); viz.money_axis(ax); viz.clean(ax); viz.legend_above(ax)
ax = fig.add_subplot(grid[2, :2])
ch_rows = [c for c in R["channel"]]
ax.barh([c["channel"] for c in ch_rows][::-1], [c["revenue"] for c in ch_rows][::-1],
        color=[viz.CHANNEL_COLORS[c["channel"]] for c in ch_rows][::-1], height=0.6)
for i, c in enumerate(ch_rows[::-1]):
    margin = "no cost data" if c["margin_pct"] is None else f"margin {c['margin_pct']:.1f}%"
    ax.text(c["revenue"], i, f" {c['share_pct']:.1f}% · {margin}", va="center", fontsize=9)
ax.set_title("Revenue share and margin by channel"); viz.money_axis(ax, "x"); viz.clean(ax, "x"); ax.set_xlim(0, 85e6)
ax = fig.add_subplot(grid[2, 2:])
ax.barh(cats[::-1], [c["margin_pct"] for c in R["category"]][::-1], color=viz.BLUE, height=0.6)
for i, c in enumerate(R["category"][::-1]):
    ax.text(c["margin_pct"], i, f" {c['margin_pct']:.1f}% · ${c['revenue'] / 1e6:.1f}M", va="center", fontsize=9)
ax.set_title("Margin % by category (revenue in label)"); ax.set_xlim(0, 33); viz.percent_axis(ax); viz.clean(ax, "x")
fig.suptitle("Oracle SH sales review 2019-2022: executive KPI dashboard", x=0.01, ha="left", fontsize=16, fontweight="bold")
viz.note(fig, "Source: Oracle SH sample schema (fictional company), outputs/sh.duckdb. Margins on costed sales only "
              "(2,804 sales without a cost row excluded, DQ-04). Built by src/analysis.py.")
viz.save(fig, FIG / "dashboard.png")

print(f"revenue {k['revenue']:,.2f} · profit {k['profit']:,.2f} · margin {k['margin_pct']:.2f}% · buyers {k['buyers']:,}")
for a in R["annual"]:
    print(a["year"], f"{a['revenue']:,.2f}", "" if a["growth_pct"] is None else f"{a['growth_pct']:+.2f}%")
print("wrote", (DATA / "m2_results.json").relative_to(ROOT), "and", len(list(FIG.glob("*.png"))), "figures")
