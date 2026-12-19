# 15-year check of the locked rules (Dec 1 2026) · `run15y.py` · output `run15y_output.txt`

Data: 1-minute NQ (Jun 2010 → Nov 24 2026) and ES (Dec 2011 → Jul 31 2026) from
TamaraKGreen/nq-futures-stats-research.
- Used as data only. No licence or named vendor in that repo, so it is for private research and is
  not copied into this repo.
- Bars built with `load15y.py`; the known ×100 week in Feb 2012 is corrected.
- Matches Yahoo on the 2024–26 overlap: median difference 0 pts, 97% of hourly closes within 0.1%.
- Raw front-month prices (roll gaps in the multi-day indicators).

Every rule was run exactly as locked, with no new tuning. The years before 2024 were never seen while
designing them. Micro costs; results per contract.

| Rule | MNQ: years with PF > 1 · pooled PF · t | MES | Verdict |
|---|---|---|---|
| **ORB (the bot)** · 5m | **9 of 16 · 1.17 · t 2.52 — every year 2018–2026 positive (1.04–1.55)**; 2011–2017 all negative | 4 of 15 · 0.91 · t −1.59 | **MNQ only**, and only in the post-2018 regime |
| VWAP reclaim / trap · 5m | **0 of 16** · 0.76 · t −4.41 | **0 of 15** · 0.70 · t −5.60 | **FAIL** |
| VWAP reclaim / trap · 1h | 4 of 16 · 0.87 | 3 of 15 · 0.83 | FAIL (2024–26 was the exception) |
| Supertrend short · 1h | 8 of 16 · 1.23 · t 1.60 (wins in sell-off years: 2018, 2022, 2025–26; loses 2012–15, 2017, 2019–20, 2023) | 3 of 15 · 0.86 | **FAIL** (regime bet, not an edge) |
| Overnight reversal long · 1h | 10 of 16 · 1.13 · t 1.53 (2022: −$35/trade) | 7 of 15 · 0.99 | **FAIL** the bar (weak, bear-market losses) |

What this means:
1. The Jul 2024 – Nov 2026 window flattered everything. Three of the four rules that looked best
   there lose over 15 years. Two years of hourly Yahoo data are not enough to find an edge.
2. The ORB on MNQ is the only rule with a long positive run: 2018–2026, nine straight years, both
   sides. On MES it loses in 11 of 15 years. The forward-test ACCOUNT (MES) is the weaker market; MNQ
   is the one to judge.
3. ORB 2011–2017 lost on NQ too. The edge may depend on the higher-volatility, more retail /
   algorithmic regime since 2018. A return to 2013–2017-style quiet markets would likely hurt it.

## Payout lab (Dec 2) · `payout_lab.py` · output `payout_lab_output.txt`

Goal tested: frequent Tradeify Select 50K payouts (5 winning days of $250+). 45 configurations × MNQ / MES.
- 7 families: ORB, IB breakout, 30-min momentum, prior-day H/L, gap, NR7, turn of month.
- Targets from 0.5R to 3R, $300–500 risk.
- Chosen on evaluations started 2011–2021.

- No configuration has an edge in-sample (2010–2021): the best PF is 1.07 (MNQ NR7 3R); every MES
  configuration is below 1.01.
- High win-rate shapes (0.5–0.75R targets, 55–65% win rate) lose on both markets (PF 0.4–0.9) and
  pass 0–11% of evaluations. Costs and the 1:2 payoff eat the win rate.
- The in-sample "$ per start" ranking comes from lucky paths, not edge. The out-of-sample check of
  the shortlist is inconsistent: MNQ NR7 1.5R $1,092 → $108; MNQ ORB 1R $766 → $2,917, driven by
  the 2022–25 regime.
- Verdict: none of these simple intraday rules gives frequent payouts on 15 years of data. The MNQ ORB
  (3R) is still the only rule with evidence: post-2018, payouts every ~20–40 trading days.
- Tries: 90 more configurations.

## 1:1–1:1.5 lab and order-flow lab (Dec 2) · `rr_lab.py`, `orderflow_lab.py`

- R:R lab (144 configs: ORB / confirmed retest / 3-shot reversal × stops × 1–1.5R × VIX filters, MNQ +
  MES, design 2010–2021): 6 of 72 MNQ and 0 of 72 MES configs have PF > 1. None is positive in 8+
  of 11 years. FAIL.
- Order-flow lab (34 configs on NQ aggressor delta, design 2020-01 → 2025-07-09, check → 2026-11-24):
  - Delta filters do not improve the ORB: agree PF 1.33 vs none 1.31.
  - Breakout-bar delta confirmation is weaker (≤ 1.12). Absorption fades lose (0.66–0.87).
  - In 2020–25 the plain ORB with a 1R / 1.5R target was as good as 3R (win 55% / 52%, PF 1.23 /
    1.27, 6 of 6 years positive).
  - In the CHECK period (Jul 2025 – Nov 2026) every shortlisted version was flat: PF 0.97–1.06,
    t ≈ 0.
- **Warning:** the ORB's edge has been about break-even for the last ~16 months. Go live small, and
  let the forward test and the 60-trade pause rule decide.

## Risk scaling (Dec 2) · `scale_sim.py`

5 Tradeify slots, $80 per evaluation, 15-year MNQ ORB trades. Policies fixed before running:

| Policy | Net 2018–26 | Net 2022–26 | 2-year MC median | Chance of a loss (2 yr) |
|---|---|---|---|---|
| P0 fixed $400 | **+$47,966** | +$21,882 | +$5,642 | 27% |
| P1 +$100 per $1K profit (cap $1K) | +$28,243 | **+$25,893** | **+$6,344** | 25% |
| P4 funded-only step | +$40,228 | +$14,404 | +$5,002 | 29% |
| P5 step + step-down | +$16,873 | +$14,538 | +$536 | 46% |
| P2 / P3 20–25% of room to the floor | −$1,600 / +$5,809 | −$880 / +$7,306 | −$400 | 63–69% |

- Scaling risk inside a prop account does not help: no policy beats fixed $400 in both periods.
- The trailing floor follows profit and payouts remove the cushion, so bigger size mostly gives back
  more.
- **Scale by adding accounts after payouts, not by risk per trade.**

## Order-flow lab 2 (Dec 2) · `orderflow_lab2.py` (14 configs, design → check)

- O1, ORB only when the 09:00–10:00 candle AND the overnight net delta (18:00 → 09:00) agree:

  | Target | Design: trades · win · PF · years + | Check: trades · win · PF |
  |---|---|---|
  | 3R | 491 · 52% · 1.36 · 6/6 | 128 · 54% · 1.16 |
  | 1.5R | 491 · 53% · 1.35 · 6/6 | 128 · **55%** · **1.20** (+$25/contract) |

  The plain ORB was 0.97–1.02 in the same check window. Promising, but only 128 check trades
  (t 0.8).
- O3, flow trend day: VWAP pullback when the 09:30–11:00 delta z ≥ 1.5. Design 127 trades, win 61% at
  1R, PF 1.53. Outside the shortlist, so not yet checked: forward-shadow candidate.
- O2 delta divergence fades and O4 band-exhaustion fades lose (PF 0.80–0.89).
- Late-day continuation is weak (1.09–1.18).

## Follow-up checks (Dec 2)

- O3 flow trend day (declared extra, checked once): z1.5 at 1R / 1.5R → check 28 trades, win 43% / 39%,
  PF 0.87 / 0.93. REJECTED.
- Candle proxy for order flow (+volume on up 1-minute bars, −volume on down; what Yahoo / TradingView
  can give): same sign as the true overnight delta on 75% of sessions (correlation 0.67).
  `of_proxy_check.py`
- O1 with the proxy (candle + overnight flow agree):
  - 1.5R: design 488 trades, win 53%, PF 1.34, t 2.6 → check 123 trades, win 57%, PF 1.18 (+$24 per
    contract)
  - 3R: check PF 1.18
- Now in the forward test as the `MNQ-OF` shadow ($400, 1.5R) and in bot v1.7 as the switch "Overnight
  order flow must agree", OFF by default.

## Corrected walk-forward kNN (Dec 4) · `knn_lab.py`

The user's TradingView "Machine Learning: Cosine Similarity & Euclidean + Lorentzian Distance" script,
rebuilt without its bugs:
- forward labels; a sliding window of recent bars as neighbours
- correct feature scaling; closest / most-similar neighbours
- a causal kernel trend; next-bar fills, 2-ATR stop, costs, flat 15:55

Standalone on MNQ, Dec 2021 – Nov 2026. 16 configs: 5m / 15m × cosine / Lorentzian × 4-bar / flip exit ×
trend filter on / off.

- All 16 lost in the design period (Dec 2021 – Dec 2024): PF 0.80–0.94. The best (15m Lorentzian,
  flip exit, filter on) made −$3.45 per trade on 1,497 trades. Positive months: 0–17 of 37.
- Before costs ($6.10 a round trip) the better configs are slightly positive (about +$2–3 per trade):
  a faint signal, much smaller than costs.
- No config qualified for the check period, which was not looked at. FAIL.

## ML predictability audit (Dec 4) · `ml_audit.py`

