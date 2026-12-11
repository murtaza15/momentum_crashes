"""
momentum.py
===========

Engine for the project "Momentum crashes and volatility-managed momentum".

The big picture
---------------
MOMENTUM is the tendency of stocks that rose over the past year to keep
rising for a few more months, and of losers to keep falling. A momentum
strategy BUYS recent winners and SHORT-SELLS recent losers. Because it is
long one group and short the other, it bets on winners beating losers, not
on the market going up (a "long-short" portfolio).

Momentum earns a good average return but occasionally CRASHES - most
famously in 1932 and 2009 - typically right after a market crash, when the
market rebounds and the beaten-down "loser" stocks the strategy is short
bounce back hardest.

The fix tested here (Barroso & Santa-Clara, 2015, Journal of Financial
Economics, "Momentum has its moments"):
    each month, size the position by
        weight = target volatility / recent volatility of momentum
    so we hold LESS momentum when it has recently been wild and MORE when it
    has been calm. Volatility is persistent, so recent volatility is a good
    forecast of next month's volatility.

Data
----
Kenneth French's data library (free, public). Returns are in PERCENT in the
raw files; this module converts everything to decimals (2.5% -> 0.025).

    F-F_Momentum_Factor.csv           monthly momentum factor ("Mom")
    F-F_Momentum_Factor_daily.csv     daily momentum factor
    F-F_Research_Data_Factors.csv     monthly market excess return, risk-free
    F-F_Research_Data_Factors_daily.csv  daily versions

The momentum factor is already a self-financing long-short return (long
winners, short losers), so it is an excess return: we do NOT subtract the
risk-free rate from it.
"""

import re
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).parent / "data"

TRADING_DAYS_PER_YEAR = 252
MONTHS_PER_YEAR = 12


# ---------------------------------------------------------------------------
# 1. Loading the French CSV files
# ---------------------------------------------------------------------------
# The files are not clean CSVs: they start with a text description, contain
# a monthly block followed by an ANNUAL block (rows like "  2024,  19.72"),
# and end with a copyright line. The robust way to read them is to keep only
# the lines whose first field is a date of the exact length we want:
#   monthly files -> 6 digits (YYYYMM),  daily files -> 8 digits (YYYYMMDD).
# Annual rows have 4 digits, so they are skipped automatically.

def _read_french_csv(path: Path, date_digits: int) -> pd.DataFrame:
    """Read one French data-library file into a DataFrame of decimal returns."""
    lines = path.read_text().splitlines()

    # The header row is the first line that starts with a comma, e.g.
    # ",Mkt-RF,SMB,HML,RF". Its columns name the data that follow.
    header = None
    rows = []
    date_pattern = re.compile(rf"^\s*(\d{{{date_digits}}})\s*,")
    for line in lines:
        if header is None and line.startswith(","):
            header = [c.strip() for c in line.split(",")[1:]]
            continue
        if date_pattern.match(line):
            parts = [p.strip() for p in line.split(",")]
            rows.append(parts)
        elif header is not None and rows and not line.strip():
            # A blank line after data has started = end of the first block.
            # (The annual block that follows would not match anyway, this
            # just makes the intent explicit.)
            break

    if header is None:
        # The momentum files have a single unnamed column after the date.
        header = ["Mom"]

    df = pd.DataFrame(rows, columns=["date"] + header[: len(rows[0]) - 1])
    fmt = "%Y%m" if date_digits == 6 else "%Y%m%d"
    df["date"] = pd.to_datetime(df["date"], format=fmt)
    df = df.set_index("date").astype(float)

    # French marks missing data as -99.99 or -999. Turn those into NaN.
    df = df.mask(df <= -99.99)

    # Percent -> decimal.
    return df / 100.0


def load_data(data_dir: Path = DATA_DIR) -> dict:
    """
    Load all four files and return:
        monthly: DataFrame with columns mom, mkt (market excess return), rf
                 indexed by month-end
        daily:   DataFrame with columns mom, mkt, rf indexed by trading day
    """
    mom_m = _read_french_csv(data_dir / "F-F_Momentum_Factor.csv", 6)
    mom_d = _read_french_csv(data_dir / "F-F_Momentum_Factor_daily.csv", 8)
    ff_m = _read_french_csv(data_dir / "F-F_Research_Data_Factors.csv", 6)
    ff_d = _read_french_csv(data_dir / "F-F_Research_Data_Factors_daily.csv", 8)

    def tidy(mom, ff):
        out = pd.DataFrame({
            "mom": mom.iloc[:, 0],          # the single momentum column
            "mkt": ff["Mkt-RF"],            # market return minus risk-free
            "rf": ff["RF"],                 # one-month T-bill rate
        }).dropna()
        return out

    monthly = tidy(mom_m, ff_m)
    # Put monthly observations on month-END dates so that "information known
    # at the end of month t-1" lines up cleanly with daily data.
    monthly.index = monthly.index + pd.offsets.MonthEnd(0)
    daily = tidy(mom_d, ff_d)
    return {"monthly": monthly, "daily": daily}


# ---------------------------------------------------------------------------
# 2. Forecasting volatility
# ---------------------------------------------------------------------------

