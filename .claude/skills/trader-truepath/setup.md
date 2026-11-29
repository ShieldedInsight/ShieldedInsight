# TruePath Bot — setup

The bot is three pieces: TradingView decides, a bridge forwards, Tradovate (the
platform behind your Tradeify account) executes.

```
TradingView: TruePath_Bot_v1 on MNQ1! 5m ──alert() JSON──▶ bridge (TradersPost / PickMyTrade) ──▶ Tradovate ──▶ Tradeify account
                                                                                                   ▲
trader-truepath (this skill): daily plan, P&L log, floor / payout tracking, monthly re-test ───────┘ (reads only)
```

## 1. TradingView (signal)

1. A plan with webhook alerts (TradingView Essential or higher) **plus the CME Group real-time
   data package** (CME, CBOT, COMEX, NYMEX; non-professional, ~$9.95/month as reported in late
   2026). Without it CME data is 10 minutes delayed, so the bot would place the 10:00 order at
   ~10:10 and miss breaks in between (about half of past entries filled 10:00–10:10).
   Buy it in TradingView: profile → Account and billing → Market data subscriptions → CME Group
   bundle, and sign the exchange agreement as a **non-professional**. Check it worked: on the
   MNQ1! chart the delayed "D" marker next to the symbol is gone and the last bar updates live.
   The subscription covers your TradingView account only; the free Yahoo data used by the
   forward test and morning brief stays delayed, which is fine for after-close work.
2. Chart: `CME_MINI:MNQ1!`, 5-minute, **extended hours ON** (the range starts at 09:00 ET).
3. Pine Editor → paste `TruePath_Bot_v1.pine` (in this folder) → Add to chart.
4. Inputs: Account Plan = your Tradeify plan · Account Phase = Evaluation ·
   Sizing Mode = Fixed $ risk · Risk = 0 (auto: MES $400, MNQ $500) ·
   Side Rule = Opening candle (tested) · First break must be on the side = on ·
   Skip-wide = -1 (auto) · Half size against the 5-day trend = on · Live Mode = **off**.
5. Check the panel: range, side today (or VOID / SKIP), contracts. Run the Strategy Tester and
   compare with the evidence table in `SKILL.md`.

## 2. Bridge (forwarding)

TradersPost (or PickMyTrade) connects to Tradovate with your Tradeify login.

1. Create a strategy in the bridge, connect the Tradeify / Tradovate account,
   start with the **paper** (simulated) connection.
2. Map the ticker: the bot sends `"ticker":"MNQ"` (the chart's root; override
   with the Bridge Ticker input). Point it at the front-month contract.
3. Bridge risk settings: max position 4 MES / 2 MNQ (the bot sizes by risk: MES $400 is
   1–4 contracts), flatten at session end.
4. Check that the bridge accepts a stop entry with an attached stop-loss and
   take-profit in this shape (TradersPost's documented JSON format; confirm in
   their docs before going live):

```json
{"ticker":"MNQ","action":"sell","orderType":"stop","stopPrice":25027.50,"quantity":1,
 "stopLoss":{"type":"stop","stopPrice":25477.25},"takeProfit":{"limitPrice":23678.25}}
```

The bot also sends `{"ticker":"MNQ","action":"cancel"}` at 15:00 if the order
did not trigger, or at once when price breaks the other edge first (the first-break
rule), and `{"ticker":"MNQ","action":"exit"}` at 15:55, on an early-close day's last bar
or when the prop guard trips.

## 2b. TradersPost step by step (one bot → one or more accounts)

TradersPost's screens change; if a label below differs, follow their docs
(docs.traderspost.io) and keep the order of the steps.

**A. Create the strategy (once per market)**
1. TradersPost → Strategies → New strategy, asset class **futures**, one strategy per
   chart: "True Path Collective · MES ORB" (and "· MNQ ORB" if you run the shadow live).
2. Copy the strategy's **webhook URL**. It is a secret: it goes only into the TradingView
   alert (section 3), never into chat, screenshots, git or these files.
3. Strategy settings: allow **stop** entry orders with attached stop-loss and take-profit
   (the bot sends one bracket), accept **cancel** and **exit** actions, and do not let
   TradersPost add its own stop or target on top of the bot's.

**B. Paper subscription first (free, no firm rules)**
4. Subscribe a **TradersPost paper** account (or a Tradovate demo account) to the strategy.
   TradersPost documents that its Tradovate paper fills come without market data, so
   judge the path (alert → order → cancel / exit), not paper P&L.
5. Run it with the forward test (Nov 30 – Dec 11) and the trade journal (section 3b).
   Each day compare: the bot's panel, TradersPost's order log, the paper fill, and
   `trader/truepath/forward/README.md`. Write down every missed alert, rejected order or
   cancel that did not reach the broker.

