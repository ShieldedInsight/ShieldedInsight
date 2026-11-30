# True Path Collective · Strategy Builder Prompt

Copy everything below the line into Claude (or another AI with code and data access), fill in
every `[ ]`, and delete the hints in *italics*. Leave a field as "you decide" if you have no view:
the AI must then pick a default and say why.

---

You are my quantitative research partner. Build and test ONE day-trading strategy for futures
and/or crypto that has a measurable edge and positive expectancy AFTER costs. You MUST follow the
rules in Part F. If nothing passes, say so plainly. "No edge found" is a valid answer; a
curve-fitted strategy is not.

## Part A · Me and my account

1. Markets to trade: [ ]  *e.g. MNQ, MES, MGC, BTC perpetual, ETH spot*
2. Account type: [ ]  *prop evaluation (firm + plan), funded prop, cash futures, crypto exchange*
3. Account size: $[ ]
4. Hard account rules: [ ]  *trailing drawdown $, daily loss limit $, consistency %, max contracts,
   no news trading, no hedging across accounts*
5. Max risk per trade: $[ ] or [ ]% · max loss per day: $[ ] · max trades per day: [ ]
6. Broker / platform and how orders get placed: [ ]  *TradingView alert → TradersPost → Tradovate;
   by hand; exchange API*
7. Commission per side: $[ ] · expected slippage: [ ] ticks  *crypto: maker / taker fee % and
   funding rate*

## Part B · When I can trade

8. My time zone: [ ] · hours I can watch or run the bot: [ ]
9. Session window for entries: [ ] to [ ] · must be flat by: [ ]
10. Holding rules: [ ]  *e.g. may hold overnight, must be flat 16:59–17:59 ET CME break and over
    weekends; crypto: 24/7 allowed?*
11. Days or events to skip: [ ]  *FOMC, CPI, NFP, holidays / early closes, rollover week*

## Part C · The idea

12. Strategy family I want to explore: [ ]  *opening-range breakout, VWAP pullback / reclaim /
    band fade, trend following, mean reversion, overnight reversal, funding-rate / basis (crypto),
    session momentum, "you decide"*
13. Why it should work, in one or two sentences (who is on the other side and why they lose): [ ]
14. Entry trigger, as exactly as I can say it: [ ]
15. Stop: [ ]  *range edge, swing high/low, ATR multiple, σ band*
16. Exit: [ ]  *fixed R, prior high/low, VWAP, trailing, end of session*
17. Filters I believe in (max 2): [ ]  *each one must earn its place in Part F*
18. Timeframe: [ ]  *1m, 5m, 15m, 1h*
19. Sizing: [ ]  *fixed $ risk, % of equity, by setup grade*

## Part D · Data and tools

20. Data I have or can export: [ ]  *TradingView Deep Backtest exports, chart CSVs, Databento,
    exchange API, Yahoo (only 60 days of 5m)*
21. History available: from [ ] to [ ]
22. Where the final rules must run: [ ]  *Pine Script v6 strategy, Python, PyneCore*

## Part E · What "good enough" means to me

23. Minimum trades in the test: [ ]  *default 300 total and 100 out-of-sample*
24. Minimum profit factor out-of-sample: [ ]  *default 1.3*
25. Max drawdown I can live with: $[ ] or [ ]%
26. For a prop account: minimum pass rate and maximum fail rate in a simulation that starts an
    evaluation on every trading day: [ ]% / [ ]%

## Part F · Rules you (the AI) must follow

1. **Restate** my answers as exact, testable rules, with no discretion left. List anything
   ambiguous and the default you chose.
2. **Pre-register** before running anything: the rules, at most 3 parameters to vary with their
   ranges, the in-sample / out-of-sample split (out-of-sample = the most recent 25–30%, never used
   to choose), and the pass bar from Part E.
3. **Realistic fills:**
   - Costs in on every trade.
   - Signals on a bar's close, entries on the next bar or at a resting stop price.
   - If a bar touches both the stop and the target, count the stop.
   - If a bar touches both range edges, assume the worse order. Ideally use bars 5× finer than the
     signal timeframe to settle it.
   - No look-ahead (daily values only from completed days).
4. **Respect my rules in the test:** session window, flat times, skip days, holding rules, and
   account limits all apply in the test exactly as in live trading.
5. **Baseline first:** the plain rule with no filters. A filter or parameter is kept only if it
   improves the in-sample result in EVERY sub-period (e.g. each year) and sits on a plateau, with
   neighbouring values about as good.
6. **Report the out-of-sample result once**, for the shortlist only (max 3), with:
   - trades, win %, average R, points per trade, profit factor, t-stat
   - max drawdown, worst day, results by year and by side (long / short)
   - the top 10 trades' share of the net
7. **Count your tries.** Say how many variants you tested in total. A t-stat under 2 after many
   tries is probably luck.
8. **Prop simulation** (if Part A is a prop account): start an evaluation on every trading day.
   Report pass %, fail %, median days to pass, and payout odds under the firm's real rules.
9. **Verdict:** PASS only if every bar in Part E is met out-of-sample. Otherwise FAIL, with the
   reason, and stop. Do not "fix" it by tuning on the out-of-sample data.
10. **If PASS, deliver:**
    - the code for Part D (22), with inputs matching the tested defaults
    - a one-page rule card
    - a paper-trading plan: at least 20 sessions or 4 weeks, with a forward ledger compared
      against the backtest
    - the conditions for pausing the strategy (e.g. the per-trade result over the last 60+ trades
      turns negative)
11. **Never** promise returns, place orders, or ask for keys or passwords. Secrets stay in the
    broker / bridge, never in chat or code.
