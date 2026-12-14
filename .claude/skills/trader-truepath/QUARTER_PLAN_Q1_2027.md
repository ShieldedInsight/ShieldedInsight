# TruePath: next-quarter strategy memo (Q1 2027) · v2, Dec 14 2026

Every number below comes from this project's backtests (15 years of NQ/ES 5-minute bars, 5 years of 1/3/15-minute,
costs included; logs in `research/RESULTS_15Y.md`), from Tradeify's official pricing page (read Dec 12 2026,
`prop_pack/FIRM_RULES_OFFICIAL.md`), or from the published papers named. Unknowns are marked as unknown.

## 1. Decision

| | |
|---|---|
| **Deploy** | MNQ three-leg book: Key-Level ORB v2.1 (ML filter + key-level size tilt) + NR4 ORB + overnight long |
| **Account** | **Tradeify Growth 150K**: $9,000 target, $5,000 EOD trailing drawdown, $3,750 daily loss limit, no evaluation consistency rule ($258 with the current code) |
| **Sizing (chosen by open search, not preset)** | ORB leg $900 risk, NR4 at half, overnight at half, risk halved while the cushion is under 50% of the drawdown |
| **Simulated outcome** | 2022-26 days: 69% pass / 11% fail, median 96 trading days. 2018-21 days: 52% / 34% |
| **Gate before money** | TradingView parity check, then 4 weeks of paper trading on TradingView live data |
| **Not deployable** | Everything SMC / order-block / sweep / AMD-POC based, mean reversion, intraday momentum, other-session ORBs |

## 2. What went wrong, and why (evidence)

| Failure | Evidence | Root cause |
|---|---|---|
| SMC sweeps, FVG / IFVG, grades, MSB, order blocks | 27,000 level touches per market: follow-through 49-51% at 1 ATR, same as random swing points; order blocks lose before costs | No information about direction in the pattern |
| AMD POC indicator (Dec 13) | After costs PF 0.15-0.98 on every market and timeframe; before costs MNQ 1-min limit entry +0.18R (PF 1.36, 154 trades) | 0.1% accumulation ranges make stops so small that costs swamp the edge; a 10% cost floor leaves almost no trades |
| 5-minute key-level scalps, ATR targets | Costs 0.2-1.0R per trade; ATR targets raise win rate and cut the big winners | Edge too small for the scale |
| Session ORBs (Asia, London, pre-market) | London PF ~1.0, Asia and pre-market negative | The ORB edge is specific to the New York open |
| Mean reversion, intraday momentum | Lost on both markets; matches failed published replications | No net edge at this frequency |
| Early optimism | 2.4 years of hourly data showed ORB PF 1.54; 15 years of 5-minute data show 1.09 (2018-21) / 1.20 (2022-26) | Short samples and coarse bars overstate edges |
| Engine and data errors | 31% of NQ SMC trades had stops inside printed prices (fixed); Yahoo gold/silver/copper daily bars corrupt; a daily-bar "stop at the open" cannot be resolved | Audit every engine with charts and exact-path checks before trusting results |
| Regime | Every strategy lost 2012-17 | The edges depend on the post-2018 market |
| Over-searching | 20+ families, ~300 strategy settings, plus sizing grids | More tests, more lucky winners (section 4) |
| Sizing as a fix | 270 state-based policies and 864 open configurations per plan: none beat fixed risk on the pass-vs-speed curve | The ceiling is set by the edge's Sharpe, not the sizing |

## 3. What went right, and why to keep it

1. **The New York opening-range breakout with the opening-candle side and the first-break rule.** Positive in 2018-21
   and 2022-26 on MNQ; without the first-break rule the same test lost 51%. Published ORB studies on Nasdaq instruments
   report post-2016 profits (Zarattini, Barbon & Aziz 2023), while pre-registered replications without a direction
   filter fail after costs; the side rule is the difference.
2. **The walk-forward ML filter (v2.0).** Logistic model, 20 features known at 10:00; 2022-26 PF 1.20 -> 1.54,
   max drawdown -$2.3K. Fit before the check period.