One row per day, 19 features known at 10:00. Walk-forward by year with a 5-day embargo; logistic / linear and
small gradient-boosted trees. Design = predictions 2012–2021, check = 2022–2026.

| Target | MNQ design → check | MES design → check | Verdict |
|---|---|---|---|
| T1 rest-of-day direction | AUC 0.511 / 0.502 → 0.533 / 0.524 | 0.509 / 0.498 → 0.528 / 0.498 | ≈ random; trade tests PF 0.87–1.17, inconsistent |
| T2 trend day | AUC 0.517 / 0.523 → 0.504 / 0.523 | 0.549 / 0.520 → 0.540 / 0.517 | weak |
| T3 range after 10:00 | R² +0.24 → +0.17 | R² +0.30 → +0.25 | **predictable** (volatility clusters) |
| T4 ORB trade wins (MNQ) | AUC 0.539 / 0.546 → **0.558** / 0.536 | — | **useful as a filter** (logistic) |

T4 filter, logistic: take the trade only if p ≥ the training win rate.

| Period | All trades | Kept | Skipped |
|---|---|---|---|
| Design | 1,651 · PF 0.90 · −$19,824 | **480 · PF 1.13 · +$6,444** | 1,171 · PF 0.82 · −$26,268 |
| Check | 875 · PF 1.20 · +$19,714 | **497 · PF 1.41 · +$21,116** | 378 · PF 0.97 · −$1,402 |

- The gradient-boosted version is better in design (kept PF 1.14) but not in the check (kept 1.20 =
  skipped 1.21).
- Top logistic weights (2010–2021 fit): close vs 20-day average −0.20, close position in the range
  +0.17, 09:30–10:00 move −0.16, VIX 5-day change −0.16, candle body +0.13, overnight flow +0.11.

## ML ORB filter and range targets (Dec 4) · `ml_orb.py`

Logistic ORB-win model on side-adjusted 10:00 features, keeping a fixed 60% of days (threshold = the 40th
percentile of the training predictions). Walk-forward by year. AUC: design 0.552, check 0.551 (stable).

| Stream ($400) | Design 2012–21 PF / net | Check 2022–26 PF / net · t | Tradeify per purchase: pass · paid · days to 1st payout · $ (2018–26 / 2022–26 / bootstrap) |
|---|---|---|---|
| A v1.8 | 0.89 / −$23.5K | 1.20 / +$20.3K · 2.31 | 41/29/109/$717 · 48/39/104/$1,029 · 51/40/118/$1,436 |
| B no half size | 0.90 / −$28.1K | 1.26 / +$30.4K · 2.86 | 44/32/83/$1,060 · 58/46/82/$1,356 · 50/39/86/$1,471 |
| C A + ML filter | **0.99 / −$1.6K** | **1.34 / +$20.5K · 2.92** | **74/59/236/$2,041 · 66/54/141/$1,448 · 63/54/170/$2,173** |
| **D B + ML filter** | **1.00 / +$0.3K** | **1.38 / +$25.7K · 3.17** | **61/47/143/$1,355 · 66/55/114/$1,409 · 63/53/138/$2,427** |
| E range target two-mode | 0.87 | 1.19 | worse |
| F range target scaled | 0.86 | 1.19 | worse |

- Keep-share sensitivity (on A): 50% → PF 1.00 / 1.34; 70% → 0.95 / 1.29. A plateau.
- The filter turns the losing 2012–21 regime into break-even and raises 2022–26 PF to 1.34–1.38.
- Evaluation pass odds rise from about 41–51% to 61–74%, and payout odds from about 29–40% to 47–59%.
- The first payout comes later (fewer trades), except D in 2022–26 (114 days vs 104).
- Range-predicted targets: REJECTED (worse in both periods).
- Deployable coefficients (fit on all data): see the end of `ml_orb_output.txt`.

## v1.9 trade review and exit / stop variants (Dec 4) · `exit_lab.py`

The user's TradingView export of ML v1.9 (MNQ1! 5m, Jan 23 – Dec 4 2026, wide days set to 3×): 98 trades,
win 53%, PF 1.31, +$4,136, max drawdown −$3,014 (more than a $2,000 trailing drawdown allows).
- 37 of 46 losers never had more than $200 open profit (failed breakouts).
- 62 trades closed at 15:55; only 3 reached the target.
- Winners closed at 15:55 kept $288 of an average $469 peak.
- The engine replay of 2026 matched it: 93 trades, PF 1.28, +$3,504.

Variants on the same ML-kept days (choose 2012–21 / check 2022–26 / 2026 / Tradeify per purchase):
- **V1, wide days 1.5× (the v1.9 default), beats the exported 3×** in every view: 2022–26 PF 1.35 vs 1.33,
  2026 PF 1.41 vs 1.28; per purchase pass 59–62% vs 51–60%, $1,128–2,338 vs $1,007–2,242.
- V7, one stop size for every day (1 contract, stop = what $400 allows, 1.5×):
  - best in the bad regime: 2012–21 PF 1.11, max drawdown −$2,142 vs −$11,463
  - 2026 drawdown −$1,877
  - highest pass and payout odds: 62–71% pass, 45–62% paid
  - but slower (first payout about 214–263 days) and less $ in history ($862–1,236)
- Rejected: breakeven after +1R (mixed), trail 1R (worse 2012–21), 12:30 time stop (worse 2022–26),
  2R targets (worse).

## Payout cadence (Dec 5) · `payout_cadence.py`

ML v1.9 (wide 1.5×), Tradeify Select 50K, $80 evaluations, copy-traded slots staggered 10 days:
- One funded account pays about every 9–12 trading days on the **Daily** policy (profit above a $2,100 buffer,
  cap $1,250), vs about every 26–28 on **Flex** (5 winning days). Net a year is similar: Daily is 5–15% lower.
- Portfolio, 2018–26: 1.5–7.7 payouts a month for 5–20 slots, but only 13–16% of 2-week windows contain a
  payout (2022–26: 18–27%).
- Copy-traded accounts win and lose together, so payouts cluster in good stretches and dry up in bad ones.
  More slots of the same strategy raise the amount but not the regularity.

## Small, consistent wins (Dec 5) · `small_wins.py`

ML v1.9 days, target as a multiple of the stop on every day, $400 or $600 risk, per $80 Tradeify purchase:
- Smaller targets raise the win rate (0.5R: 67%) but cut the profit per day (2022–26: $5.5/day at 0.5R vs
  $16.8/day at 1.5R). Passing gets SLOWER (0.5R: 149–225 trading days) and rarer (30–43%).
- The fastest pass is $600 at 1.5R: 54–58 trading days, first payout 75–87 days. But only 40–48% pass and
  23–34% get paid, vs 58–62% / 50–53% at $400.
- Time to pass is set by profit per day, not win rate. This edge (~$17–19/day per account) cannot pass a
  $3,000 evaluation in weeks.

## High-confluence selection (Dec 5) · `confluence_lab.py`

Top-ML-score days, $400 / $800, tiered:
- **Top 40% at $400**: 2022–26 win 57%, +$67/trade, PF 1.60 (2012–21 PF 1.11). Per purchase: 77–87% pass,
  69–87% paid, $2,984–3,890, but slower (first payout 186–203 trading days).
- Top 20%: win 63%, PF 1.96 in 2022–26, but too few trades (slow).
- $800 variants pass fastest (53–62 days) but with lower odds.
- Deployable score thresholds (fit on all data): top 60% 0.4327 · 40% 0.4750 · 30% 0.4957 · 20% 0.5169.

## Adaptive day types (Dec 5) · `adaptive_lab.py`

Displacement days (top third of |opening-hour body| / ATR) vs compressed days (bottom third of range / ATR with
ATR below its 60-day median), walk-forward thresholds:
- Continuation on displacement days with v1.9 exits (CONT-a): 2022–26 PF 1.47, +$50 per traded day; 2012–21
  PF 1.02. Holding to the close (1.41) or trailing (1.43) is not better than 3R / 1.5×.
- **Range scalps on compressed days FAIL badly**: PF 0.08–0.21, win 18–27%, in both periods. Compressed openings
  tend to EXPAND: the plain breakout on those days made PF 1.45 in 2022–26. Fading them is the wrong side.
- Adaptive books with scalps lose; skipping compressed days from v1.9 is mixed.

## ML score + displacement sizing (Dec 5) · `combo_lab.py`

v1.9 rules; displacement = |opening-hour body| / ATR in the top third (walk-forward). 2022–26 check and per $80
Tradeify purchase (pass % · days to pass · paid % · days to 1st payout · $, three views):

| Variant | 2022–26 win · $/tr · PF | Pass | Days to pass | Paid | Days to 1st payout | $ per purchase |
|---|---|---|---|---|---|---|
| top 60% $400 (v1.9 now) | 53% · $42 · 1.35 | 59–63% | 99–125 | 48–52% | 127–169 | $1,128–2,362 |
| top 40% $400 | 57% · $67 · 1.60 | 77–87% | 124–141 | 69–87% | 186–203 | $2,984–3,890 |
| **top 40% + $600 on displacement days** | 57% · $72 · 1.54 | 68–72% | 97–108 | 58–66% | 144–158 | **$2,923–3,479** |
| **top 40% + $800 on displacement days** | 57% · $95 · 1.59 | 58–63% | **57–75** | 49–50% | **100–113** | $1,551–3,072 |
| top 40% displacement only $400 | **60%** · $72 · **1.72** | 85–87% | 215–221 | 77–82% | 292–353 | $1,231–1,890 |

