# Momentum Crashes and Volatility-Managed Momentum (1927–2026)

**Question:** momentum (buying recent winners and short-selling recent losers) is one of the best-documented trading signals, but it occasionally crashes, losing more than half its value in weeks. When do these crashes happen, and can a simple risk rule avoid them?

**Short answer, from 99 years of US stock data:**

- Scaling the momentum position by the inverse of its recent volatility **roughly doubles the Sharpe ratio, from 0.45 to 0.87**. It also cuts the worst month from **−52.6% to −29.0%** and the maximum drawdown from **−78% to −43%**.
- **Why it works:** in the calmest fifth of months momentum earned 13.0% a year at 7.9% volatility. In the most volatile fifth it earned **−1.6% at 28.2% volatility**. High-volatility periods add risk but not reward, so holding less in them is close to a free improvement.
- **Out-of-sample:** on 2012–2026 data, after the period the original paper studied, both strategies are weaker, but the managed version still roughly doubles the Sharpe ratio (**0.21 → 0.40**). It survives realistic trading costs for the resizing, and different lookback windows.

![Cumulative returns](figures/1_cumulative_returns.png)

*The managed strategy is rescaled here to the same overall volatility as plain momentum. That doesn't change its Sharpe ratio, so the gap comes entirely from better timing of risk, not from extra leverage.*

---

## Data

Kenneth French's Data Library (free and public): the monthly and daily **momentum factor**, plus the market return and risk-free rate from the **Fama/French 3 factors**. Data run from 1926 (daily) and 1927 (monthly) to **September 2026**. The strategy sample starts in May 1927, once six months of daily data exist to estimate volatility, giving **1,193 months**.

The momentum factor is a long-short portfolio rebuilt every month. It buys stocks in the top 30% by return over the past 12 months (skipping the most recent month) and shorts the bottom 30%. Because it is self-financing, its return is already an excess return.

## Method

**Plain momentum:** hold the momentum factor every month at a constant size.

**Volatility-managed momentum** (Barroso & Santa-Clara, 2015):

1. At the end of each month, estimate momentum's volatility from its **last 126 daily returns** (about six months), using realised variance: the mean of squared daily returns, annualised.
2. Next month, hold **position = 12% ÷ forecast volatility**. Hold less when momentum has been volatile and more when it has been calm.

The forecast uses only data available *before* each month starts, so there is no look-ahead. The 12% target only sets the overall scale and does not affect the Sharpe ratio. The forecast is informative: its correlation with the volatility that actually follows is **0.69**.

---

## Results

### 1. Full-sample performance (May 1927 – Sep 2026)

| | Plain momentum | Volatility-managed |
|---|---|---|
| Mean return (annualised) | 7.4% | 15.2% |
| Volatility (annualised) | 16.3% | 17.4% |
| **Sharpe ratio** | **0.45** | **0.87** |
| Skewness | −3.01 | −0.42 |
| Worst month | −52.6% | −29.0% |
| Maximum drawdown | −78.4% | −42.6% |

The Sharpe ratio is the fair comparison. The managed strategy's higher mean return partly reflects its larger average position (1.55× plain). The sharp drop in **negative skewness** (−3.0 to −0.4) shows that most of the crash risk has been removed.

### 2. When does momentum crash?

![Crash states](figures/2_crash_states.png)

Following Daniel & Moskowitz (2016), each month is classified by whether the market fell over the previous 24 months (a "bear market") and whether the market rose that month. Momentum is profitable in three of the four states, and earns the most (+3.2% a month) when a bear market keeps falling. But when a **bear market rebounds**, it loses **2.6% a month on average**, and all ten of its worst months fall in that state. After a long decline, the "loser" stocks the strategy is short are the most beaten-down and riskiest, so they bounce back hardest when the market turns.

The month's market direction isn't known in advance, so this chart explains crashes rather than predicting them. What *can* be seen in advance is the high volatility that comes with these periods, and that's what the managed strategy uses.

**The five worst months for plain momentum:**

| Month | Plain | Managed | Position size |
|---|---|---|---|
| Aug 1932 | −52.6% | −22.1% | 0.42 |
| Jul 1932 | −45.6% | −20.6% | 0.45 |
| Apr 2009 | −34.4% | −10.2% | 0.30 |
| Sep 1939 | −31.4% | −29.0% | 0.92 |
| Jan 2001 | −25.4% | −20.6% | 0.81 |

The rule works when volatility builds up before a crash (1932, 2009). **It fails when a crash comes without warning.** In September 1939, the outbreak of World War II hit while momentum had been calm, so the position was almost full size.

### 3. Why does scaling work?

![Volatility buckets](figures/3_volatility_buckets.png)