3. **Key-level size tilt** (x1.25 when the nearest prior-day / overnight / prior-week level is at least 1 range away,
   x0.75 otherwise): PF 1.28 -> 1.29 (2018-21) and 1.54 -> 1.59 (2022-26). Small but in both periods. Skipping the
   blocked days instead raised PF to 1.75 but halved the trades and lowered pass rates.
4. **Time-of-day diversification.** The overnight long (18:00 -> 09:30) has a daily correlation of 0.00 with the
   ORB legs; book Sharpe 1.55 -> 1.74 (2022-26). Documented effect: overnight index returns concentrate around the
   European open (Boyarchenko, Larsen & Whelan, RFS 2023); overnight returns exceed intraday (Lou, Polk & Skouras, JFE 2019).
5. **Prop-aware risk.** Halving near the floor cuts failures from ~45% to 11-14%.
6. **Process.** Choose on one period, check once on another; log every test; validate engines against exact paths.

## 4. Does the edge survive the search? (deflated Sharpe, Bailey & Lopez de Prado 2014)

| Book (daily P&L, 2018-26) | Annual Sharpe | P(true Sharpe > 0) after 100 / 300 / 1,000 trials |
|---|---|---|
| ORB v2.0 alone | 1.20 | 87% / 78% / 65% |
| v2.0 tilt + NR4 | 1.38 | 96% / 91% / 83% |
| + overnight (0.75) | 1.51 | 98% / 96% / 91% |

On 2018-21 alone the book drops to 37% at 300 trials: that period is weak, which is why the regime risk stays first.

## 5. Why 60% pass in under 30 days is not on the table

On every official Tradeify 150K/300K plan, every configuration with a median under 30 days passes only 45-53%. The
fix is a higher Sharpe (uncorrelated legs) or a wider drawdown per dollar of target. Growth 150K has the best ratio of
the plans read ($5,000 drawdown, no evaluation consistency), which is why it was chosen.

## 6. Quarter plan

| Weeks | Step | Pass criteria |
|---|---|---|
| 1-2 | TradingView parity: Deep Backtests of v2.1, NR4 (Prop Pack) and overnight on MNQ1! 5-min from 2018 | Trade count within 5%, PF within 0.10 of Python, per leg |
| 1-2 | Multi-market test (`TV_TEST_PROTOCOL.md`): MGC, MCL, ZN, M6E, MES on TradingView data | Pre-registered: PF >= 1.2 in 2018-21 and 2022-26, >= 100 trades each, correlation <= 0.30, book Sharpe rises, holds in a second variant |
| 3-6 | Paper trading on TradingView live data -> TradersPost paper / Tradovate sim | Every signal once, fills within 2 ticks, flat 09:30 / 15:55 / 16:55 |
| 7-13 | Growth 150K evaluations | Pause if live PF < 1.0 after 60 trades or drawdown beyond the simulation's worst 5%; monthly re-test |

Live sizing note: at 2026 volatility one MNQ on the overnight leg risks ~$514 (10-90%: $381-$730). Half weight on a
$900 base is $450, which would skip many nights; the overnight script's cap must be set to about $650 (1 MNQ), i.e.
weight ~0.7. Re-simulated Dec 14 (`research/growth_r4_output.txt`): 70% pass / 13% fail, median 89 days (2018-21:
50% / 40%), essentially the same as weight 0.5 (69% / 10%, 95 days).

## 7. Research track (one pre-registered test at a time, all counted)

| Priority | Test | Status |
|---|---|---|
| R1 | Uncorrelated markets via TradingView exports | Ready: Pine + analyser + protocol; waiting on exports |
| R2 | Meta-labeling (Lopez de Prado 2018) for the NR4 and overnight legs, same walk-forward as v2.0 | Can run on existing data |
| R3 | Pre-FOMC drift (Lucca & Moench, JF 2015) | Needs the FOMC date history 2012-2026 |
| R4 | Re-simulate the chosen book with the overnight leg at 1 MNQ | Done: 70% / 13%, 89 days |

## 8. Open items

1. Lucid 150K rules (site not readable here).
2. Tradeify details not on the pricing page: whether the drawdown locks at the start balance, how a daily-loss-limit
   breach is treated, payout split and winning-day rules (needed for expected funded payouts).
3. Number of Growth 150K evaluations to fund.
4. The TradingView exports (parity and multi-market).