- 2012–21 (choose): all PF 1.11–1.22; displacement-only best (1.22); among the sized variants, $800 is best
  (1.15).
- The sized top-40% variants beat today's v1.9 on odds and $ per purchase at similar or faster speed.

## ORB-J Replica (Dec 6) · `orbj_lab.py` · Pine `orbj/TruePath_ORBJ_Replica_v1.3.pine`

The user's v1.2 export (MES1! 5m, Aug 25 – Dec 4 2026): 154 "trades" (partials) = 41 positions.
- Win 56% (not 72.7%), PF 1.92, +$15,773. The top 5 positions made 118% of the net; the best day was 48%.
- Losses up to −$2,151 (10 MES). Drawdown −$3,994.
- Settings: Custom Range OFF, so the range was 18:00–18:30 Globex. "On order fill" on.
- Anomalies: 5 positions on one day, a 20-contract position, partial "TP" exits at a loss.
- 13 of 18 losing positions banked a partial and then hit the full stop (−$10,550 on the rest).

15-year test of the core rules (ES 5m 2011–2026, $375 risk, costs $1.55 + 2 ticks per side, 16 configurations:
cash / overnight range × 50%-close / 100%-touch targets × stop 0.5 / 1.0 × free trade off / on):
- **No configuration made money.**
  - Cash-open range: PF 0.49–0.59 in 2012–21, 0.80–0.95 in 2022–26.
  - Overnight range: PF 0.27–0.65.
- Before costs, the cash-open versions are about break-even (PF 0.94–1.16). Commissions and slippage on the many
  partial exits take the rest.
- Free trade (breakeven at +1 range) did not help: PF −0.01 to −0.05.
- FAIL. v1.3 was built with the fixes and guards for research / paper use only.

## H1 / H4 from the insider & institutional research report (Dec 7) · `h1h4_lab.py` → `h1h4_lab_output.txt`

Pre-registered: in-sample 2010-18, out-of-sample 2019-26, one cell chosen on in-sample, filter criteria relative to the
unfiltered MNQ ORB (OOS PF +0.10 with no worse drawdown, no worse in any sub-period, plateau, ≥100 OOS trades).
- **H1 VIX/VIX3M regime filter: FAIL.** The in-sample choice (skip when prior-day ratio < 0.90) gave OOS PF 1.30 vs 1.24 (+0.06,
  short of +0.10). It cut net profit by $11.7K per contract in 2019-26 and had a worse drawdown. In-sample, no cell had t above 0.1.
  Ratio quintiles were not monotonic in-sample (Q4 best, Q5 worst). Out-of-sample, Q5 (highest ratio) was best ($35.5 a trade),
  which is after-the-fact only.
- **H4 turn of the month: dropped at the diagnostic.** The in-sample cash-session premium on days -1..+3 was negative on ES (-3.7bp)
  and about zero on NQ (+0.5bp); the old premium was overnight. Out-of-sample it flipped into the cash session (+7-8bp, t 1.3-1.4),
  which is not significant and was not pre-registered. The dash-for-cash mirror (skip longs on days -5..-3) failed: ΔPF +0.01 OOS.
- No change to the bot.

## H2 last-30-minute momentum, gamma-conditioned (Dec 7) · `h2_lab.py` → `h2_lab_output.txt`
Pre-registered, 12 cells per market, in-sample 2010-18 / out-of-sample 2019-26, absolute pass bars from the report.
- **MNQ stand-alone: FAIL.** The in-sample pick (|09:30→15:30 return| ≥ 1%, prior VIX/VIX3M ≥ 0.95, enter 15:30, exit 16:00):
  in-sample PF 1.58 (t 1.63, 133 trades) → out-of-sample PF 0.89, −$1,177 per contract. The every-day version loses
  (PF 0.66 in-sample); before costs it makes about +$1.3 a trade, and the $4.10 round trip takes all of it.
- **MES stand-alone: FAIL.** Same pick: in-sample PF 1.76 (66 trades) → out-of-sample PF 0.95. Only 2018 was a big year.
- **ORB link: FAIL.** Holding an ORB still open at 15:30 to 16:00 when the signal agrees changed out-of-sample PF by −0.01
  (no disagreeing case occurred).
- Agrees with Mesfin (MNQ) and Paz (SPY out-of-sample): no intraday momentum edge after costs. No change to the bot.

## LuxAlgo Smart Money Concepts (Dec 10) · `smc_lab.py` → `smc_lab_output.txt` · Pine `TruePath_SMC_ORB_v1.0.pine`
The structure logic was ported bar for bar (legs 50 / 5, BOS / CHoCH on close, internal order blocks with ATR(200) parsing).
- **S1 order-block trades: FAIL on MNQ and MES.** Retest entries at the order block lose even before costs (PF 0.85-0.95,
  2,000+ trades in-sample). Market entries on the break are break-even before costs (PF 0.99-1.08), and costs make every
  cell lose in-sample (PF 0.65-0.83).
  - MNQ's in-sample pick (market entry, swing filter, 3R) made PF 1.07 in 2019-26.
  - MES's pick made PF 0.93 in 2019-26.
- **S2 SMC bias as an ORB filter: FAIL on the pre-registered rules, but the best filter result so far.**
  - "Swing + internal bias agree at 09:55": 2010-18 PF 1.04 vs 0.96.
  - 2019-26 PF 1.49 vs 1.24, net +$32.0K vs +$30.0K, max drawdown $3.3K vs $5.4K.
  - It fails because 2019-22 was $4.6K worse than the unfiltered ORB and the in-sample t was 0.45.
  - Forward-test candidate only. The Pine version is for paper use.

## TruePath SMC Day v1.0 (Dec 11): sweep + FVG / IFVG, 5 years · `smc_day/smc_day.py` → `smc_day/smc_day_output.txt`
- **Grid:** 96 cells (MNQ / MES × 1 / 3 / 5 / 15 min × FVG / IFVG × CHoCH off / on × 1 / 2 / 3R).
- **Split:** in-sample Dec 2021-2024, out-of-sample 2025-26.
- **Selection:** the highest in-sample PF with at least 50 trades. **Nothing passed.**
- **MNQ pick (15-min FVG 2R):**
  - In-sample PF 1.28 (t 0.91, 80 trades); out-of-sample PF 1.69, but only 31 trades.
  - 2023 lost money.
  - Same settings on MES: out-of-sample PF below 1.
  - Random entries matched 93% of the time, short of the 95% bar.
- **MES pick (3-min IFVG 3R):**
  - In-sample PF 1.22 (t 0.96); out-of-sample PF 1.31 (85 trades).
  - 2024 lost money.
  - It beat 100% of random-entry runs.
  - Tradeify 50K Monte Carlo at $400: 32% pass / 67% fail.
- **Robustness by family:**

  | Family (CHoCH off) | In-sample cells PF > 1 | Out-of-sample cells PF > 1 |
  |---|---|---|
  | MES IFVG | 6 / 12 | 9 / 12 (the only consistent pattern) |
  | MNQ IFVG | 5 / 12 | 0 / 12 |
  | MNQ FVG | 4 / 12 | 3 / 12 |
  | MES FVG | 2 / 12 | 2 / 12 |

- **CHoCH filter:** leaves 1-32 trades in-sample, too few to judge.
- **Verdict:** FAIL. MES IFVG is the one family worth watching on paper.

## TruePath SMC Day v1.1 / v1.2 (Dec 11) · logic fixes from the chart audit, then in-sample feature filters
- **Chart audit (25 charts).** In v1.0, 31% of NQ FVG trades and 13% of ES IFVG trades already had price beyond the stop
  before the fill (the sweep had failed). Some stops also sat off the tick grid.
- **v1.1 fixes:**
  - a new extreme beyond the sweep before the order arms cancels the setup;
  - stops are rounded to the tick;
  - the position is flattened at the open of the first bar that ends after 15:55.
  - All flagged errors are now 0.
  - The proposed rules "max stop 1.5 ATR" (it cut about 75% of trades; the median stop is about 2 ATR) and "rejection-half
    reclaim" (no gain) are now inputs, off by default.
  - **v1.1 grid: FAIL.**
    - MNQ pick (15-min FVG 2R): OOS PF 2.26 on 20 trades.
    - MES pick (3-min IFVG 3R): OOS PF 1.10.
- **Feature study, in-sample 2022-24 only** (449 clean trades, `smc_day/features_is_output.txt`):
  - Entries before 10:00: -0.37 R a trade.
  - Overnight levels: -0.26 R. Prior-week levels: -0.67 R.
  - Opening-range levels and entries 10:00-11:30: about 0 R.
  - VWAP side, SMC bias, gap size, stop size and rejection strength: nothing consistent.
