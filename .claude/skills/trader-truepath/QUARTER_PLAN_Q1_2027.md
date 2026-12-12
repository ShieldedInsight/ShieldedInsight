# TruePath: next-quarter strategy memo (Q1 2027)

Prepared Dec 12 2026. All numbers come from this project's own backtests (15 years of NQ/ES 5-minute bars, costs
included) or from the published papers named. Where something is unknown, it says so. Nothing here is a promise.

## 1. Bottom line

- **Deploy:** the MNQ three-leg book (Key-Level ORB v2.1 + NR4 ORB + overnight long), after a TradingView parity check
  and 4 weeks of paper trading. It is the only configuration that survives a multiple-testing correction.
- **Do not deploy:** anything built on SMC patterns, order blocks, structure breaks, mean reversion, intraday momentum,
  or other sessions' opening ranges. 15 years of data reject them.
- **Main risk:** a market like 2012-17, when every strategy we have lost. There is no hedge for that in the current book.
- **Main lever for more:** adding edges on markets that do not move with Nasdaq. That needs intraday data we do not have.

## 2. What went wrong, and why

| Failure | Evidence | Root cause |
|---|---|---|
| SMC sweeps, FVG/IFVG, grades | Level benchmark (27,000 touches per market): continuation 49-51% at 1 ATR, same as random swing points; sweep reversal no better than random | The patterns carry no information about direction; the eye remembers the winners |
| MSB + order blocks (LuxAlgo port) | Order-block entries lose before costs; MSB breakout PF ~1.0 before costs | Same as above |
| 5-minute key-level scalps | Costs are 0.2-1.0R per trade at a 1-ATR scale | A small edge cannot pay costs at a small scale |
| Session ORBs (Asia, London, pre-market) | London PF ~1.0, Asia / pre-market negative | The ORB edge is specific to the New York open |
| Mean reversion (gap fade, RSI(2)) and intraday momentum | Lost on both markets; consistent with published failed replications | No net edge after costs in index futures at this frequency |
| Early optimism | First ORB test (2.4 years of hourly Yahoo data) showed PF 1.54; on 15 years of 5-minute data it is 1.09 (2018-21) / 1.20 (2022-26) | Short samples and coarse bars overstate edges |
| Engine and data errors | 31% of NQ SMC trades had stops inside already-printed prices (fixed in v1.1); Yahoo silver/copper/early gold daily bars corrupt | Every new engine needs an audit with charts before results count |
| Regime | Every strategy lost 2012-17 | The edges depend on the post-2018 market |
| Over-searching | 20+ families, roughly 300 setting combinations | The more tests, the more lucky winners; see the deflated Sharpe section |

## 3. What went right, and why the data supports keeping it

1. **The opening-range breakout with the opening-candle side and the first-break rule.** Positive in 2018-21 and
   2022-26 on MNQ; without the first-break rule the same test lost 51%. Published ORB research on Nasdaq instruments
   reports profits after 2016 (Zarattini, Barbon & Aziz 2023), while pre-registered replications that drop the
   direction filter fail net of costs. Our side rule is what separates the two.
2. **ML filter (v2.0), walk-forward.** A logistic model of 20 features known at 10:00 lifted 2022-26 PF from 1.20 to
   1.54 and cut max drawdown to -$2.3K. It was fit before the check period, so it is not a backtest of itself.
3. **Volatility-aware sizing.** Displacement days get more risk; whole-contract sizing by range; capped stop on wide days.
4. **Diversification across time of day.** The overnight long has a daily correlation of 0.00 with the ORB legs.
   Adding it raised the book Sharpe from 1.55 to 1.74 (2022-26) and from 1.21 to 1.28 (2018-21). The effect is
   documented: overnight index returns are concentrated around the European open (Boyarchenko, Larsen & Whelan, RFS
   2023), and overnight returns exceed intraday ones (Lou, Polk & Skouras, JFE 2019).
5. **Prop-specific risk rules.** Halving risk near the trailing floor cut evaluation failures from ~44% to 12-14%
   at the cost of time.
