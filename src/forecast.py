"""Day 4: forecast 2023 monthly revenue by channel, with a backtest and an uncertainty band.

    python src/forecast.py

Four transparent methods are compared on two backtests (train 2019-2020 -> predict 2021; train 2019-2021 -> 2022),
monthly, per channel:
  seasonal_naive    same month last year
  naive_x_growth    same month last year x last year's growth
  sage_method       last year x (1 + average annual growth) x average seasonal share  (Sage Pilot's 2026-12-18 method)
  share_x_trend     average seasonal share x linear trend of annual totals
Selection (parsimony): among methods within 2 points of the lowest mean absolute % error (MAPE) on total monthly
revenue, use the one that extrapolates least (smallest implied change vs the last year). Two backtest years cannot
separate errors that close, and growth-extrapolating methods carry Internet's one-off 2022 jump (+257%) forward.
The band is +/- the chosen method's backtest MAPE. An explicit scenario adds Internet at its H2-2022 run-rate.
Tele Sales stopped after 2019 and is forecast at 0. Writes reports/data/forecast.json and reports/figures/forecast_2023.png.
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import matplotlib.pyplot as plt
import numpy as np

import viz

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
con = duckdb.connect(str(ROOT / "outputs" / "sh.duckdb"), read_only=True, config={"enable_external_access": False})
CHANNELS = ["Direct Sales", "Partners", "Internet"]
YEARS = [2019, 2020, 2021, 2022]

rows = con.execute("""SELECT channel_desc, year, month, SUM(amount_sold)::DOUBLE FROM sales_enriched
                      GROUP BY ALL ORDER BY ALL""").fetchall()
series = {c: np.zeros((len(YEARS), 12)) for c in CHANNELS}           # channel -> [year, month]
for channel, year, month, amount in rows:
    if channel in series:
        series[channel][YEARS.index(year), month - 1] = amount
tele_years = sorted({y for c, y, _, _ in rows if c == "Tele Sales"})
assert round(sum(r[3] for r in rows), 2) == 98205831.21, "forecast input does not reconcile to the control total"


def forecast(history: np.ndarray, method: str) -> np.ndarray:
    """history: [n_years, 12] for one channel -> 12 monthly values for the next year."""
    annual = history.sum(axis=1)
    share = (history / annual[:, None]).mean(axis=0)
    if method == "seasonal_naive":
        return history[-1]
    if method == "naive_x_growth":
        return history[-1] * annual[-1] / annual[-2]
    if method == "sage_method":
        return annual[-1] * (1 + np.mean(annual[1:] / annual[:-1] - 1)) * share
    if method == "share_x_trend":
        slope, intercept = np.polyfit(np.arange(len(annual)), annual, 1)
        return max(slope * len(annual) + intercept, 0) * share
    raise ValueError(method)


METHODS = ["seasonal_naive", "naive_x_growth", "sage_method", "share_x_trend"]
backtest = {}
for method in METHODS:
    errors, channel_errors = [], {c: [] for c in CHANNELS}
    for test in (2, 3):                                    # predict 2021 from 2019-20, then 2022 from 2019-21
        predicted = {c: forecast(series[c][:test], method) for c in CHANNELS}
        actual_total = sum(series[c][test] for c in CHANNELS)
        errors.append(np.mean(np.abs(sum(predicted.values()) - actual_total) / actual_total) * 100)
        for c in CHANNELS:
            channel_errors[c].append(np.mean(np.abs(predicted[c] - series[c][test]) / series[c][test]) * 100)
    backtest[method] = {"mape_total_pct": float(np.mean(errors)), "mape_by_fold": [float(e) for e in errors],
                        "mape_by_channel_pct": {c: float(np.mean(v)) for c, v in channel_errors.items()}}
lowest = min(backtest[m]["mape_total_pct"] for m in METHODS)
close = [m for m in METHODS if backtest[m]["mape_total_pct"] <= lowest + 2]
implied_change = {m: abs(sum(forecast(series[c], m).sum() for c in CHANNELS) / sum(series[c][3].sum() for c in CHANNELS) - 1)
                  for m in close}
best = min(close, key=lambda m: (implied_change[m], backtest[m]["mape_total_pct"]))
band = backtest[best]["mape_total_pct"] / 100
# Upside scenario: Internet holds its July-December 2022 monthly average for all of 2023.
internet_run_rate = float(series["Internet"][3][6:].mean() * 12)

f2023 = {c: forecast(series[c], best) for c in CHANNELS}
sage_2023 = {c: forecast(series[c], "sage_method") for c in CHANNELS}
total_2023 = sum(f2023.values())
result = {
    "method": best, "band_pct": band * 100, "backtest": backtest, "tele_sales_years_with_sales": tele_years,
    "methods_within_2pts_of_best": close, "implied_change_vs_2022": implied_change,
    "scenario_internet_h2_run_rate": {"internet_2023": internet_run_rate,
                                      "total_2023": float(total_2023.sum() - f2023["Internet"].sum() + internet_run_rate)},
    "forecast_2023_by_channel": {c: float(v.sum()) for c, v in f2023.items()} | {"Tele Sales": 0.0},
    "forecast_2023_monthly_total": [float(v) for v in total_2023],
    "forecast_2023_total": float(total_2023.sum()), "actual_2022_total": float(sum(series[c][3].sum() for c in CHANNELS)),
    "sage_method_2023_by_channel_python": {c: float(v.sum()) for c, v in sage_2023.items()},
    "sage_reported_2023_by_channel": {"Direct Sales": 12733119.53, "Internet": 11601753.64, "Partners": 9320793.00,
                                      "Tele Sales": 416139.42},
}
result["growth_vs_2022_pct"] = 100 * (result["forecast_2023_total"] / result["actual_2022_total"] - 1)
(ROOT / "reports" / "data" / "forecast.json").write_text(json.dumps(result, indent=2) + "\n")

# Chart: monthly total 2019-2022 actual, 2023 forecast with the backtest band.
actual = sum(series[c] for c in CHANNELS).ravel()
x_hist, x_fc = np.arange(48), np.arange(48, 60)
fig, ax = plt.subplots(figsize=(9, 3.6))
ax.plot(x_hist, actual, color=viz.BLUE, label="Actual (excl. Tele Sales)")
ax.fill_between(x_fc, total_2023 * (1 - band), total_2023 * (1 + band), color=viz.BLUE, alpha=0.15, linewidth=0,
                label=f"Backtest error band (±{band * 100:.0f}%)")
ax.plot(np.r_[47, x_fc], np.r_[actual[-1], total_2023], color=viz.BLUE, linestyle="--", label="2023 forecast")
ax.set_xticks(np.arange(0, 60, 12), [str(y) for y in range(2019, 2024)])
change = "flat vs 2022" if abs(result["growth_vs_2022_pct"]) < 0.05 else f"{result['growth_vs_2022_pct']:+.1f}% vs 2022"
ax.set_title(f"2023 base forecast: ${total_2023.sum() / 1e6:.1f}M ({change}), "
             f"range ${total_2023.sum() * (1 - band) / 1e6:.1f}M-${total_2023.sum() * (1 + band) / 1e6:.1f}M", pad=28)
viz.money_axis(ax); viz.clean(ax); viz.legend_above(ax); ax.set_ylim(0, None)
viz.note(fig, f"Method: {best.replace('_', ' ')}, chosen on two backtests (2021, 2022). Built by src/forecast.py.")
viz.save(fig, ROOT / "reports" / "figures" / "forecast_2023.png")

for m in METHODS:
    print(f"{m:<15} MAPE total {backtest[m]['mape_total_pct']:5.1f}%  folds {[round(e, 1) for e in backtest[m]['mape_by_fold']]}  "
          f"by channel { {c: round(v, 1) for c, v in backtest[m]['mape_by_channel_pct'].items()} }")
print(f"chosen: {best}; 2023 total {total_2023.sum():,.0f} ({result['growth_vs_2022_pct']:+.1f}%), by channel",
      {c: round(v) for c, v in result["forecast_2023_by_channel"].items()})
print("sage method (python):", {c: round(v) for c, v in result["sage_method_2023_by_channel_python"].items()})
