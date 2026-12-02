---
name: trader-truepath
description: >-
  TruePath Bot. Runs and tracks the automated opening-range breakout bot for
  MNQ / MES futures on a Tradeify prop account. Builds today's order after
  10:00 ET (range 09:00–10:00, opening-candle side, first break must be on
  that side, MES wide-range filter, one bracket stop order, stop at the other
  side, 3R target, flat 15:55, whole-contract sizing), shows
  the TradersPost webhook JSON the TradingView bot sends, tracks the
  evaluation and the funded account (trailing floor, room, target, 40%
  consistency, winning days toward a Select Flex payout), and re-tests the
  edge on fresh Yahoo data with a pass / payout simulation. Use when the user
  says "run the bot", "today's ORB", "TruePath bot", "what's the plan for
  MNQ", "log today's P&L", "am I passing", "can I take a payout", "check the
  floor", "re-test the strategy", "set up the bot", or "automate TruePath".
argument-hint: "[plan | account | backtest]"
---

# trader-truepath

The TruePath Bot trades ONE rule on futures. It was re-tested in Nov 2026 against
four literature candidates on hourly NQ / ES, Jul 2024 – Nov 2026 (costs in), and was
the only one positive in H2 2024, 2025 and 2026 on both markets:

1. **Range:** high and low of 09:00–10:00 ET.
2. **Side:** the 09:00–10:00 candle: close above its open → long only; below → short only.
3. **Entry:** one stop order at the range high (long) or low (short), live 10:00–15:00 ET.
   **First break:** if price touches the other edge before the fill, cancel for the day.
4. **Filter (MES only):** skip the day if the range is wider than 1.5× the median of the
   last 20 ranges.
5. **Stop:** the other side of the range. **Target:** 3R. **Flat:** 15:55 ET.
6. **Size:** contracts = risk ÷ (range × point value + costs), rounded down; skip the day at 0.
   Default risk: MES $400 (the prop account), MNQ $500.
7. **Momentum sizing:** HALF the risk when the side is against the sign of the last 5
   sessions' return (Kakushadze & Serur 2018 §10.4 trend following, used as a size filter).