**C. Real accounts (after 20 clean paper sessions)**
6. Connect the broker login once (Tradovate for Tradeify; ProjectX for TopstepX), then
   **one subscription per account**. Check TradersPost's pricing: their pages disagree on
   whether they bill per subscription or per strategy.
7. Per-subscription quantity: the bot sends a quantity sized for MES $400 risk. For a
   second account of a different size, set that subscription's own quantity or multiplier
   instead of changing the bot. Never exceed the firm's contract limit.
8. Turn each subscription off from TradersPost to pause one account without touching the
   TradingView alert.

**D. Two accounts: the rules that decide it** (third-party summaries of Tradeify's policy,
Nov 2026; get the firm's answer in writing before going live)
- **Same firm** (e.g. two Tradeify accounts): group / copy trading between accounts you own
  is reported as allowed (up to 5 accounts). **Never hedge**: both accounts must take the
  same side, so subscribe both to the same strategy and never mix the MES and an opposite
  signal across them.
- **Different firms** (e.g. Tradeify + Topstep): **do not run this bot at both.** Tradeify's
  bot policy is reported to forbid using a bot across firms, to scan for matching orders on
  other accounts, and to ask for a live video of you starting your own code.
- Two accounts on identical signals are not two tests: they win and lose on the same days
  and fail together. Pass one evaluation first; add a second only for capacity.

**E. Go-live checklist**
- [ ] 20+ paper sessions with every entry, cancel and exit reaching the broker
- [ ] CME real-time data active on the TradingView chart (section 1)
- [ ] Webhook URL only in the TradingView alert; alert set to "alert() function calls only"
- [ ] Per-account quantity checked against each firm's limit; no opposite sides across accounts
- [ ] The firm's written OK on automation (and on multiple accounts, if used)

## 3. TradingView alert (the switch)

1. Bot input Live Mode = **on**.
2. Create Alert → Condition: `TruePath_Bot_v1` → **"alert() function calls only"**.
3. Notifications → Webhook URL = the bridge's URL for this strategy. Leave the
   message box empty (the bot writes the JSON). Expiration: open-ended.
4. The bot trades only the opening candle's side, so it sends a single bracket
   order — no one-cancels-other needed. If price breaks the other edge first, it
   sends a "cancel" message; check that the bridge cancels the working order.

## 3b. Trade journal screenshots (optional, recommended)

The bot can't take screenshots itself (Pine has no such function), so a second,
order-free copy raises pop-ups that the TruePath TV Optimizer extension
(`tools/tv-optimizer`, v1.1+) turns into screenshots.

1. Add `TruePath_Bot_v1` to the same chart a second time, with the same inputs and
   **Journal Mode = on** (that copy never sends orders).
2. Create an alert on that copy: "alert() function calls only", **Show pop-up on**,
   **no webhook**. Expiration: open-ended.
3. Extension options: "Trade journal screenshots" ticked. In Chrome settings turn
   off "Ask where to save each file".
4. Keep the chart open in its own Chrome window (not minimized) during the session.
   When a trade opens and when it closes, the extension saves
   `Downloads/TruePath-Journal/<date>/<SYM>_<OPEN|CLOSE>_<time>.png` plus a JSON
   file with entry, stop, target, grade, outcome, P&L and R. The chart labels each
   entry ("LONG 2 @ … SL … TP … Grade A") and outcome ("TARGET +$712 (+2.9R)").
5. Weekly: `/trader-review`. Events appear up to one bar (5 minutes) after the
   fill, and the prices are the chart's simulated fills: compare with Webull's.

If a screenshot fails, the extension options page shows the error. If it says the
'<all_urls>' or 'activeTab' permission is required, add `"<all_urls>"` to
`host_permissions` in the extension's `manifest.json` and reload it.

## 4. Paper run (at least 20 sessions)

- Every day: `truepath.py plan` after 10:00 and compare with the panel and the
  bridge's order log. After the close: `truepath.py account log --pnl <P&L>`.
- Check fills against the backtest: entry slippage on the stop, the 15:00
  cancel, the 15:55 exit.
- Only then switch the bridge to the paid evaluation account.

## 5. Tradeify

- Confirm Tradeify's current automation policy: personal bots are reported as
  allowed (no high-frequency trading, you must own the strategy, not used
  across firms, proof may be requested).
- Verify the plan's rules (target, trailing drawdown, consistency, payout
  rules) on Tradeify's help center and set the bot's Account Plan to match, or
  use Custom.
- After passing: `truepath.py account funded`, and set the bot's Account Phase
  to Funded.
