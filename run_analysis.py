"""
run_analysis.py
===============

Runs every experiment in the project and saves the results:

    figures/1_cumulative_returns.png   - plain vs managed momentum, 1927-2026
    figures/2_crash_states.png         - WHEN momentum crashes (market states)
    figures/3_volatility_buckets.png   - WHY scaling works (risk vs reward by
                                         volatility forecast)
    figures/4_position_size.png        - what the managed strategy actually does
    figures/5_out_of_sample.png        - does it still work after the paper?
    results/*.csv                      - every table behind the README

Run it from the project folder with:   python run_analysis.py
"""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from momentum import (apply_scaling_costs, breakeven_cost, build_strategies,
                      compare, load_data, performance)

# ---------------------------------------------------------------------------
# Setup: folders and a consistent chart style
# ---------------------------------------------------------------------------
FIG_DIR, RES_DIR = Path("figures"), Path("results")
FIG_DIR.mkdir(exist_ok=True)
RES_DIR.mkdir(exist_ok=True)

BLUE = "#257de0"     # volatility-managed momentum
ORANGE = "#f47230"   # plain momentum
GREY = "#6b6b6b"     # neutral elements
COLORS = {"plain": ORANGE, "managed": BLUE}
LABELS = {"plain": "Plain momentum", "managed": "Volatility-managed"}

plt.rcParams.update({
    "figure.dpi": 150, "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.8,
    "axes.edgecolor": "#9c9c9c", "axes.axisbelow": True, "axes.titlesize": 11, "axes.titleweight": "bold",
    "legend.frameon": False,
})

# The paper (Barroso & Santa-Clara 2015) used data up to 2011. Everything
# after that is data the method was never designed on: a genuine
# out-of-sample test.
PAPER_END = "2011-12-31"
OOS_START = "2012-01-01"


def pct(x, digits=1):
    return f"{100 * x:.{digits}f}%"


# ---------------------------------------------------------------------------
# Load data and build the two strategies (baseline settings from the paper:
# 12% target volatility, 126-day lookback, no leverage cap)
# ---------------------------------------------------------------------------
data = load_data()
strats = build_strategies(data)
start, end = strats.index[0], strats.index[-1]
print(f"Sample: {start:%b %Y} to {end:%b %Y} ({len(strats)} months)")


# ---------------------------------------------------------------------------
# Experiment 1: full-sample comparison
# ---------------------------------------------------------------------------
full = compare(strats)
full.to_csv(RES_DIR / "1_full_sample.csv", float_format="%.4f")
print("\n=== Full sample ===")
print(full.round(3).to_string())

# --- Figure 1: cumulative returns (log scale) --------------------------------
# Log scale: equal vertical distances = equal PERCENTAGE changes, which is the
# only fair way to show 100 years of compounding on one chart.
# Fair comparison: the managed strategy runs with more leverage on average
# (mean position 1.55x), which alone would make its line climb faster. For
# this chart only, we rescale it to have exactly the same full-sample
# volatility as plain momentum. Rescaling by a constant does not change the
# Sharpe ratio, so the gap you see is purely better risk timing.
scale = strats["plain"].std() / strats["managed"].std()
chart_series = {"plain": strats["plain"], "managed": strats["managed"] * scale}
fig, ax = plt.subplots(figsize=(9, 4.8))
sharpe_of = {"plain": full.loc["Sharpe", "Plain momentum"], "managed": full.loc["Sharpe", "Vol-managed"]}
for name in ("plain", "managed"):
    wealth = (1 + chart_series[name]).cumprod()
    label = LABELS[name] + (" (scaled to same volatility)" if name == "managed" else "")
    ax.plot(wealth.index, wealth, color=COLORS[name], lw=1.6,
            label=f"{label}, Sharpe {sharpe_of[name]:.2f}")
