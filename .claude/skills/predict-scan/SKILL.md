---
name: predict-scan
description: >-
  Prediction-market scanner. Pulls live, public, read-only data from Polymarket, Kalshi and
  Manifold, and reports the most active markets per venue, big 24-hour probability moves (still
  between 3% and 97%), binary markets whose YES + NO prices are off $1.00, and wide bid/ask
  spreads. Never trades and needs no keys. Use when the user says "scan the prediction markets",
  "what's moving on Polymarket", "Kalshi movers", "find mispriced prediction markets", "what are the
  odds of ...", or names a topic to look up across prediction markets.
argument-hint: "[--search TEXT] [--venues polymarket kalshi manifold] [--min-volume N] [--move 0.10]"
---

# predict-scan

```bash
python3 truepath/predict/scanner.py                          # all venues
python3 truepath/predict/scanner.py --search "fed"           # one topic across venues
python3 truepath/predict/scanner.py --venues polymarket --min-volume 50000 --move 0.15
```

Writes `trader/predict/report.md` (read it and summarize for the user) and a full JSON snapshot in
`trader/predict/snapshots/` (git-ignored; compare two snapshots to see what changed between runs).

## Reading the report

- **Volumes are in each venue's own unit:** USD on Polymarket, contracts on Kalshi, mana (play money) on Manifold. Never compare them across venues.
- **Big movers:** a large 24-hour move almost always follows news. Say what likely changed, and don't suggest chasing it.
- **YES + NO off $1.00:** usually the spread or a stale price, not free money. Fees and slippage eat small gaps.
- **Wide spreads:** crossing the spread costs that much up front. Use limit orders, or skip the market.
- **Kalshi:** only the first 10,000 open single markets are read, with parlays excluded, and requests are paced to stay under its rate limit.

## Rules

- **Read-only.** This tool places no orders and needs no wallet or API key. If the user wants to trade, point them to each venue's official SDK and docs, keep keys in environment variables, and have them practise on Manifold (play money) or Kalshi's demo first.
- **Eligibility:** Polymarket (crypto, Polygon) and Kalshi (CFTC-regulated) have different rules, fees and access by country. Tell the user to check before trading.
- **Network:** needs `gamma-api.polymarket.com`, `clob.polymarket.com`, `external-api.kalshi.com` and `api.manifold.markets` allowed in the environment.
