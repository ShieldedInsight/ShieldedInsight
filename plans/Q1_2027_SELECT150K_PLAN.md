# Q1 2027 deployment plan · Tradeify Select 150K × 3 · Setup D (Dec 15 2026)

Status: **strategy and sizing final; not yet cleared for live evaluations** (gates in section 5).

## 1. Decisions (from the owner, Dec 15)

| Item | Decision |
|---|---|
| Accounts | 3 × Tradeify Select 150K, end-of-day trailing drawdown |
| Consistency option | None |
| A blown evaluation | Replaced by a new evaluation in the same slot |
| Funded path | Flex ($4,500 EOD drawdown, no daily loss limit, payout every 5 days, max $4,500) |
| Layout | Setup D: starts staggered 0 / 10 / 20 trading days, risk tiers $800 / $1,000 / $1,200 per leg |

Evaluation rules (Tradeify pricing page, read Dec 12 2026): $9,000 target, $4,500 EOD trailing drawdown, no daily loss
limit, up to 120 micros. Not published there: whether the drawdown stops trailing at the starting balance, reset prices,
funded payout thresholds and split.

## 2. Strategy (MNQ only)

| Leg | Script | Rules |
|---|---|---|
| 1 | `TruePath_ML_v2.1.pine` (Notion: "Leg 1 — TruePath_ML_v2.1 (Key-Level ORB) — FULL CODE") | 09:00–10:00 ET range; side from that hour's candle; first-break rule; ML score ≥ 0.4750; stop at the other side; 3R target; entries 10:00–15:00; flat 15:55; key-level size tilt 1.25 / 0.75 |
| 2 | `TruePath_Prop_Pack_v1.0.pine`, Strategy = "NR4 + 30-min ORB" | NR4 days only; 09:30–10:00 range; OCO stops at 10:00; stop at the other side; 2R; one trade a day; flat 15:55 |
| — | Overnight long | Not used this quarter (weakest leg; not in the simulation) |

Evidence: research branch `claude/day-trader-skill-install-7lw9t5`, `research/RESULTS_15Y.md` (15 years of NQ 1/5-minute
bars, costs included). ORB on MNQ positive every year 2018–2026 (pooled t 2.52); ML filter check-period PF 1.38
(t 3.17, AUC 0.551); NR4 ORB PF 1.30 (2018–26). Every strategy tested lost in 2012–17.

## 3. Per-account settings

| Slot | Starts | v2.1 Risk per Trade | v2.1 Risk on displacement days | NR4 risk |
|---|---|---|---|---|
| 1 | Day 0 | $800 | $1,200 | $800 |
| 2 | Day 10 | $1,000 | $1,500 | $1,000 |
| 3 | Day 20 | $1,200 | $1,800 | $1,200 |

Common: ML filter ON (0.4750), Side rule = Opening candle, First break ON, Displacement ON (0.28), key-level tilt ON
(1.25 / 0.75 / 1.0), Account = Custom (target 9000, trailing drawdown 4500, daily loss limit 0, consistency 0).
Prop Pack: EOD drawdown 4500. Chart properties: MNQ1! 5-minute, extended hours ON, commission $1.55/contract,
slippage 1 tick, bar magnifier ON.

**Halving rule (manual):** each script only sees its own P&L, so it cannot apply the account-level rule. Every morning
before 09:00 ET, if the account balance minus its drawdown floor is below $2,250, set both legs' risk inputs to half
for that account; restore them when the cushion is back above $2,250. Set the scripts' own "halve near the floor"
input OFF so the halving is not applied twice.

## 4. Expected outcomes (simulation, not a promise)

ORB v2.0 + NR4 daily P&L from the research branch (`sharpe_books_daily.csv`), minus a slippage allowance, every
historical start date, risk halved below a $2,250 cushion, failed evaluations replaced the next day.
Scripts: `plans/sim/select150.py` (grid) and `plans/sim/select150_final.py` (setup D). Run: `python3 plans/sim/select150_final.py <sharpe_books_daily.csv> plans/sim/select150.py`.

| Horizon | Market like | P(≥1 funded) | Average funded | Evaluations bought (avg / 90th pct) | Fees at $258 |
|---|---|---|---|---|---|
| 1 quarter | 2022–26 | 30–32% | 0.6 | 3.4 / 5 | ≈ $870–890 |
| 1 quarter | 2018–21 | 17–20% | 0.3 | 3.6–3.7 / 5 | ≈ $940–960 |
| 2 quarters | 2022–26 | 71–74% | 1.7–1.8 | 3.8–4.1 / 6 | ≈ $980–1,050 |
| 2 quarters | 2018–21 | 53–56% | 1.0–1.2 | 4.5–4.9 / 7 | ≈ $1,160–1,260 |

Ranges span the unknown drawdown rule (keeps trailing vs stops at the starting balance). Median 33–38 trading days to
pass within one quarter, 65–68 within two. Budget the 90th percentile: 7 evaluations ≈ $1,806 at $258 ($2,583 at
the $369 list price). Not modelled: the key-level tilt (+0.01 to +0.05 PF in testing), funded payouts, and
the 2026 live-like result (ML v1.9 export, PF 1.31) being below the check period.

## 5. Gates before the first live evaluation

1. **Code parity:** TradingView Deep Backtest of v2.1 and Prop Pack (NR4) on MNQ1! 5-minute from 2018-01-01.
   Pass: trade count within 5% and PF within 0.10 of the research figures, per leg.
2. **Execution test:** start slot 1 ($800) as the live test. Only the evaluation fee is at risk. For its first
   10 trading days check every signal fires once, fills are within 2 ticks of the strategy, and positions are flat by
   15:55. Slots 2 and 3 start at days 10 and 20 only if slot 1 passes this check.
3. **Confirm with Tradeify:** whether the trailing drawdown stops at the starting balance, and replacement / reset prices.

## 6. Kill switches and review

- Pause a slot if its drawdown exceeds the worst 5% of simulated paths, or after any execution error (missed signal,
  double fill, position held past 15:55).
- Pause all slots if live PF < 1.0 after 60 trades combined.
- Weekly (Sunday): compare live trades with the strategy's signals; log every deviation (Notion Trade Log).
- Monthly: rerun the simulation with live trades added.