ax.set_yscale("log")
ax.set_ylabel("Growth of $1 (log scale)")
ax.set_title("Volatility management roughly doubles momentum's Sharpe ratio, 1927–2026")
for date, text in (("1932-08-31", "1932 crash"), ("2009-05-31", "2009 crash")):
    y = (1 + strats["plain"]).cumprod().loc[date]
    ax.annotate(text, (pd.Timestamp(date), y), xytext=(0, -30 if "1932" not in text else 40),
                textcoords="offset points", ha="center", fontsize=8, color=GREY,
                arrowprops=dict(arrowstyle="-", color=GREY, lw=0.8))
ax.legend(loc="upper left", fontsize=9)
fig.tight_layout()
fig.savefig(FIG_DIR / "1_cumulative_returns.png")
plt.close(fig)


# ---------------------------------------------------------------------------
# Experiment 2: WHEN does momentum crash?
# ---------------------------------------------------------------------------
# Following Daniel & Moskowitz (2016, "Momentum crashes"), classify each month:
#   * bear market: the market's cumulative return over the previous 24 months
#     was negative (known in advance)
#   * market up / down: the market's return in the month itself (NOT known in
#     advance - this is explanation, not a trading signal)
past_24m = (1 + data["monthly"]["mkt"]).rolling(24).apply(np.prod, raw=True).shift(1) - 1
past_24m = past_24m.reindex(strats.index)
bear = past_24m < 0
up = strats["mkt"] > 0

states = {
    "Bull market,\nmarket falls": (~bear) & (~up),
    "Bull market,\nmarket rises": (~bear) & up,
    "Bear market,\nmarket falls": bear & (~up),
    "Bear market,\nmarket rebounds": bear & up,
}
state_rows = []
for label, mask in states.items():
    r = strats.loc[mask, "plain"]
    state_rows.append({"State": label.replace("\n", " "), "Months": int(mask.sum()),
                       "Avg monthly return": r.mean(), "Worst month": r.min()})
state_df = pd.DataFrame(state_rows)
state_df.to_csv(RES_DIR / "2_crash_states.csv", index=False, float_format="%.4f")
print("\n=== Momentum by market state ===")
print(state_df.round(4).to_string(index=False))

# Worst 10 months, with context
worst = strats.nsmallest(10, "plain").copy()
worst["mkt_past_24m"] = past_24m.loc[worst.index]
worst = worst[["plain", "managed", "weight", "vol_fcst", "mkt", "mkt_past_24m"]]
worst.index = worst.index.strftime("%b %Y")
worst.to_csv(RES_DIR / "2_worst_months.csv", float_format="%.4f")
print("\n=== 10 worst months of plain momentum ===")
print(worst.round(3).to_string())

# --- Figure 2: average return by market state --------------------------------
fig, ax = plt.subplots(figsize=(8, 4.5))
vals = state_df["Avg monthly return"].values * 100
bar_colors = [GREY, GREY, GREY, ORANGE]   # highlight the crash state
bars = ax.bar(list(states.keys()), vals, color=bar_colors, width=0.6,
              edgecolor="white", linewidth=2)
for b, v, n in zip(bars, vals, state_df["Months"]):
    ax.annotate(f"{v:+.2f}%\n({n} months)", (b.get_x() + b.get_width() / 2, v),
                xytext=(0, 6 if v >= 0 else -26), textcoords="offset points",
                ha="center", fontsize=8.5)
ax.axhline(0, color=GREY, lw=0.8)
ax.set_ylabel("Average monthly return of plain momentum (%)")
ax.set_title("Momentum crashes when a bear market suddenly rebounds")
ax.margins(y=0.25)
fig.tight_layout()
fig.savefig(FIG_DIR / "2_crash_states.png")
plt.close(fig)


# ---------------------------------------------------------------------------
# Experiment 3: WHY does volatility scaling work?
# ---------------------------------------------------------------------------
# Sort months into five equal groups by the volatility forecast made the month
# before. If high-volatility months paid proportionally more, scaling down
# would just give up return. The finding: they carry far more risk but NOT
# more return - so cutting exposure there improves return per unit of risk.
strats["vol_bucket"] = pd.qcut(strats["vol_fcst"], 5,
                               labels=["1\n(calmest)", "2", "3", "4", "5\n(wildest)"])
