---
name: morning-brief
description: >-
  Morning Brief (Trading Network guide, Project 1). Before the open, gathers a
  futures snapshot (ES, NQ, YM, RTY, GC, CL, ZN, VIX), multi-timeframe trend
  alignment on ES and NQ (1W, 1D, 4h, 1h, 15m), the most active futures movers,
  financial news and today's TruePath ORB status, then writes three bullets:
  trend, key risk, what to watch. Says plainly when data looks stale. Use when
  the user says "morning brief", "pre-market brief", "futures brief", "what's
  the market doing", or "brief me before the open".
---

# morning-brief (True Path Collective)

Done when one prompt gives a brief the user would read before the open (guide, Project 1).

## Steps

1. Data: `python3 "${CLAUDE_SKILL_DIR}/brief.py"` → JSON with `snapshot` (last, % change,
   bar time), `mtf` (per-timeframe trend +1 / −1 / 0 and an alignment status for ES and
   NQ) and `stale` (symbols whose last bar is over 90 minutes old during the session).
2. Movers: with the `tradingview` MCP server (registered in `.mcp.json`), call
   `futures_top_movers` (gainers and losers) and `futures_market_overview`. Ignore
   contracts with volume under 50,000 — the raw lists are led by illiquid spreads.
   Its `multi_timeframe_analysis` does not cover CME futures (it falls back to a crypto
   exchange), so use `mtf` from step 1 instead.
3. News: the `tradingview` server's `financial_news` needs a Marketaux key (optional in the
   guide). Without it, use the Tauric tools if connected (`get_market_digest`, `search_news`
   for "Fed", "CPI", "Nasdaq", earnings due today), else skip news and say so.
4. TruePath: `python3 "${CLAUDE_SKILL_DIR}/../trader-truepath/truepath.py" plan` after 10:00 ET
   (before 10:00: say the range is still forming), and the forward-test account line from
   `trader/truepath/forward/README.md`.
5. Write exactly three bullets, then one line of data notes:
   - **Trend:** ES / NQ alignment status and the per-timeframe split; overnight change.
   - **Key risk:** the biggest scheduled or live risk (data release, VIX move, gap, news).
   - **What to watch:** today's ORB levels and side (or when they form), plus one market
     the movers / news point to.
   - *Data:* times of the latest bars; name anything stale or missing (weekends and
     holidays: say the market is closed and the brief uses the last session).

## Quality gate for ideas (guide step 8)

Before treating any new idea as tradable, run it through a walk-forward test. The
`tradingview` server's `walk_forward_backtest_strategy` covers only its built-in daily
strategies on Yahoo symbols; for TruePath rules use `truepath.py backtest` (in- vs
out-of-sample) or the PyneCore script in `trader-truepath/pyne/`. Keep only ideas that
hold up out of sample.

## Never

Never place orders or treat the brief as advice; the data is free and can be delayed.
