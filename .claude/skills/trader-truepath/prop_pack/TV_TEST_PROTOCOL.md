# TradingView test protocol: new markets for the MNQ book (Dec 13 2026)

Goal: find a leg that does not move with the MNQ book, using TradingView's own futures data (Deep Backtesting) and,
later, its live data for the paper run. Rules are fixed before any test (no tuning per market).

## 1. Backtests (you, in TradingView)
Script: `prop_pack/TruePath_Multi_ORB_v1.0.pine` (the MNQ ORB rules, unchanged, no ML filter).

| Chart (5-minute, extended hours ON) | Commission per side | Session profiles to run |
|---|---|---|
| MGC1! (or GC1!) | $1.55 (GC: your broker's rate) | NQ hours, Market hours |
| MCL1! (or CL1!) | $1.55 | NQ hours, Market hours |
| ZN1! | your broker's rate (about $2.50) | NQ hours, Market hours |
| M6E1! (or 6E1!) | $1.55 | NQ hours, Market hours |
| MES1! (control: failed 2018-21 in Python) | $1.55 | NQ hours |

Properties on every run: slippage 1 tick, bar magnifier ON, recalculate on order fills OFF, Risk per trade $400 (input).
Deep Backtesting from 2018-01-01 to today. Export **List of trades** as CSV. Name each file like `MGC_NQhours.csv`.
That is 9 exports.

## 2. Analysis (me)
`python research/tv_import.py <all exports>` reports, per leg: trades, PF and net for 2018-21 and 2022-26, daily
correlation with the MNQ book, then the book Sharpe with each passing leg and the Tradeify 150K simulation (official
Growth / Select rules).

Pass rule (fixed now): PF >= 1.20 in BOTH 2018-21 and 2022-26, >= 100 trades in each, correlation with the MNQ book
<= 0.30, and the book Sharpe rises. With 9 exports tested, a pass also needs to hold on the other contract size or
the other session profile (a single lucky cell is not enough).

## 3. Live data / paper run
Every leg that passes, plus the MNQ legs, runs on TradingView live data with alerts to TradersPost paper (or Tradovate
sim) for 4 weeks before any evaluation is bought. Pass: every signal executes once, fills within 2 ticks of the
backtest, flat on time every day.

## What is not possible here
TradingView's raw bars cannot be pulled into this environment, so the Python side only sees the exported trades.
Bonds (ZN) have no free intraday source outside TradingView.