- **v1.2 (pre-registered: fills from 10:00, overnight and prior-week levels skipped): FAIL.**
  - MNQ got worse: OOS PF 0.55.
  - MES 5-min IFVG improved across every R:

    | Target | In-sample PF | OOS PF |
    |---|---|---|
    | 1R | 1.74 | 1.13 |
    | 2R | 1.65 | 1.48 |
    | 3R | 1.61 | 1.74 |

    - It beat 100% of random-entry runs.
    - But it fails on only 32-35 OOS trades, in-sample t 2.1, 2025 -$23, and it does not hold on MNQ.
  - Conclusion: MES 5-min IFVG with the v1.2 filters is the only candidate; paper-watch only. MNQ: no edge.

## TruePath SMC v2.0 (Dec 11): Asia + London + NY sessions, A+..F grade (score only), targets T1/T2/T3, 150K sizing
`smc_day/smc_v2.py` → `smc_v2_output.txt` (ES / NQ, 5 years, 5-min) and `smc_v2_yahoo_output.txt` (RTY / GC / CL, Yahoo,
last 10 weeks only).
- **Verdict: FAIL on both markets.**
- **ES (MES):**
  - The pick from 2022-24 was IFVG 1R: in-sample PF 1.12 (avg -0.06 R, t -0.85); 2025-26 PF 1.38. 2023 was negative.
  - IFVG T2 / T3 were strong in 2025-26 (PF 1.99 / 2.26) but negative in 2022-24.
  - Sized result: P&L about -$800 over 5 years at any risk, Sharpe about 0. 2025-26 alone: Sharpe about 1.0.
- **NQ (MNQ):** every cell negative. 5-year P&L -$28K to -$66K, Sharpe about -1.0, Tradeify 150K fail rate 85-92%.
- **Grades:**
  - A+ was only 4-5 trades per market, all losers. Grades do not rise from F to A+.
  - The grade does not sort trades, so it adds nothing yet.
  - Single criteria on ES, measured over all years (so in-sample-contaminated):
    - Tier-1 level: +0.13 R vs -0.11 R.
    - Prime time: +0.07 R vs -0.16 R.
    - Clean sweep and room-to-target pointed the wrong way.
- **Sessions:** ES New York +0.10 R, London -0.26 R, Asia -0.54 R (3 trades). NQ: all sessions negative.
- **ATR regime (ES):** normal days -0.19 R, wide days +0.10 R, very wide days +0.11 R. The wider stops the 150K allows did not
  hurt.
- **RTY / GC / CL:** only 5-10 trades each in 10 weeks. The logic runs on these markets; the edge cannot be judged.

## SMC v2.0: blocked trades and grade criteria re-test (Dec 11) · `smc_day/missed_and_grades.py` → `missed_and_grades_output.txt`
- **Blocked trades.** Each sweep / break rule was relaxed one at a time, and only the extra trades it adds were measured.
  - **Rules confirmed (the extra trades lose):**
    - deeper sweeps (1-1.5 or 1-2 ATR): ES -0.12 to -0.35 R; NQ mostly negative in 2025-26;
    - the 05:00-09:30 window: ES about -0.1 R, NQ inconsistent;
    - re-sweeping the same level: inconsistent.
  - **Small consistent pockets:**
    - **slower reclaim (4-6 bars), IFVG 2R:** ES +0.14 / +0.04 R, NQ +0.14 / +0.15 R. About 3-4 trades a year per market.
    - **NQ sweep-then-break re-anchored (stop beyond the new extreme), IFVG 2R:** +0.27 R (41 trades) / +0.24 R (16 trades).
      ES: -0.1 R.
- **Grade criteria (pass vs fail, both periods).**
  - **Consistent on ES:** Tier-1 level (+0.18 vs -0.28 R; -0.03 vs -0.08 R) and wide ATR ≥ 1.5× (+0.07 vs -0.34 R; -0.01 vs
    -0.10 R).
  - **Not consistent anywhere:** clean sweep, displacement, room, discount.
  - **NQ:** no criterion is consistent.
  - **3-tier ES grade (A = Tier-1 level + wide ATR; B = one of the two; C = neither), FVG + IFVG at 2R:**

    | Grade | 2022-24 | 2025-26 |
    |---|---|---|
    | A | +0.21 R, PF 1.61, 114 trades | +0.07 R, PF 1.30, 56 trades |
    | B | -0.10 R | -0.21 R |
    | C | -0.44 R | -0.01 R |

  - The criteria were chosen after looking at both periods, so only forward data can confirm this.

## SMC v2: new entries (Dec 11) · `smc_day/study_reclaim.py` → `study_reclaim_output.txt` · charts `smc_day/charts/new_entries/`
The entry definitions were fixed before running. 5-min, 2022-24 | 2025-26, per contract.
- **Continuation** (gap never retested, then a close beyond the high / low since the gap; stop beyond the gap):
  - **ES 2R:** PF 1.34 | 1.49 (stress 1.42), 90 | 44 trades.
  - **ES grade A:** +0.31 R, PF 2.40 (35 trades) | +0.23 R, PF 1.87 (20 trades).
  - **NQ:** PF 0.88 | 1.66, so not consistent.
- **FVG / IFVG break & reclaim:** rare (30-40 trades in 3 years) and mostly negative on both markets. ES grade-A samples are
  too small (6-16 trades). Not used.
- **ES IFVG grade A (2R) for comparison:** +0.27 R, PF 1.95 (62 trades) | +0.32 R, PF 1.96 (30 trades).
- **ES candidate (forward test, not yet proven):** grade A (Tier-1 level and ATR ≥ 1.5× its 20-day median), IFVG or
  continuation entries, 2R.

## SMC v2 critical diagnosis (Dec 11) · `smc_day/diagnose.py` → `diagnose_output.txt` (5-min, 2022-26, descriptive)
1. **The sweep itself has no reversal edge.**
   - 12 bars after the reclaim close, price has moved slightly in the breakout direction: ES -0.06 ATR, NQ -0.12 ATR (random:
     about 0).
   - The sweep extreme is taken out within 12 bars 70% of the time.
   - By session: New York is worst (ES -0.14, NQ -0.24 ATR). ES Asia is the exception (+0.58 ATR, 81 sweeps); London is
     about +0.05 to +0.08.
2. **The losses come from the wrong side of trend days.**

   | Trade on a trend day (RTH move ≥ 8 ATR) | ES | NQ |
   |---|---|---|
   | Against the trend | -0.68 R (13% wins) | -0.89 R (4% wins) |
   | With the trend | +1.04 R | +0.83 R |

   - Normal days: -0.11 / -0.19 R.
3. **Exits.**
   - 25% / 20% of stopped trades were first up 1R.
   - 30% / 26% of stopped trades reached the target later the same day.
   - Median maximum favourable move: 1.06 / 0.82 R. Only 29% / 22% of trades ever reach 2R.
4. **Costs (ES).**
   - Median cost is 10% of risk; London and Asia trades about 18-20%.
   - Trades where cost is over 10% of risk: -0.15 R, against +0.06 R for the rest.

## SMC revisions, test 1 of 5 (Dec 12): failed-sweep breakout in New York · `smc_day/rev1_failed_sweep.py` → `rev1_output.txt`
Pre-registered:
- **Trigger:** a reclaimed sweep whose extreme is then closed through within 12 bars.
- **Trade:** enter with the break, stop beyond the reclaim candle, 2R, 1 NY trade a day.
- **Judged on:** ES / NQ 5-min 2012-21 (never used by SMC tests) and 2022-26.

**Result: FAIL.**

| | ES 2012-21 | ES 2022-26 | NQ 2012-21 | NQ 2022-26 |
|---|---|---|---|---|
| Revision 1, PF | 0.68 (1,345 trades) | 1.00 | 0.88 | 1.01 |
| Revision 1, years profitable | 0 of 10 | | 2 of 10 | |
| Current reversal setups, NY, PF | 0.83 | 1.17 | 0.89 | 0.76 |

- The small continuation drift seen in the 2022-26 diagnosis does not survive the stop and costs.
- **Key finding:** the current reversal setups also lose on the clean 2012-21 data. The 2022-26 ES gains do not generalize.
- Revision 1 is not carried forward.
- **Test 1 re-run with trigger windows n = 1..25 bars** (`smc_day/rev1_nbars.py` → `rev1_nbars_output.txt`): 0 of 25 windows
  pass on either market.
  - ES: PF 0.54-0.69 in 2012-21 and 0.94-1.05 in 2022-26.
  - NQ: PF 0.81-0.90 in 2012-21 and 0.86-1.02 in 2022-26.
  - The results are flat across n, so the trigger timing is not the problem: the breakout has no edge.

## Anatomy of New York sweeps (Dec 12) · `smc_day/ny_sweep_anatomy.py` → `ny_sweep_anatomy_output.txt` (ES 5,250 / NQ 6,185 sweeps, 2012-26)
- **The sweep carries almost no information.**
  - The reclaim close sits a median 0.86 ATR from the sweep extreme, less than one normal 5-min bar range.
  - The extreme is taken out within 2 h in 76-78% of sweeps, against 75% for a random NY bar at the same distance.
  - The "70% of sweeps fail" figure was normal noise, not continuation.