| Volatility forecast | Mean (ann.) | Volatility (ann.) | Sharpe |
|---|---|---|---|
| 1 (calmest) | 13.0% | 7.9% | 1.64 |
| 2 | 11.5% | 8.7% | 1.33 |
| 3 | 7.4% | 10.6% | 0.71 |
| 4 | 6.5% | 16.5% | 0.39 |
| 5 (wildest) | −1.6% | 28.2% | −0.06 |

If risky periods paid proportionally more, scaling down would just give up return. Here, risk rises more than threefold across the groups while return *falls*. Cutting exposure when the forecast is high removes risk that wasn't paid for.

![Position size](figures/4_position_size.png)

The strategy de-levers in 1932, 2000–02, 2008–09 and 2020–21, and levers up in the calm decades in between. Its position ranges from **0.27× to 4.4×** that of plain momentum.

### 4. Out-of-sample: did it still work after the paper?

![Out-of-sample](figures/5_out_of_sample.png)

| Period | Sharpe plain | Sharpe managed | Max drawdown plain | Max drawdown managed |
|---|---|---|---|---|
| 1927–2011 (paper's sample) | 0.49 | 0.94 | −78.4% | −42.6% |
| **2012–2026 (out-of-sample)** | **0.21** | **0.40** | −25.4% | −18.6% |

This replication of the paper's period comes close to its published results. Since 2012, momentum itself has been much weaker, a common pattern after a strategy becomes widely known. The managed version still roughly doubles the Sharpe ratio and reduces both the worst month (−16.2% vs −9.7%) and the drawdown.

**A note of caution:** 15 years is short. The standard error of an annual Sharpe ratio is roughly √(1/years) ≈ 0.26 here, so the out-of-sample improvement is consistent with the long-run result but not statistically conclusive on its own.

### 5. Does it survive the cost of resizing?

Changing the position each month means trading. On average the resizing trades **0.26× capital per month**, counting both the long and short side.

| Cost per $ traded | 0 bps | 10 bps | 25 bps | 50 bps | 100 bps |
|---|---|---|---|---|---|
| Sharpe (managed) | 0.87 | 0.86 | 0.83 | 0.78 | 0.70 |

The managed strategy only falls back to plain momentum's Sharpe ratio at about **236 bps per dollar traded**, far above realistic costs for large US stocks. Resizing costs don't threaten the result.

### 6. Robustness

| Setting | Sharpe plain | Sharpe managed | Largest position |
|---|---|---|---|
| Lookback 1 month | 0.45 | 0.89 | 6.7× |
| Lookback 3 months | 0.45 | 0.90 | 5.5× |
| **Lookback 6 months (baseline)** | **0.45** | **0.87** | 4.4× |
| Lookback 12 months | 0.45 | 0.83 | 3.8× |
| Position capped at 2× | 0.45 | 0.83 | 2.0× |
| Position capped at 1.5× | 0.45 | 0.76 | 1.5× |

The result doesn't depend on a lucky choice of window. Capping leverage at a realistic 2× keeps most of the gain. Even a strict 1.5× cap leaves the Sharpe ratio about 70% higher than plain momentum's.

---

## Limitations

- **The momentum factor ignores its own trading costs.** Replacing winners and losers every month is expensive, especially on the short side and in small stocks. Those costs hit both strategies, but they would lower every Sharpe ratio reported here. Section 5 covers only the *extra* cost of resizing.
- **Leverage and shorting are assumed to be free and always available.** The baseline position reaches 4.4×. In practice, margin requirements and borrowing costs for shorts would bind, which is why the capped versions matter.
- **Sudden crashes aren't predicted.** Volatility scaling helps only when risk builds up first. September 1939 shows its blind spot. Daniel & Moskowitz (2016) propose also using the bear-market signal, which would be a natural next step.
- **US stocks only, and one signal.** The natural extensions are international markets and other factors such as value.
- **Short out-of-sample period.** See section 4.

---

## How to run

```bash
pip install -r requirements.txt
python run_analysis.py
```

This takes a few seconds and regenerates every figure in `figures/` and every table in `results/` from the raw files in `data/`.

| File | Contents |
|---|---|
| `momentum.py` | Data loading, volatility forecast, both strategies, statistics, cost model |
| `run_analysis.py` | All six experiments; saves figures and tables |
| `data/` | Raw CSVs from the Kenneth French Data Library (Sep 2026 release) |

## References

- Barroso, P. & Santa-Clara, P. (2015). *Momentum has its moments.* Journal of Financial Economics, 116(1), 111–120.
- Daniel, K. & Moskowitz, T. (2016). *Momentum crashes.* Journal of Financial Economics, 122(2), 221–247.
- Lo, A. (2002). *The statistics of Sharpe ratios.* Financial Analysts Journal, 58(4), 36–52.
- Data: Kenneth R. French Data Library, Tuck School of Business, Dartmouth.