def forecast_volatility(daily_mom: pd.Series, month_ends: pd.DatetimeIndex,
                        lookback_days: int = 126) -> pd.Series:
    """
    For each month, estimate momentum's volatility using ONLY daily returns
    available before that month starts.

    Method (as in Barroso & Santa-Clara): realised variance over the last
    `lookback_days` trading days (126 ~ six months),

        variance_daily = mean of squared daily returns
        annual vol     = sqrt(variance_daily * 252)

    We use the mean of SQUARED returns (not the usual standard deviation
    around the mean) because, over a few months, the daily mean is tiny and
    noisy; squared returns are the standard realised-variance estimator.

    No look-ahead: the forecast for month t uses days up to the last trading
    day of month t-1. We implement this by computing the rolling estimate on
    every day, sampling it at each month end, and shifting by one month.
    """
    rolling_var = (daily_mom ** 2).rolling(lookback_days, min_periods=lookback_days).mean()
    annual_vol = np.sqrt(rolling_var * TRADING_DAYS_PER_YEAR)

    # Value at the last trading day of each calendar month.
    vol_at_month_end = annual_vol.resample("ME").last()
    vol_at_month_end = vol_at_month_end.reindex(month_ends)

    # Shift: the estimate made at the end of month t-1 is used for month t.
    return vol_at_month_end.shift(1)


# ---------------------------------------------------------------------------
# 3. The two strategies
# ---------------------------------------------------------------------------

def build_strategies(data: dict, target_vol: float = 0.12,
                     lookback_days: int = 126, max_weight: float | None = None) -> pd.DataFrame:
    """
    Return a monthly DataFrame with:
        plain      - the standard momentum factor return
        weight     - position size of the managed strategy (1.0 = same as plain)
        managed    - volatility-managed momentum return = weight * plain
        vol_fcst   - the volatility forecast used to set the weight
        mkt        - market excess return (for the crash analysis)

    target_vol: the annualised volatility the managed strategy aims for.
        12% is the value used in the paper. Note: the target only changes the
        SCALE (leverage) of the strategy - it does not change its Sharpe
        ratio, because Sharpe is return per unit of risk.
    max_weight: optional cap on leverage (e.g. 2.0), used in the robustness
        checks because real funds limit how much they can scale up.
    """
    monthly, daily = data["monthly"], data["daily"]
    vol_fcst = forecast_volatility(daily["mom"], monthly.index, lookback_days)

    weight = target_vol / vol_fcst
    if max_weight is not None:
        weight = weight.clip(upper=max_weight)

    out = pd.DataFrame({
        "plain": monthly["mom"],
        "weight": weight,
        "vol_fcst": vol_fcst,
        "mkt": monthly["mkt"],
    })
    out["managed"] = out["weight"] * out["plain"]
    # Keep only months where a forecast exists (needs ~6 months of daily data).
    return out.dropna()


# ---------------------------------------------------------------------------
# 4. Performance statistics
# ---------------------------------------------------------------------------

def max_drawdown(returns: pd.Series) -> float:
    """
    Largest peak-to-trough fall in cumulative wealth, e.g. -0.6 = lost 60%
    from a previous high. Wealth compounds: W_t = prod(1 + r).
    """
    wealth = (1 + returns).cumprod()
    peak = wealth.cummax()
    return float((wealth / peak - 1).min())


def performance(returns: pd.Series) -> dict:
    """
    Standard summary statistics for a series of MONTHLY excess returns.

    * mean (annualised)   - average monthly return x 12
    * vol (annualised)    - monthly standard deviation x sqrt(12)
    * sharpe              - mean / vol: return per unit of risk. The key
                            number for comparing strategies of different size.
    * skew                - negative skew = occasional large losses (crashes)
    * worst month         - single worst monthly return
    * max drawdown        - worst peak-to-trough loss
    """
    r = returns.dropna()
    mean_a = r.mean() * MONTHS_PER_YEAR
    vol_a = r.std() * np.sqrt(MONTHS_PER_YEAR)
    return {
        "Mean (ann.)": mean_a,
        "Vol (ann.)": vol_a,
        "Sharpe": mean_a / vol_a,
        "Skewness": float(r.skew()),
        "Worst month": float(r.min()),
        "Max drawdown": max_drawdown(r),
        "Months": int(len(r)),
    }


def compare(strats: pd.DataFrame, start=None, end=None) -> pd.DataFrame:
    """Side-by-side performance table of plain vs managed over a period."""
    s = strats.loc[start:end]
    return pd.DataFrame({
        "Plain momentum": performance(s["plain"]),
        "Vol-managed": performance(s["managed"]),
    })


# ---------------------------------------------------------------------------
# 5. Transaction costs of the scaling
# ---------------------------------------------------------------------------

def apply_scaling_costs(strats: pd.DataFrame, cost_per_dollar: float) -> pd.Series:
    """
    Managed returns after the cost of CHANGING the position size each month.

    A long-short momentum position with weight w holds $w long and $w short.
    Moving from w_{t-1} to w_t means trading 2 * |w_t - w_{t-1}| dollars of
    stock (both legs). Cost = that amount x cost per dollar traded
    (e.g. 0.001 = 10 basis points).

    Note: this is the EXTRA cost of volatility management. The underlying
    momentum strategy also has its own (large) trading costs from replacing
    winners and losers every month; those hit both strategies and are
    discussed as a limitation in the README.
    """
    turnover = 2 * strats["weight"].diff().abs().fillna(0)
    return strats["managed"] - turnover * cost_per_dollar


def breakeven_cost(strats: pd.DataFrame) -> float:
    """
    Cost per dollar traded at which the managed strategy's Sharpe ratio falls
    to the plain strategy's. Found by bisection: Sharpe falls steadily as the
    cost rises, so we can halve the search interval until it converges.
    """
    target = performance(strats["plain"])["Sharpe"]
    lo, hi = 0.0, 0.10   # search between 0 and 10% per dollar traded
    if performance(apply_scaling_costs(strats, hi))["Sharpe"] > target:
        return float("inf")
    for _ in range(60):
        mid = (lo + hi) / 2
        if performance(apply_scaling_costs(strats, mid))["Sharpe"] > target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2