- **Which way price moves first:**
  - A +1 ATR reversal comes before the extreme is taken out in 45-46% of sweeps (random: 43-44%).
  - Both a 1-ATR reversal and a 1-ATR breakout happen within 2 h in about 50% (random: 47-48%).
  - The median 2-hour move is the same both ways: about 2.1-2.3 ATR.
- **Why every version loses:** the stop sits inside normal noise and the direction is close to a coin flip, so both the
  reversal and the breakout trades lose to the stop plus costs.
- The "after take-out: comes back first 80%" figure is inflated: the take-out bar's own range usually crosses the level.

## After the sweep: level-to-level and the "magnet" test (Dec 12) · `level_to_level.py`, `magnet.py` (ES / NQ 5-min, NY, 2012-26)
- **Which fresh level does price reach first: the nearest reversal-side level or the nearest breakout-side level?**
  - The reversal level is reached first 46.6% (ES) / 44.4% (NQ) of the time. A random walk at the same distances gives
    45.3% / 43.1%, so the edge is only +1.3 points. 2022-26 alone: +0.2 / 0.0.
  - The median distance to the next level is about 3.5-4.3 ATR. Both levels lie within 2 ATR in only 29-50 sweeps.
  - Slightly better than random: sweeps of overnight (+3.4 / +3.0 points), prior-day (+5.6 / +10.1, about 70-90 decided
    sweeps) and opening-range (+2.4 / +1.4) levels, and the 09:30-10:30 window (+2.5 / +2.1).
  - Worse than random: London and Asia levels, and the afternoon.
- **Magnet test: once price is X ATR from the swept level, does it come back to the level before moving another X ATR
  away?** A random walk says 50%; random NY price points give 48-53%.

  | Distance X | ES swept level | NQ swept level |
  |---|---|---|
  | 0.5 ATR | 39.7% | 37.4% |
  | 1.0 ATR | 48.9% | 47.1% |
  | 1.5 ATR | 49.0% | 47.5% |

  - At 0.5 ATR the swept level comes back first 12 points less often than random, about the same in 2012-21 and 2022-26.
  - So the swept level repels price: once price leaves by 0.5 ATR it tends to keep going.
  - The size and costs of a 0.5-ATR trade still have to be tested.
- Charts: `smc_day/charts/after_sweep/`.

## Level-interaction benchmark (Dec 12) · `smc_day/level_benchmark.py` → `level_benchmark_output.txt`
Every first touch of a fresh key level (PD, ON, AS, LO, OR, PW), 5-min, all sessions, 2012-2026: ES 27,053 touches, NQ
27,689. Control: about 26K touches of random minor swing highs / lows.
- **What price does within 12 bars:**

  | Interaction | ES key levels | ES control | NQ key levels | NQ control |
  |---|---|---|---|---|
  | Sweep & reverse | 41.7% | 40.7% | 48.5% | 49.1% |
  | Touch & reject | 23.6% | 31.3% | 8.8% | 14.3% |
  | Clean breakout | 17.3% | 13.6% | 22.3% | 18.7% |
  | Break-retest-go | 9.4% | 8.5% | 10.6% | 10.3% |
  | Failed breakout | 4.8% | 3.6% | 5.8% | 5.1% |
  | Chop | 3.3% | 2.3% | 4.0% | 2.6% |

  - Key levels behave almost the same as random swing points. They get slightly more clean breakouts (+3-4 points) and
    fewer touch-and-rejects.
- **What happens next** (from each real-time trigger: +1 ATR the implied way before -1 ATR; random = 50%):
  - Every trigger is 47-51% on both markets and in both periods. The controls are the same.
  - The only consistent tilt: a first close beyond a prior-day level continues 53% (ES, 1,652) / 55% (NQ, 2,053). Prior
    week: 55% / 52%. Overnight: 53% / 52%.
- **Costs:** a 1-ATR move on 5-min bars is small, so micro costs are 0.2-1.0 R per trade. No 5-min, ATR-sized level trade
  covers its costs.
- **Conclusion:** the key levels carry no reliable short-term reversal or continuation edge at the 5-min ATR scale. The one
  lead is continuation after a close beyond the prior-day / prior-week / overnight level, which needs a larger timeframe to
  cover costs.

## New SMC engine: LuxAlgo "Market Structure Break & OB Probability Toolkit" (Dec 12) · `smc_day/msb_engine.py` → `msb_engine_output.txt`, `msb_engine_gross_output.txt`
The indicator was ported bar for bar:
- 7-bar pivots;
- MSB = a close through the last pivot with momentum z > 0.5;
- order block = the last opposite-colour candle within 10 bars;
- quality score = |z| × 20 + volume percentile × 0.5; HPZ = score > 80.

Strategies (5-min, sessions and limits as SMC v2, 2R):
- **S1:** market entry on the MSB, stop beyond the OB.
- **S2:** limit at the OB's near edge for 24 bars.

| | ES 2012-21 | ES 2022-26 | NQ 2012-21 | NQ 2022-26 |
|---|---|---|---|---|
| S1 MSB momentum, PF | 0.66 | 0.78 | 0.81 | 0.85 |
| S1 before costs, PF | 1.00 | 0.96 | 1.05 | 0.91 |
| S2 OB retest, PF | 0.35 | 0.58 | 0.50 | 0.69 |
| S2 before costs, PF | 0.80 | 0.88 | 0.87 | 0.82 |

- **Verdict: FAIL.** Every year is negative.
- HPZ order blocks are only slightly less bad than normal ones (e.g. ES S1 PF 0.69 vs 0.62).
- New York is the least bad session.
- S1 has no edge even before costs. S2 loses even before costs: order blocks get traded through more often than they hold.

## Prior-day 50% zone benchmark (Dec 12) · `smc_day/pd50_benchmark.py` → `pd50_benchmark_output.txt`
Zone = midpoint of the prior day's range, height 10% of the range. Tested on the CME full-session day and the RTH variant,
ES / NQ 5-min, about 3,650 days 2012-26. Moves are measured in max(ATR, zone height). Control: the same zone placed at a random
15-40% or 60-85% of the prior-day range.
- **How often it is touched:** 54-57% of days (control 49-52%). Price opens inside the zone on 15-18% of days.
- **What price does at the first touch:**

  | | PD 50% | Control |
  |---|---|---|
  | Bounces (≥ 0.5 × max(ATR, zone)) | 77-82% | 73-81% |
  | Clean break-through | 3-4% | about the same |
  | Break, retest & go | 2-3% | about the same |
  | Failed break | about 1% | about the same |
  | Chop | 11-17% | about the same |

  - By session: New York bounces most (87-90%); Asia chops most (16-31%).
- **Follow-through** (+1 move the implied way before -1): 48-58% depending on trigger, with the control in the same range. The
  only samples above about 55% are under 200 trades and are not consistent across periods.
- **Zone to level:** after the touch, the prior-day extreme on the side price came from is reached first 53-57% of the time.
  That is about what a random walk gives from the zone's position (PDH first 51.1-51.8% vs 50.5-50.8% random walk).
- **Conclusion:** the prior-day 50% behaves like any level inside yesterday's range. It is fine as chart context but gives no
  edge on its own.

## Key Level Continuation and ORB with ATR take profit (Dec 12) · `smc_day/kl_cont.py`, `smc_day/orb_atr.py`, chart `smc_day/equity_curves_klc_orb.png`
- **KLC v1** (pre-registered):
  - **Rules:** side = 09:00-10:00 candle; first 5-min close beyond an unbroken prior-day RTH or overnight high / low between
    10:00 and 14:00; stop 1 × 1-hour ATR; target 1.5 × 1-hour ATR; $400 risk.
  - **Result: FAIL.**

    | | 2012-21 PF | 2022-26 PF |
    |---|---|---|
    | MES | 0.67 | 0.76 |
    | MNQ | 0.71 | 0.87 |

    - Variants (no side filter, 1.0 or 2.0 ATR targets) also fail.
- **ORB with ATR take profit:**

  | Target | MNQ 2012-17 | MNQ 2018-21 | MNQ 2022-26 |
  |---|---|---|---|
  | 1.5 × 1-hour ATR (about 0.7 R) | 0.67 | 0.94 | 1.17 |
  | 2.0 × 1-hour ATR | 0.73 | 0.96 | 1.21 |
  | 3R (current bot) | 0.80 | 1.09 | 1.20 |

  - ATR targets cap the winners, so 3R stays best. MES fails before 2022 with every target.
- **Conclusion:** no key-level / price-action design built on these statistics gives a positive equity curve with low drawdown
  across 2012-2026. MNQ ORB at 3R is the only positive one: 2018-26 net about +$28K at $400 risk, max drawdown about $5.2K.

## Recommendation numbers (Dec 12) · `recommend_curves.py` → `recommend_curves_output.txt`, chart `smc_day/recommended_orb_curves.png`
MNQ ORB variants, after costs, walk-forward ML scores. 2018-26 figures:

| Variant | Trades / yr | PF | Net | Max DD | Net / DD | Sharpe | Years positive |
|---|---|---|---|---|---|---|---|
| A: v1.8 rules, $400 | 185 | 1.18 | +$39.0K | -$5.2K | 7.5 | 0.91 | 8 / 9 |
| B: v1.9 (ML top 60%), $400 | 113 | 1.26 | +$32.3K | -$3.9K | 8.2 | 1.00 | 9 / 9 |
| C: v2.0 (ML top 40%, $600 displacement / $400) | 77 | 1.41 | +$39.9K | -$5.1K | 7.8 | 1.22 | 8 / 9 |
| D: ML top 40%, displacement days only, $400 | 44 | 1.66 | +$24.9K | -$2.3K | 10.8 | 1.35 | 8 / 9 |

- 2022-26 PF: A 1.26, B 1.35, C 1.54 (drawdown $2.3K), D 1.72.
- 2012-17: A 0.80, B 0.91, C 1.01, D 0.97. Pre-2018 has no edge for any variant.

## Day-trading strategy tournament vs the ORB (Dec 12) · `tourney.py` → `tourney_output.txt`
- **Setup:** eight textbook / published strategies, each run once with standard settings. ES / NQ 5-min, 2012-2026, executed
  as MES / MNQ, $400 risk, flat 15:55, one trade a day.
- **Bar to beat (ORB v2.0, MNQ 2018-26):** PF 1.41, net / DD 7.8. **None beat it.**

| Strategy | MNQ 2018-26 PF | MNQ net / DD | Other |
|---|---|---|---|
| NR7 + 30-min ORB | 1.37 | 4.1 | 35 trades / yr, 8 / 9 years positive; MES 2018-21 PF 0.96 |
| 30-min ORB both sides, 3R | 1.10 | 2.1 | 2018-21 PF 1.01 |
| 5-min ORB (Zarattini 2024) | 1.08 | 3.2 | Max DD $15.4K; MES PF 0.85 |
| 15-min ORB 2R | 1.09 | 3.3 | |
| Noise-area momentum | 1.10 | 0.9 | Max DD $78K |
| Gap & go | 1.04 | | |
| Gap fade | 0.93 | | |
| RSI(2) mean reversion | 0.80 | | Every year negative |

- 2012-17: every strategy lost on both markets.
- On MES only the 30-min ORB 2022-26 (PF 1.10) and NR7 2022-26 (PF 1.54) were positive. Both failed in 2018-21.

## Tournament rounds 2-3 (Dec 12) · `tourney2.py` → `tourney2_output.txt`, `tourney3.py` → `tourney3_output.txt`, chart `smc_day/portfolio_curves_mnq.png`
**Round 2:** 11 more strategies at standard settings: Williams volatility breakout, Crabel stretch, initial-balance breakout,
timely ORB, VIX > 20 ORB, afternoon breakout, power hour, 15-min EMA 9/21, Keltner, floor pivots, NR4 ORB.
- No strategy beats ORB v2.0's PF 1.41 on MNQ 2018-26.
- Best on MNQ 2018-26:

  | Strategy | PF | Net / DD | Years positive |
  |---|---|---|---|
  | NR4 ORB | 1.32 | 8.1 | 9 / 9 |
  | Williams volatility breakout | 1.21 | 6.7 | 9 / 9 |
  | Keltner | 1.15 | | |

- MES: only NR4 in 2022-26 (PF 1.50). Its 2018-21 PF was 1.03.

**Round 3:** settings sweeps chosen on 2018-21 and checked on 2022-26; sizing variants; portfolio.

| MNQ strategy | Settings profitable (2018-21 / 2022-26) | Chosen setting | PF 2018-21 / 2022-26 | Net 2018-26 | Max DD | Net / DD | Years positive |
|---|---|---|---|---|---|---|---|
| Williams volatility breakout | 60% / 80% | k 0.4, stop at the open | 1.21 / 1.20 | +$58.1K | -$7.0K | 8.3 | 9 / 9 |
| NR-n + 30-min ORB | 100% / 100% | NR4, 2R | 1.34 / 1.27 | +$21.4K | -$2.5K | 8.4 | 8 / 9 |
| Keltner breakout | 100% / 100% | 2.5 ATR, exit at the close | 1.23 / 1.25 | +$31.4K | -$4.3K | 7.3 | 8 / 9 |

- Every one of these lost in 2012-17.
- **MES:** Williams has 0% of settings profitable in 2018-21. NR4 and Keltner are about break-even in 2018-21. Nothing robust.
- **Sizing:**
  - Fixed-$ risk leaves PF and net / DD essentially unchanged: P&L and drawdown scale together.
  - Fixed contracts lower net / DD (Williams 4.7 vs 8.3).
  - 1% of equity compounding: Williams +17.4% / yr with a -19.5% max DD.
- **MNQ portfolio** (daily P&L correlation 0.17-0.55; NR4 vs v2.0 is 0.17):

  | Portfolio, 2018-26 | Net | Max DD | Net / DD | Sharpe | Years positive |
  |---|---|---|---|---|---|
  | ORB v2.0 + NR4 | +$61.3K | -$5.0K | 12.3 | 1.39 | 9 / 9 |
  | All four | +$151.3K | -$12.7K | 11.9 | 1.37 | 9 / 9 |
  | ORB v2.0 alone | +$39.9K | -$5.1K | 7.8 | 1.22 | 8 / 9 |

- **Prop Monte Carlo** (2022-26 days, no consistency rule):
  - 50K: v2.0 alone at $400 is best (70% pass / 28% fail). The portfolios fail more often: more variance per day.
  - 150K: v2.0 + NR4 at $600 passes 63% / fails 26% in a median 128 days, vs v2.0 alone at $900 at 64% / 30%.

## Prop-firm fitment search (Dec 12) · `prop_fit.py`, `prop_fit2.py`, `prop_fit3.py` (+ outputs, `prop_fit_closest_output.txt`)
**Requirements (pre-registered):**
- **Base** (2022-26, 5-day block bootstrap): median days to pass (or to payout) ≤ 30, pass ≥ 60%, fail ≤ 40%, EV per
  evaluation > 0.
- **Stress** (2018-21 market, and +1 tick per side): pass ≥ 50%, median ≤ 40 days.
- **Accounts:** Tradeify 50K and 150K, no consistency rule.

**Five new strategies** (PF ≥ 1.1 in both periods required):

| Strategy | MNQ PF 2018-21 / 2022-26 | Status |
|---|---|---|
| Opening drive | 1.38 / 1.30 | qualifies |
| Inside day + NR4 ORB | 2.19 / 1.15 (50 trades each) | qualifies |
| Wide first 15-min bar | 1.16 / 1.12 | qualifies |
| London ORB | 0.81 / 0.94 | out |
| Compressed-overnight ORB | 1.05 / 1.16 | out |

- MES: only inside day + NR4 qualifies (1.32 / 1.10).

**Prop fit: no configuration met every requirement.** Tested: fixed risk $300-2,000; cushion-fraction sizing; fixed risk
halved near the floor.
- **Closest fast configurations (50K):**

  | Configuration | Pass | Fail | Median to pass | EV per evaluation | 2018-21 stress |
  |---|---|---|---|---|---|
  | v2.0 + NR4, $700, halve below $1,200 cushion | 56% | 43% | 28 d | +$315 | 45% / 55% |
  | v2.0, $900, halve below $1,000 cushion | 55% | 45% | 29 d | +$388 | 41% / 59% |

- **Most robust (50K):** v2.0 + NR4 at $400, halved below a $1,000 cushion.
  - Base: 63% pass / 22% fail, median 58 d, payout 54%.
  - 2018-21: 52% / 40%. +1 tick: 60% / 24%.
- **Why it cannot be met:** modelled as a random walk with drift, 60% odds of +$3K before -$2K within about 30 days needs an
  annual Sharpe of about 2.1 after costs. The best here is about 1.5 (v2.0, 2022-26).

## Sharpe > 2 search (Dec 12) · `sharpe_search.py` → `sharpe_search_output.txt`, `voltarget_output.txt`
- **Components** (daily Sharpe 2018-21 / 2022-26):

  | Component | Sharpe |
  |---|---|
  | ORB v2.0 | 0.88 / 1.52 |
  | Williams | 1.03 / 1.01 |
  | NR4 ORB | 1.00 / 0.76 |
  | Keltner | 0.97 / 0.96 |
  | Opening drive | 0.76 / 0.65 |
  | Wide first bar | 0.67 / 0.52 |
  | Inside day + NR4 | 1.09 / 0.19 |
  | MES inside day + NR4 | 0.47 / 0.15 |

  - Correlations are 0.0-0.6, mostly 0.2-0.4.
- **Books** (weights fitted on 2018-21):

  | Book | Sharpe 2018-21 / 2022-26 | Net / DD | Years positive |
  |---|---|---|---|
  | Equal weight | 1.41 / 1.41 | 13.6 | 9 / 9 |
  | Inverse vol | 1.51 / 1.35 | | |
  | Max-Sharpe | 1.55 / 1.41 | | |

- **Volatility targeting (past 20-120 days):** best 1.71 / 1.48 (max-Sharpe book, L = 60); v2.0 L = 60 gives 0.98 / 1.60.
- **No book reaches Sharpe 2.**
- **Equal-weight book on Tradeify 50K:**

  | Scale | 2022-26 pass / fail | Median to pass | 2018-21 pass / fail |
  |---|---|---|---|
  | 0.3 | 60% / 38% | 55 d | 57% / 43% |
  | 0.5 | 51% / 49% | 26 d | 49% / 51% |

  - It is about as robust across periods as anything tested, but it does not pass faster.