bucket = strats.groupby("vol_bucket", observed=True)["plain"].agg(
    mean=lambda r: r.mean() * 12,
    vol=lambda r: r.std() * np.sqrt(12))
bucket["sharpe"] = bucket["mean"] / bucket["vol"]
bucket.to_csv(RES_DIR / "3_volatility_buckets.csv", float_format="%.4f")
print("\n=== Plain momentum by volatility-forecast quintile ===")
print(bucket.round(3).to_string())

# Also check that the forecast actually predicts volatility: correlation
# between forecast and the realised volatility of the same month (from daily data)
realised = (data["daily"]["mom"] ** 2).resample("ME").mean().pow(0.5) * np.sqrt(252)
corr = np.corrcoef(strats["vol_fcst"], realised.reindex(strats.index))[0, 1]
print(f"\nCorrelation between forecast and realised monthly volatility: {corr:.2f}")

# --- Figure 3: two panels (risk and reward are different units, so they get
# separate axes rather than one chart with two scales) -------------------------
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(9, 4.2), sharex=True)
x = list(bucket.index)
ax1.bar(x, bucket["vol"] * 100, color=GREY, width=0.6, edgecolor="white", linewidth=2)
ax1.set_title("Risk rises sharply…")
ax1.set_ylabel("Annualised volatility (%)")
ax2.bar(x, bucket["mean"] * 100, color=ORANGE, width=0.6, edgecolor="white", linewidth=2)
ax2.axhline(0, color=GREY, lw=0.8)
ax2.set_title("…but return does not")
ax2.set_ylabel("Annualised mean return (%)")
for ax in (ax1, ax2):
    ax.set_xlabel("Volatility forecast quintile")
fig.suptitle("Plain momentum, grouped by last month's volatility forecast", fontsize=10, color=GREY)
fig.tight_layout()
fig.savefig(FIG_DIR / "3_volatility_buckets.png")
plt.close(fig)


# --- Figure 4: what the managed strategy does --------------------------------
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 5.2), sharex=True,
                               gridspec_kw={"height_ratios": [1, 1]})
ax1.plot(strats.index, strats["vol_fcst"] * 100, color=GREY, lw=1)
ax1.set_ylabel("Vol forecast (%)")
ax1.set_title("When momentum gets volatile, the managed strategy cuts its position")
ax2.plot(strats.index, strats["weight"], color=BLUE, lw=1)
ax2.axhline(1, color=GREY, lw=0.8, ls="--")
ax2.set_ylabel("Position size\n(1 = same as plain)")
fig.tight_layout()
fig.savefig(FIG_DIR / "4_position_size.png")
plt.close(fig)


# ---------------------------------------------------------------------------
# Experiment 4: out-of-sample
# ---------------------------------------------------------------------------
periods = {
    f"Full sample\n{start:%Y}–{end:%Y}": (None, None),
    f"Paper's sample\n{start:%Y}–2011": (None, PAPER_END),
    f"Out-of-sample\n2012–{end:%Y}": (OOS_START, None),
}
oos_rows = []
for label, (a, b) in periods.items():
    t = compare(strats, a, b)
    oos_rows.append({"Period": label.replace("\n", " "),
                     "Months": int(t.loc["Months", "Plain momentum"]),
                     "Sharpe plain": t.loc["Sharpe", "Plain momentum"],
                     "Sharpe managed": t.loc["Sharpe", "Vol-managed"],
                     "Worst month plain": t.loc["Worst month", "Plain momentum"],
                     "Worst month managed": t.loc["Worst month", "Vol-managed"],
                     "Max DD plain": t.loc["Max drawdown", "Plain momentum"],
                     "Max DD managed": t.loc["Max drawdown", "Vol-managed"]})
oos_df = pd.DataFrame(oos_rows)
oos_df.to_csv(RES_DIR / "4_out_of_sample.csv", index=False, float_format="%.4f")
print("\n=== Out-of-sample ===")
print(oos_df.round(3).to_string(index=False))

