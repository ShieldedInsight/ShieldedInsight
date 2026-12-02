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

## Paper trading (approval required)

`truepath/predict/paper.py` keeps a $1,000 paper account in `trader/predict/paper_account.json`. Fills are simulated against the live Polymarket and Kalshi order books; nothing is sent to any venue.

```bash
python3 truepath/predict/paper.py propose --venue polymarket --market <conditionId|slug> --side yes --usd 25 --limit 0.55 --edge cross_venue --evidence "Kalshi bid 0.62 vs PM ask 0.55" --reason "..."
python3 truepath/predict/paper.py pending
python3 truepath/predict/paper.py approve P0001      # ONLY after the user says yes to that proposal
python3 truepath/predict/paper.py status             # mark to the live bid; settles resolved markets
python3 truepath/predict/paper.py close T0001
```

**Rules:**
- **Approval:** propose with a written reason, the price and the max loss. Run `approve` only on the user's explicit yes for that proposal ID, or let the **risk agent** approve it (below). Never approve by hand on the user's behalf.
- **Risk and edge (since Dec 2, 2026; the code enforces both):** a new trade may risk at most 3× its profit if right, and must name a measurable edge with `--edge cross_venue` or `--edge price_sum` plus `--evidence` showing the gap after fees. Fading a longshot alone doesn't count. If a scan finds no such edge, propose nothing and say so. T0001–T0004 were opened before these rules and are kept until they settle.
- **Limits:** at most $100 per trade (raised from $50 on Dec 2, 2026), 10 open positions, and 20% of equity on any one event. A fill never goes above the limit price.
- **Honesty:** don't claim an edge you can't show. If the venues agree on a price, say so.

## Dashboard

The page is "TruePath Prediction Markets" (artifact slug `1f6990ec-d15f-4237-831b-76517a473d33`). The page source is `truepath/predict/dashboard_index.html`. To refresh it when asked:

1. Run `python3 truepath/predict/scanner.py`, then `python3 truepath/predict/export_dashboard.py`. This writes `trader/predict/dashboard/*.json`; it's read-only, and open positions are valued at the live bid.
2. Upload the six JSON files to the artifact with `upload_asset`.
3. `update` each `datasets/<id>` (account, proposals, positions, closed, top_markets, movers) with the new `source.url` and `updated: {at, by}`. Read each document first for its version.
4. Delete the old file assets once nothing names them.

## Edge finder and the scheduled scan

`python3 truepath/predict/edges.py [--propose]` checks the two allowed edges:
- **price_sum** on Polymarket `negRisk` and Kalshi `mutually_exclusive` events:
  - **Buy every NO** when the YES bids add to more than $1. This is safe even if the outcome list is incomplete.
  - **Buy every YES** when the YES asks add to less than $1. This only counts where the list covers every result, so it runs only on Polymarket events that can't gain new outcomes. Kalshi gaps of this kind are logged as unverified and never proposed; a "next Pope" list with 7 names is not an edge.
- **cross_venue** on the hand-matched pairs in `trader/predict/pairs.json`: buy YES on one venue and NO on the other when the two cost less than $1. Add a pair only after reading both venues' rules.

With `--propose`, each edge becomes a `propose-basket` proposal, which fills all legs or none and is skipped if already pending. It never approves anything. A scheduled task runs this every 4 hours in a fresh session, runs `paper.py status` to settle resolved markets, commits and pushes changes, and sends a push notification only when there's something new.

## Risk agent (automatic approval, since Dec 2, 2026)

`python3 truepath/predict/risk_agent.py [--auto]` scores every pending proposal against the whole portfolio. With `--auto` it approves only the proposals that pass **every** check, and logs each decision to `trader/predict/risk_log.jsonl`. Anything else stays pending for the user, with the reason.

The checks (the `CRITERIA` dict in the file; change them only when the user asks):
1. **Rules:** a measurable edge, and risk at most 3× profit. Both are re-checked at the fill.
2. **Profit:** at least $0.10 guaranteed, and at least 0.25% of cost.
3. **Stress:** loss if the assumption fails of $100 or less.
4. **Portfolio worst case** after the trade of −$250 or better. Every question settles against the user at once, with paired Polymarket/Kalshi markets treated as one question.
5. **Expectancy:** zero or better, probability-weighted over each question's scenarios using one live probability per question.
6. **Daily caps:** at most 3 automatic approvals and $300 a day, by UTC date.

The scheduled scan runs it after `edges.py --propose`.

## Market scanner and risk team (two independent scheduled jobs)

- **Market scanner** (every 2 hours, at :10). Runs `scanner.py`, `edges.py --propose` and `pair_finder.py --propose`. It files ideas as pending proposals and never approves.
  - **`pair_finder.py`** matches the same question on Polymarket and Kalshi automatically. It only considers non-sports markets closing within 60 days, and requires near-identical wording, equal numbers (with ">"/"+" qualifiers), the same names and direction words, and closing dates within 3 days.
  - **Its proposals are marked `verified: false`.**
- **Risk team** (every 2 hours, at :40). Runs `paper.py status` and `risk_agent.py --auto`. It approves only full passes, and **always holds unverified automatic matches**.
  - **When the user confirms such a pair** after reading both venues' rules, add it to `trader/predict/pairs.json`. Later gaps on it then come through `edges.py` as verified.

## Pairs list (`trader/predict/pairs.json`)

- **Contents:** 44 hand-checked pairs as of Dec 2, 2026: the December 2026 and January 2027 Fed decisions, and TIME Person of the Year 2026 (34 names). Each pair records what was checked.
- **`rejected_series`:** Kalshi series whose rules differ from Polymarket's: album releases (singles count on Kalshi), arrests (house arrest counts on Polymarket) and Trump leaving office (death settles differently). The pair finder skips them.
- **`unverified_for_user`:** families waiting on the user, such as Venezuela's de facto leader.
- **Before adding a pair:** read both venues' full rules.