- **Conclusion:** with ES / NQ 5-min OHLCV strategies after costs, the realistic ceiling is Sharpe about 1.4-1.7. The
  "≥ 60% pass in ≤ 30 days" target on a $3K / $2K account is out of reach.

## 150K account across drawdown sizes (Dec 12) · `prop_150k.py` → `prop_150k_output.txt`
$9K target; EOD trailing drawdown $4.5K / $5K / $6K / $7.5K; risk $400-3,000; halve below half the drawdown.
- **The only configuration meeting every requirement:** DD $7,500 (target / DD = 1.2), v2.0 + NR4 ORB at $2,200 risk.

  | | Pass | Fail | Median to pass | Payout | EV per evaluation |
  |---|---|---|---|---|---|
  | Base (2022-26) | 62% | 37% | 27 d | 48% (median 50 d) | +$1,171 at an $80 fee |
  | Stress: 2018-21 market | 53% | 46% | 22 d | | |
  | Stress: +1 tick | 61% | 38% | 27 d | | |

  - Worst day -$5.2K (2022-26: -$4.4K); 72 days below -$3K since 2018; best day +$10K. A daily loss limit or a
    consistency rule would bite.
- **Tradeify 150K ($4.5K DD) and $5K / $6K DD:** no configuration meets every requirement. The best is about 63% pass /
  22% fail at a median of 58 d (DD $6K, $1,200 risk), or 58% / 41% at 33 d.

## Key-Level ORB for prop accounts (Dec 12) · `level_orb.py`, `level_prop.py`, `level_prop2.py` (+ outputs)
- Pre-registered L1-L4 on the base ORB (PD RTH / ON / PW levels). Chosen on 2018-21: L1 room >= 1R (PF 1.19 vs 1.09); held 2022-26 (1.41 vs 1.20) and 2012-17 (0.95 vs 0.80). L2 confluence, L3 level target, L4 worse. MES: nothing beat base.
- On v2.0: room-only PF 1.36 / 1.75 but half the trades; blocked v2.0 trades still PF 1.21 / 1.42, so skipping cuts prop pass rates (50K robust 56% -> 51%).
- One follow-up (fixed in advance): size tilt x1.25 room / x0.75 blocked. v2.0 PF 1.28 -> 1.29 (2018-21), 1.54 -> 1.59 (2022-26); with NR4 1.31 -> 1.32, 1.43 -> 1.45. Small but consistent.
- Prop: v2.0 tilt + NR4, $300 each, halve: 50K 61% pass / 12% fail, payout 57%, E $1,826; stress 54% / 31%. 60%/30-day still not reachable on $3K/$2K or $9K/$4.5K.
- Pine: v2.1 gets "Key-level size tilt" inputs (not compiled here).

## Pass Engine: state-based sizing (Dec 12) · `pass_engine.py` → `pass_engine_output.txt`
- Policy: phase 1 risk = min(R0, f1 x cushion); after the EOD floor locks at the start balance, min(R0 x m, f2 x cushion); optional "finish with one 3R winner". 270 policies x 2 series, searched on 2022-26, confirmed on fresh seeds, 2018-21 and extra costs.
- Result: no policy beats plain fixed risk. Best 50K: 54% pass / 37-42% fail, median 28-32 days (fixed $700: 56% / 43%, 24 days). 150K: 45% / 45%, ~30 days. The pass-vs-speed limit is set by the edge's Sharpe (~1.5), not by the sizing rule.