6. **Process.** Choose on one period, check once on another, keep a results log, and validate engines against
   exact paths (the daily-bar method matched 5-minute results: NQ PF 1.22 vs 1.20).

## 4. Deflated Sharpe ratio: does the edge survive the search?

Bailey & Lopez de Prado (2014): the probability that the true Sharpe is above zero after N strategies were tried.
Daily P&L, skew and kurtosis included (`research/deflated_sharpe_output.txt`).

| Book | Annual Sharpe 2018-26 | N = 1 | N = 100 | N = 300 | N = 1,000 |
|---|---|---|---|---|---|
| ORB v2.0 alone | 1.20 | 100% | 87% | 78% | 65% |
| v2.0 tilt + NR4 | 1.38 | 100% | 96% | 91% | 83% |
| + overnight (0.75) | 1.51 | 100% | 98% | 96% | 91% |

At our search size (~300 trials) the three-leg book keeps a 96% probability of a real edge over 2018-26. Using
2018-21 alone it drops to 37%: that period is weak on its own, which is why a regime check stays in the plan.

## 5. The math of the prop target

With a Sharpe of ~1.5-1.7, a $3,000 target and a $2,000 trailing drawdown cannot give both 60%+ pass and a median
under 30 days: 270 state-based sizing policies all landed on the same curve (fast ~58% / 42%, robust 61-65% / 12-14%).
The only levers that move the curve are a higher Sharpe (more uncorrelated edges) or a wider drawdown relative to the
target (a 150K with ~$7.5K EOD drawdown passed 62% in a median 27 days).

## 6. The plan for the quarter

| Weeks | Step | Pass criteria |
|---|---|---|
| 1 | TradingView parity: Deep Backtest exports of the three scripts on MNQ1! 5-min from 2018 | Trade count within 5% and PF within 0.10 of Python, per leg |
| 2-5 | Paper trading, all three legs, TradersPost paper or Tradovate sim | Every signal executes once; fills within 2 ticks; flat 09:30 and 15:55 every day |
| 6-13 | Live evaluations (number and firms to be decided) | Kill switch: pause if live PF < 1.0 after 60 trades, or drawdown beyond the simulation's worst 5% |
| Monthly | Re-test on fresh data | Pause a leg if its per-trade result since 2018 turns negative over 60+ new trades |

Settings: FAST = ORB legs $600 each + overnight capped at $650 (1 MNQ); ROBUST = ORB legs $300 each, halve ON,
overnight off (1 MNQ overnight risks ~$514 at 2026 volatility, too large next to $300 legs).

## 7. Research track (one pre-registered test at a time, every test logged and counted)

| Priority | Hypothesis | Basis | Needs |
|---|---|---|---|
| R1 | ORB and overnight legs on markets that do not move with Nasdaq (ZN, GC, CL, 6E) | Diversification is the only lever that raises the book Sharpe; London/Asia ORBs showed ~0 correlation | 5+ years of clean intraday data (Databento, paid); not testable on free data |
| R2 | Pre-FOMC drift as a calendar leg (Lucca & Moench, JF 2015) | Published, different driver from the ORB | Full FOMC date history 2012-2026 (federalreserve.gov is outside this environment's network) |
| R3 | Meta-labeling (Lopez de Prado 2018) on the NR4 and overnight legs, same walk-forward method as v2.0 | The ML filter is the biggest single improvement we have | Existing data; ~1 week |
| R4 | Trials ledger and deflated Sharpe gate for every new leg | Section 4 | Existing data |

Acceptance gate for any new leg: PF >= 1.2 in 2018-21 and 2022-26 after stress costs, positive book contribution,
and a deflated Sharpe probability >= 90% with the updated trial count.

## 8. Open decisions (owner: the team)

1. Capital: how many evaluations, which firms and account sizes.
2. Risk profile per account: FAST or ROBUST.
3. Approval to buy intraday data for R1.
4. Each firm's current rules: daily loss limit, consistency, automation policy (third-party summaries used so far).