The first-break rule matters: without it the same $10,000 test lost 51% instead of
gaining. The VIX side rule (the bot's old default) tested weaker than the candle.

Execution is `TruePath_Bot_v1.pine` on a TradingView 5-minute MNQ1! chart,
sending webhook alerts to a bridge (TradersPost or PickMyTrade) connected to
the Tradeify (Tradovate) account. This skill is the cockpit around it: it
places nothing.

`${CLAUDE_SKILL_DIR}` below is this skill's folder.

```bash
python3 "${CLAUDE_SKILL_DIR}/truepath.py" plan                       # MES + MNQ orders for today (after 10:00 ET)
python3 "${CLAUDE_SKILL_DIR}/truepath.py" plan --symbols MES --now "2026-11-17 16:30"   # replay a past day
python3 "${CLAUDE_SKILL_DIR}/truepath.py" account init --plan select50 --phase eval
python3 "${CLAUDE_SKILL_DIR}/truepath.py" account log --pnl 230      # today's closed P&L from the broker
python3 "${CLAUDE_SKILL_DIR}/truepath.py" account show
python3 "${CLAUDE_SKILL_DIR}/truepath.py" account funded             # after passing
python3 "${CLAUDE_SKILL_DIR}/truepath.py" account payout --amount 900
python3 "${CLAUDE_SKILL_DIR}/truepath.py" backtest                   # re-test on fresh Yahoo data
```

Plans: `select50` (default), `select100`, `growth50`, `growth100`. Default risk:
MES $400, MNQ $500 (`--risk` overrides). Writes `trader/truepath/plan-<date>.json`
and `trader/truepath/account.json`.

## What the evidence says (tell the user plainly)

**15-YEAR CHECK (Dec 1 2026, `research/RESULTS_15Y.md`):** on 1-minute NQ 2010–2026 and ES 2011–2026,
the locked rules unchanged:
- ORB on MNQ was positive in every year 2018–2026 (PF 1.04–1.55; 9 of 16 years overall, pooled PF
  1.17, t 2.5) and negative in 2011–2017.
- ORB on MES lost in 11 of 15 years (pooled 0.91).
- VWAP trap, Supertrend-short and overnight reversal FAIL over 15 years (see the file).

Judge the bot on MNQ. MES is the weaker market.

**Wide days (Dec 2, `research/wide_lab.py`):** when 1 MNQ can't fit the risk, `plan` and bot v1.8 trade 1
contract with the stop capped at the risk and the target 1.5× that stop, instead of skipping (MNQ only). This
doubled the 2-year simulated median in the account simulation.

**CORRECTION (Nov 29 2026, from the user's TradingView export of v1.5 on MES1! 5m, Dec 2025 – Nov
2026):** the hourly test below skipped every day where one hourly bar touched BOTH range edges. On
5-minute data most of those days fill on the side and then hit the stop (27 of the 35 in that year,
all losses: −$3,842 per contract). On the days both tests traded, TradingView matched or beat the
hourly test, so the rules are coded right; the edge was overstated. Real 5m result for that year:
158 trades, PF 1.07 per contract (shorts PF 1.30, longs 0.86). `backtest` now counts those hours as
losses (`--whipsaw skip` gives the old numbers): MES PF 0.98, MNQ PF 1.10 (2026: 1.00), Select 50K
MES $400 17% passed / 81% failed, MNQ $500 55% / 33%. That is a lower bound; the truth lies between
it and the old table, roughly MES PF ~1.1 and MNQ ~1.2. Until a 5-minute Deep Backtest from 2019
shows PF ≥ 1.2 on unseen years, do not buy an evaluation on this rule. The tables below are the old,
optimistic numbers.

Hourly NQ / ES, Jul 2024 – Nov 25 2026, costs in (`backtest --whipsaw skip`, Nov 29 2026):

| Market | Trades | Per trade | Profit factor | t | 2024 / 2025 / 2026 PF |
| --- | --- | --- | --- | --- | --- |
| MNQ | 401 | +28.5 pts · +0.18 R | 1.54 | 3.09 | 1.65 / 1.55 / 1.50 |
| MES (1.5× filter) | 280 | +5.1 pts · +0.26 R | 1.58 | 2.98 | 2.15 / 1.35 / 1.69 |

| Tradeify Select 50K sim (start on every trade day) | Passed | Failed | Reached a payout |
| --- | --- | --- | --- |
| MES $400 (forward-test account) | 86% | 14% | 78% |
| MNQ $500 | 87% | 11% | 75% |
| MES $400 + MNQ $500 | 78% | 22% | 61% |

Momentum sizing (rule 7, Nov 29): avg R per trade with the 5-day trend beat the plain rule
in H2 2024, 2025 and 2026 on both markets. `backtest` Select 50K: MES $400 81% / 19% →
**100% passed / 0% failed** (payout 72% → 91%); MNQ $500 87% / 11% → 96% / 0%; net about
−20% because the trades against the trend are halved. `--no-mom` gives plain sizing.
Also tested from the same chapter and rejected: §10.3 contrarian (weekly cross-sectional
reversal on 14 futures, −2% to −3% a year; as an ORB filter, worse in 2026; as an
intraday MES/MNQ pair, −3.4 bp a day after costs, t −5.2) and §10.4 cross-sectional
momentum as a portfolio (best: 52-week, +3.6% a year, t 1.4; weekly holds cross the daily
break). Re-run with one-session holds (enter at the 18:00 open, exit by 16:59), Nov 29: on
14 futures contrarian −9.4% and momentum −10.4% a year after costs; on MES / MNQ alone,
5/20/60-day trend and 5-day contrarian sessions did not beat being long (ES 5-day trend
t −2.3).

## Mean reversion and momentum (Nov 29 research)

Candidates fixed in advance, one-session holds (18:00 open → by 16:55), ES / NQ:
- **Momentum:** 20-day breakout and 20-day trend sessions lost or were flat in every block
  (2016–20, 2021–23, 2024–26). Momentum is used only as the ORB's half-size rule.
- **Mean reversion:** RSI(2) (Connors) and buy-after-a-down-day failed in at least one
  block. **Overnight reversal passed:** after the cash session (09:30–16:00) closes down,
  long from the 18:00 open to the 09:00 open: ES +4.9 pts (t 2.07), NQ +24.3 pts (t 1.81),
  positive in 2024, 2025 and 2026 on both (after an UP cash day: nothing). With a 0.5 ×
  daily-ATR stop: MES +$20 per contract (t 1.78). Hourly data only, 2.4 years.
- Combined with the ORB (they never overlap: 18:00–09:00 vs 10:00–15:55), Select 50K sim:
  MES ORB $400 87% / 0% → + MES overnight $200 89% / 0% (net +$2.3K, same max drawdown);
  at $300 it starts failing (82% / 7%).
- Status: **forward-test shadow only** (`MES-ON` in the ledger, 1 MES minimum so every signal
  is recorded). Not in the account or the bot until it holds up on unseen data.
- Dec 1 robustness grid (`research/MR_RESULTS.md`): MNQ is the stronger market (2 ATR stop, exit
  09:00: PF 2.00 / 1.13 / 1.34 in 2024 / 2025 / 2026, ~105 trades a year). Logged as `MNQ-ON`
  (1 MNQ, stop 2 × hourly ATR) from Dec 1. Classic intraday mean reversion (RSI, Bollinger,
  spike and gap fades) lost on MES, MNQ and MBT.

## Holding rule

Positions may be held overnight but must be flat during the 16:59–17:59 ET CME break and
over the weekend (every trade opens and closes inside one 18:00 → 16:59 session). The
ORB flattens at 15:55: holding to 16:59 tested no better (MES slightly worse in every
period, MNQ mixed). CME early-close days are not traded (the rule was tested on full
sessions only); bot v1.5 has an editable early-close list and also flattens on the
session's last bar. Your other TradingView strategies need the same guard: the KL Builder
export held 40 positions through the break on holiday early closes (flatten time never
reached).

- It is SLOW: a small edge at a safe size takes 3–6 months to pass. Bigger size
  passes faster and fails far more often. Never raise risk to hurry it.
- Rejected after testing: MA Cross RTH (SMA 7) lost on 50 new sessions even
  before costs; fades, tight stops and close-confirmed entries lose; stacking
  filters (MAs, momentum, Donchian, pivots, volume, VIX term structure) was
  curve-fitting.
- Limits: hourly test bars (the tested range starts 30 min before the cash
  open); Yahoo continuous futures; Tradeify rules from third-party summaries.

## Cash account (Webull) — dynamic sizing, bot v1.2 default

`TruePath_Bot_v1.pine` v1.2 defaults to a $10,000 cash account with no prop rules
(Account Plan = Off, Sizing Mode = "% of equity · by grade"):

- Risk 2% of equity on a B setup, 3% on an A / A+ setup; contracts = risk ÷ (range ×
  point value + costs), rounded down, 1–5; skip the day at 0.
- Grade at 10:00, one point each: side agrees with yesterday's close vs its 20-day SMA;
  today's range ≤ median of the last 20; VIX prior close < its 20-day average; not an
  FOMC day, first Friday (NFP) or (MCL) Wednesday. A+ = 4, A = 3, B = 0–2.
- Day-margin cap: contracts × Webull day margin ≤ 50% of equity (MNQ $161.08, MES
  $100.10, MGC $540.54, MCL $307.18 as published Nov 2026, 09:00–16:15 ET).
- Live: set "Live Account Equity" to the broker balance and update it weekly.

$10,000 test, Jul 2024 – Nov 2026, MNQ + MES: +147%/yr, max drawdown −21%, worst day
−5.7%; 2026 alone from $10,000: +82%, drawdown −13%. That test used the candle side
rule and took a trade only when the range's FIRST break was on the chosen side; bot v1.4
and `truepath.py` now do the same (the old VIX side + resting stop lost 51% in that test). The grade did not sort trades
reliably out of sample; the 3% step is a modest bet, not an edge. MCL had no edge.

## Forward test (Nov 30 – Dec 11, 2026)

`forward.py` paper-trades the frozen rule (TP-ORB-forward-4, adds momentum sizing: 09:00–10:00 range, candle side, first
break must be on that side, stop at the other edge, 3R, flat 15:55) on a simulated Tradeify Select 50K
account: **MES $400 risk (about 3 contracts) in the account, skipping days whose range is wider than 1.5× its 20-session
median**; MNQ $500 (no filter) logged as a shadow. A scheduled task runs `python3 forward.py settle`
after each close; it settles any finished session not yet in `trader/truepath/forward/ledger.csv`
from Yahoo 5-minute bars, updates `account.json` and the report `README.md`. Never edit the rules
during the window.

Research behind it (Nov 28, hourly NQ/ES Jul 2024 – Nov 25 2026, all data, 2026 included):
- Candidates: ORB with candle side avg +0.18 R (NQ) / +0.20 R (ES), positive in H2 2024, 2025 and
  2026; two-sided ORB weaker; noise-area momentum and RSI(2) reversal failed.
- Refinement adopted only if it beat the plain rule in all three periods: the 1.5× range filter
  passed on ES (+0.243 R, PF 1.58) but not on NQ (worse in H2 2024), so MES only.
- Select 50K simulation from every start day, MES filtered: $300 91% passed / 0% failed (median 116
  sessions); $400 84% / 12% (57; 2026 starts 89% / 0%), chosen to add contracts; $500 80% / 20% (43); MNQ $500 77% / 11% (61); MNQ $500 + MES $300 80% / 18% (49).
- With 2026 used to choose, the forward window is the only test on unseen data.
- Profit-based scaling (+1 micro per $500 or per $1,000 of profit, max 10) was tested on request and
  NOT adopted for the evaluation: pass / fail 56% / 32% (per $500) and 70% / 15% (per $1,000) vs 84% /
  12% unscaled, because the trailing floor follows profit and bigger winning days break the 40%
  consistency rule. Both ladders are logged as shadow accounts in the forward report.

## Second leg: gold (MGC) — experimental

Same range (09:00–10:00 ET) on MGC, side = the direction the 09:00–10:00 hour
closed, entries until 12:00, flat 13:00, risk $250. It is uncorrelated with the
MNQ leg (daily correlation 0.09) and, simulated with MNQ $500 on Select 50K,
raised payout odds from 77% to 83–85% and cut the median time to the first
payout from ~114 to ~84 sessions — but 13–15% of evaluations failed (MNQ alone: 0%).

**It is not confirmed.** Yahoo serves two versions of gold's 2024–25 history: on
one the rule made +1.2 pts/trade (PF 1.23), on the other it lost (−0.49, PF 0.93).
Both agree on 2026 (≈ +2.4 pts, PF ≈ 1.3, 144 trades). `backtest` now downloads
twice and prints a WARNING when the copies differ. Do not add MGC to a paid
evaluation until a TradingView Deep Backtest on MGC1! from 2019 (use
`/tv-optimize`) shows profit factor ≥ 1.2 in-sample and out-of-sample. Until
then: `plan --symbols MNQ,MGC` and `backtest --symbols MNQ,MGC` are opt-in.

Rejected as second strategies (tested once each, Nov 2026): last-hour momentum
(Gao, Han, Li & Zhou 2018) lost on ES in both periods and was inconsistent on NQ;
the overnight gap fade worked in 2024–25 and failed in 2026.

## Steps

**Daily (before 15:00 ET):**
1. After 10:00 ET: `plan`. Tell the user the range, the side, the order (or
   why there is none), and the status. Compare with the TradingView panel; if
   they differ, the chart wins (Yahoo is a delayed proxy).
2. After the close: `account log --pnl <broker's closed P&L for the day>`, then
   `account show`. Report room to the floor, progress, consistency or winning
   days, and payout readiness.

**Setup (once):** walk the user through `setup.md` in this folder: TradingView
chart and alert, bridge, Tradeify, paper run first.

**Monthly:** `backtest`. If MNQ's per-trade result since the split date turns
negative over 60+ trades, tell the user to pause the bot.

## What it never does

It never places, changes or cancels an order. It never raises risk to pass
faster. It never calls a simulation a promise: it is history, on free data.

## Safety

- Education and tooling, not financial advice. Futures can lose more than the stop in a fast market or a gap.
- Paper-trade the bot (TradersPost paper, or Tradovate sim) for at least 20 sessions before a paid evaluation.
- Automated trading on Tradeify requires that the strategy is the user's own and is not used across firms;
  Tradeify may ask for proof. Confirm the current policy with Tradeify before going live.
- Keys and webhook URLs live in the bridge and TradingView, never in chat or in these files.
