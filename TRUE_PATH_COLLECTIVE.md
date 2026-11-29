# True Path Collective

The trading engine: research, strategy testing, paper trading and monitoring for CME micro
futures (MES, MNQ), built from the Trading Network 4-project guide.

| Part | What it does | Where |
|---|---|---|
| Research desk | Morning brief: futures snapshot, ES/NQ timeframe alignment, movers, news, today's plan | `.claude/skills/morning-brief`, `.mcp.json` (tradingview-mcp) |
| Strategy | TruePath ORB: 09:00–10:00 range, candle side, first break, 3R, flat 15:55, MES range filter, half size against the 5-day trend | `.claude/skills/trader-truepath` |
| Execution | TradingView bot v1.5 on CME real-time data (TradingView CME package) → webhook bridge → prop account (paper first) | `TruePath_Bot_v1.pine`, `setup.md` |
| Strategy factory | Same rule in PyneCore (13/13 trades match the engine) | `trader-truepath/pyne/tporb.py` |
| Forward test | Daily paper settle on a simulated Tradeify Select 50K, plus shadow legs | `trader-truepath/forward.py`, `trader/truepath/forward/` |
| Paper bot | go-trader (TopStep MES/MNQ, paper) — 24/7 host: Raspberry Pi | guide Project 3 |
| Dashboard | Candles, trades, equity on the iPad | `trader-truepath/dashboard`, private artifact |

Rules of the Collective: no live money until the paper bot has run 4 weeks with limits set;
never hold through the 16:59–17:59 ET CME break or a weekend; keys never in chat or git.