# A rough sense of statistical uncertainty: the standard error of an
# annualised Sharpe ratio is approximately sqrt(1/years) (Lo, 2002, assuming
# roughly independent returns). With 15 years that is ~0.26 - so out-of-sample
# results are suggestive, not conclusive, on their own.
oos_years = len(strats.loc[OOS_START:]) / 12
print(f"Approx. standard error of an annual Sharpe over {oos_years:.0f} years: {np.sqrt(1 / oos_years):.2f}")

# --- Figure 5: Sharpe by period ----------------------------------------------
fig, ax = plt.subplots(figsize=(8, 4.3))
xpos = np.arange(len(oos_df))
w = 0.36
for i, (name, col) in enumerate((("plain", "Sharpe plain"), ("managed", "Sharpe managed"))):
    bars = ax.bar(xpos + (i - 0.5) * w, oos_df[col], w, color=COLORS[name],
                  edgecolor="white", linewidth=2, label=LABELS[name])
    for b, v in zip(bars, oos_df[col]):
        ax.annotate(f"{v:.2f}", (b.get_x() + b.get_width() / 2, v), xytext=(0, 3),
                    textcoords="offset points", ha="center", fontsize=8.5)
ax.set_xticks(xpos, list(periods.keys()))
ax.set_ylabel("Sharpe ratio (annualised)")
ax.set_title("The improvement survives out-of-sample, though both are weaker since 2012")
ax.legend(loc="upper right", fontsize=9)
ax.margins(y=0.15)
fig.tight_layout()
fig.savefig(FIG_DIR / "5_out_of_sample.png")
plt.close(fig)


# ---------------------------------------------------------------------------
# Experiment 5: transaction costs of the scaling
# ---------------------------------------------------------------------------
cost_rows = []
for bps in (0, 10, 25, 50, 100):
    r = apply_scaling_costs(strats, bps / 10_000)
    cost_rows.append({"Cost per $ traded (bps)": bps, "Sharpe managed": performance(r)["Sharpe"]})
cost_df = pd.DataFrame(cost_rows)
cost_df.to_csv(RES_DIR / "5_costs.csv", index=False, float_format="%.4f")
be = breakeven_cost(strats)
avg_turnover = (2 * strats["weight"].diff().abs()).mean()
print("\n=== Cost of resizing the position ===")
print(cost_df.round(3).to_string(index=False))
print(f"Average monthly turnover from resizing: {avg_turnover:.2f} x capital")
print(f"Break-even cost (managed Sharpe = plain Sharpe): {be * 10_000:.0f} bps per $ traded")


# ---------------------------------------------------------------------------
# Experiment 6: robustness to the settings
# ---------------------------------------------------------------------------
rob_rows = []
for lb, label in ((21, "1 month"), (63, "3 months"), (126, "6 months (baseline)"), (252, "12 months")):
    s = build_strategies(data, lookback_days=lb)
    t = compare(s)
    rob_rows.append({"Setting": f"Lookback {label}", "Sharpe plain": t.loc["Sharpe", "Plain momentum"],
                     "Sharpe managed": t.loc["Sharpe", "Vol-managed"],
                     "Max position": s["weight"].max()})
for cap in (2.0, 1.5):
    s = build_strategies(data, max_weight=cap)
    t = compare(s)
    rob_rows.append({"Setting": f"Position capped at {cap:g}x", "Sharpe plain": t.loc["Sharpe", "Plain momentum"],
                     "Sharpe managed": t.loc["Sharpe", "Vol-managed"],
                     "Max position": s["weight"].max()})
rob_df = pd.DataFrame(rob_rows)
rob_df.to_csv(RES_DIR / "6_robustness.csv", index=False, float_format="%.4f")
print("\n=== Robustness ===")
print(rob_df.round(3).to_string(index=False))
print("\nWeight stats (baseline):")
print(strats["weight"].describe().round(2).to_string())

print("\nFigures saved to ./figures, tables to ./results")