## Overlooked-edge search (Dec 12)
- `overnight.py`: overnight long, 7 variants (Boyarchenko et al. 2023 overnight drift). Gross positive in every period on NQ (+1.7 / +5.1 / +8.3 pts per night), but costs: NQ A PF 0.90 / 1.08 / 1.17 (2012-17 / 2018-21 / 2022-26); 01:00-04:00 windows lose; ES fails. Wider stops (1.0/1.5 ATR) skip most nights at $400 risk.
- `session_orb.py`: ORB rules in Asia / London / pre-market: uncorrelated with the NY ORB (+0.00 to +0.04) but no edge (London PF ~1.0, Asia/pre-market negative).
- `daily_breakout.py`: daily-bar conservative booking validated against exact 5-min (NQ 1.22 vs 1.20, ES 0.98 vs 0.98). Williams k0.4 on 16 Yahoo futures: no clean market passes. Gold (pre-2022), silver, copper Yahoo daily bars are corrupt (open/close at the day's extreme on 20-53% of days) -> their PF 2-5 is fake.
- `book_overnight.py` / `book_overnight2.py`: NQ overnight long has 0.00 correlation with the ORB book. ORB book (v2.0 tilt + NR4) + 0.5 x ON-A: Sharpe 1.21 -> 1.28 (2018-21), 1.55 -> 1.72 (2022-26). 50K: FAST $600 58% pass / 42% fail, median 28 d (2018-21: 48% / 52%; +costs 57% / 43%); ROBUST $300 halve 65% / 14%, 77 d, payout 60%, E $2,112. Plateau at ~58% across weights 0.5-1.0. Closest yet; 60% / <=30 d still not reached.
- Pine: `prop_pack/TruePath_Overnight_v1.0.pine` (not compiled here).

## Open sizing search on official Tradeify rules (Dec 12) · `open_sizing.py` → `open_sizing_output.txt`
- Rules from tradeify.co pricing (prop_pack/FIRM_RULES_OFFICIAL.md). 864 configurations per plan (ORB risk $600-$3,000, halving off/0.3/0.5/0.7, NR4 / overnight / MES-ORB weights 0-1). DLL breach = fail.
- Leg Sharpe 2022-26 / 2018-21: v2.0 tilt 1.54 / 0.90; NR4 0.74 / 0.98; overnight 0.74 / 0.47; MES ORB 0.86 / -0.45.
- No configuration on any plan meets pass >= 60%, fail <= 40%, median <= 30 d.
- Best balance: Growth 150K ($9K / $5K EOD, DLL $3,750, no eval consistency): ORB $900 + NR4 x0.5 + overnight x0.5, halve 0.5 -> 69% pass / 11% fail, median 96 d (2018-21: 52% / 34%); lowest cost per pass: ORB $1,200 + overnight x0.5 -> 70% / 28%, 74 d, $369 of eval fees per pass.
- Fastest (median <= 30 d): ~45-53% pass / 47-55% fail on every plan. Select 300K: 70% / 11% at 93 d. Select consistency 30% hurts speed badly.
- The search mostly drops the MES ORB leg (negative 2018-21).

## AMD POC Trade Setup (user indicator) as a strategy (Dec 13) · `amd_poc.py` → `amd_poc_output.txt`, `amd_poc_gross_output.txt`, `amd_poc_costfloor_output.txt`
- Bar-for-bar port, indicator defaults. Entry A (limit at POC) and B (market at signal close); stop/target = indicator levels.
- After costs every version fails on MNQ and MES, 1/3/5-minute: MNQ 1m A PF 0.66 (2022-24) / 0.93 (2025-26); MNQ 5m A 0.32 / 0.48 / 0.98; MES 0.15-0.91.
- Before costs (since 2018): MNQ 1m A +0.18R/trade, PF 1.36 (154 trades); MES 5m B PF 1.21; others ~1.0 or below. The 0.1% x sqrt(tf) accumulation range makes stops tiny, so costs dominate; a 10%-of-risk cost floor leaves almost no trades.
- Pine: prop_pack/AMD_POC_Strategy_v1.0.pine (research only).

## Dec 17 2026: playbook tests (`playbook_tests.py`, pre-registered; output in `playbook_tests_output.txt`)
- **A. First-hour chop detection fails.** First-hour efficiency, VWAP crosses, first-hour range / ATR and a failed 30-minute ORB do not predict a choppy rest of day. AUC is 0.51–0.52 out of sample on NQ and ES, and the flagged days' choppy rate is only 0–4 points above the base rate.
- **B. Range fade at the first-hour extreme fails.** It loses in every period on MNQ (PF 0.68 / 0.73 / 0.81) and MES (0.48 / 0.56 / 0.67), flagged or not.
- **C. Phase size tilt fails.** The model (ADX14, VIX, ATR14/100, ER20, prior-day ER) gave 2022-26 Sharpe 1.32 vs 1.33 always-on, with a $7,384 vs $7,213 max DD. Phase PFs flip between periods; ORB v2.0 on choppy days went from 0.84 to 1.46.
- **D. Overnight at a fixed 1 MNQ is worse than vol-sized.** PF 0.94 / 1.15 / 1.06, and 2022-26 max DD was $9,714. On Growth 150K at $900 ORB risk, fail rate rises from 10% to 26% (pass 63% either way). Keep vol-sized at $400 base with the cap.

## Dec 17 2026: economic-data days (`data_days/data_day_study.py`, pre-registered; output in `data_days/data_day_output.txt`)
**Calendars:**
- CPI dates come from first-publication vintages (Tauric/ALFRED, 173 days).
- NFP dates use the BLS rule, checked against the 08:30 volume spike (5 NQ / 8 ES dates moved a week).
- FOMC dates cover 2022-26 only (39 days). The list is unverified, and 8-9 dates show a weak 14:00 volume spike.

**Results** (1 contract, after costs):
- **Volatility:** FOMC days run 1.19 (NQ) / 1.44 (ES) x ATR against 0.91-0.92 on other days. On CPI and NFP the morning is wider (0.58-0.72 x ATR vs 0.43-0.46) but the full day is about normal.
- **No 08:30 reaction edge.** Following the 08:30-10:00 direction from 10:00 to 15:55 gives PF 0.56-1.35 with mixed signs across periods.
- **The FOMC 14:00-14:30 move does not continue** (PF 0.69 NQ / 0.75 ES).
- **ORB on FOMC days loses:** PF 0.47 (NQ, n 31, t -1.78) and 0.59 (ES). On CPI and NFP days the ORB is about the same as on other days (NQ 2022-26: 1.25 / 1.33 vs 1.27).
- **CANDIDATE, the pre-FOMC drift** (Lucca & Moench 2015): long from the 18:00 open the evening before to 13:55 makes NQ PF 4.59 (+$178 per MNQ, win 69%, t 3.24, n 39) and ES PF 2.71 (t 2.01). The same window on other days: PF 0.93 / 0.98. This is 2022-26 only, so a verified 2012-21 FOMC calendar is needed for an out-of-sample check.
- **The overnight leg's recent profit sits on FOMC mornings.** At 1 contract, 2022-26 non-event nights run PF 0.95 (NQ).

## Dec 18 2026: phase-playbook check before building (`phase_book_check.py` -> `phase_book_check_output.txt`)
**Rule:** a setup is in a phase's playbook if its PF in that phase is >= 1.15 with >= 30 trades.
- **Chosen on 2018-21 only, tested on 2022-26 (NQ):** Sharpe 0.92, +$67.0K, max DD -$14.4K. The always-on ORB v2.0 + NR4 + overnight book: Sharpe 1.71, +$46.2K, -$4.3K.
- **Chosen on both periods (in-sample; the defaults in TruePath_Playbook_Phases_v2.0):**
  - Volatile: A, B, N, D, K, W.
  - Trending: D, E.
  - Choppy: B, E, G.
  - 2022-26: Sharpe 1.50, +$82.3K, -$8.0K.
- **ES:** no setup qualifies in any phase, on either basis.

## Dec 18 2026: 15-year Python backtest of TruePath_Playbook_Phases_v2.0 (`phases_backtest.py` -> `phases_backtest_output.txt`, `phases_backtest_honest_output.txt`)
Bar-by-bar with every book rule: 3 trades/day, $2,000 daily limit with open trades, committed-risk sizing, no hedging, 1 micro on data days, halving, flat 15:55. MNQ, after costs.

| Book (account rules off) | 2012-17 PF / net / DD | 2018-21 PF / Sharpe / DD | 2022-26 PF / Sharpe / DD |
|---|---|---|---|
| Phases v2.0 defaults | 0.90 / -$23.9K / -$32.3K | 1.38 / 1.55 / -$7.1K | 1.48 / 1.76 / -$5.0K |
| Phases chosen on 2018-21 only | 0.88 / -$32.6K / -$39.5K | 1.40 / 1.68 / -$7.1K | 1.44 / 1.72 / -$5.4K |
| Always-on A + B + C | 0.87 / -$44.8K / -$58.2K | 1.21 / 1.35 / -$7.8K | 1.25 / 1.54 / -$6.3K |

- **With the book rules, the phase playbooks beat the always-on book in 2018-26**, including when chosen on 2018-21 only. The earlier summed-daily check (Sharpe 0.92) had no 3-trade cap or daily limit, and those rules stop the setups from stacking.
- **All versions lose in 2012-17.**
- **Select 150K evaluations, run back to back (defaults):** 2012-17 1 pass / 13 fails; 2018-21 5 / 1; 2022-26 5 / 1. Median 140-180 trading days to pass.
- **By setup, 2012-17 / 2018-21 / 2022-26 PF:** A 0.94 / 1.85 / 1.89 and K 1.25 / 1.56 / 1.45 are strongest. B 0.83 / 1.30 / 1.11 and E 0.71 / 1.34 / 1.20 are weakest.
- **Caveats:**
  - Setup A uses the final ML fit (in-sample in every year).
  - Fills are bar-level.
  - Half days are skipped.
- **Pine fixes found:**
  - The phase is now set at 09:00 (it was using a VIX close two days old).
  - A's ATR history is recorded on blocked days too.
  - An account stuck within $100 of floor + buffer now counts as failed.

## Dec 19 2026: applying the book review (`BOOK_NOTES.md`; trial ledger `TRIALS.md`)
**T1, walk-forward ML for setup A** (`wf_scores.py`, `run_wf_phases.py` -> `wf_phases_output.txt`):
- The research numbers for v2.0 were already walk-forward (`ml_orb.walk`).
- The Pine script and `phases_backtest.py` used the final fit, which is in-sample. With walk-forward decisions:
  - A: PF 1.14 / 1.65 / 1.73 (it was 0.94 / 1.85 / 1.89 with the final fit).
  - Phase book: Sharpe 1.49 / 1.70 (was 1.55 / 1.76).
  - Always-on A+B+C: 0.94 / 1.47.
- **The phase result survives.**

**T2, honest statistics** (`honest_stats.py` -> `honest_stats_output.txt`), walk-forward phase book:
- PSR(SR > 0) is above 0.999 in every window.
- Minimum track record: about 0.8-1 year.
- Deflated Sharpe over 2018-26: 0.995 / 0.984 / 0.959 at N = 100 / 300 / 1000 trials. **It passes.**
- Single periods do not pass at N = 300 (2018-21 0.55, 2022-26 0.85).
- Over 2012-26, including the losing years, the Sharpe is 0.86 and the deflated Sharpe 0.68 at N = 300.

**T5, TDA** (`tda_test.py` -> `tda_test_output.txt`): Gidea-Katz L1 norm of H1 persistence landscapes, 4 US indices, w = 50.
- Correlation with VIX is unstable (+0.08 / +0.50 / -0.04).
- The crash filter cuts winners (skipped days earned +$18K and +$34K in 2018-21 / 2022-26). Sharpe 1.51 -> 1.29 and 1.72 -> 1.12. It loses to the VIX filter.
- The tercile effect flips.
- **REJECTED.**

**NR4 target** (`nr4_target_test.py`): 1.5 / 2 / 2.5 / 3R give the same book Sharpe (1.69-1.70). Keep 2R.

**Robust core** (`core_book_test.py`, `core_risk_test.py`):
- Only A (1.14 / 1.65 / 1.73) and K (1.15 / 1.59 / 1.48) had PF > 1 in all three periods.
- **A+K on VOLATILE days only:**
  - PF 1.11 / 1.64 / 1.61, net +$7.9K / +$37.1K / +$38.7K.
  - Max drawdown about $6K in every period.
  - Sharpe 1.04 over 2012-26 (the phase defaults: 0.86).
- Select 150K evaluations: 78% pass, median 274 trading days. At x1.5 risk: 52% and 155 days. At x2: 38% and 100 days.
- The A/K choice used all three periods, so it is a robustness screen, not an out-of-sample result.

## Dec 19 2026: reward-to-risk study (`rr_study.py` -> `rr_study_output.txt`, `rr_combined.py` -> `rr_combined_output.txt`)
**Planned targets are not realised reward-to-risk.** Realised payoff = average win / average loss in R, 2012-17 / 2018-21 / 2022-26, walk-forward phase book:

| Setup | Planned target | Realised payoff | Win rate | Trades reaching 2R or more |
|---|---|---|---|---|
| A ORB v2.0 | 3R | 1.10 / 1.29 / 1.25 | 52-56% | 5-8% |
| B NR4 | 2R | 1.14 / 1.30 / 1.32 | 42-50% | 0% |
| N NR7 | 3R | 1.11 / 1.36 / 1.37 | 41-58% | 2-9% |
| **D opening drive** | none (15:55) | **2.27 / 2.02 / 2.11** | 33-40% | 15-18% |
| E wide first bar | 1.5R | 1.07 / 1.20 / 1.34 | 40-52% | 0% |
| K Keltner | none | 1.23 / 1.28 / 1.13 | 50-56% | 4-7% |
| W Williams | none | 1.24 / 1.48 / 1.47 | 43-49% | 5-11% |
| G gap fade | yesterday's close | 0.71 / 0.79 / 0.83 | 50-61% | 0% |

- The ORB's edge comes from win rate (about 53-56%) with about 1.25:1 payoff. Most trades end at 15:55 before 3R.
- Only D realises about 2:1.
- **Changes that passed** (chosen on 2018-21, checked on 2022-26):
  - E 1.5R -> 3R: 2022-26 +0.142R vs +0.079R.
  - D time exit -> 3R: +0.260R vs +0.233R.
  - Together, PHASES Sharpe moves -0.37 / 1.49 / 1.70 -> -0.49 / 1.63 / 1.77. The gain is small and 2012-17 is worse.
- K and W: targets did not help (keep the time exit).
- G: a minimum-reward filter leaves too few trades (keep as is).
