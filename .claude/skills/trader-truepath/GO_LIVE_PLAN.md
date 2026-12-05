# True Path Collective · go-live plan (Dec 2 2026)

Strategy: TruePath ORB, MNQ only, locked rules (TP-ORB-forward-4).
- Evidence: 15-year test, positive every year 2018–2026 on the days the account can take; 2022–26
  PF 1.24.
- Thin and regime-dependent. See `research/RESULTS_15Y.md`.

## 0a. Tradeify holding rule (Dec 5 search)

Tradeify's help center (dated Oct 17 2026, quoted by search results; the page itself could not be opened from here)
reportedly says: close all positions by **4:45 PM ET** (12:59 PM on holiday half-days), with no overnight, weekend
or swing holds on any account, Live included.
- The ORB bots flatten at 15:55: fine.
- Anything holding toward the 16:59 break must flatten by 16:40 instead.
- Ask Tradeify whether evening-session trades (entered after 18:00, closed before 16:45 the next day, e.g. the
  overnight-reversal shadow) count as "overnight".
- Tradeify Crypto / 247 accounts are closed to new purchases. The new Tradeify Perps (early access) reportedly
  allows overnight and weekend holds, with leverage capped at 5× from Friday 16:45 ET. Unverified.

## 0. Before buying anything: written confirmations

Send the three messages in section 5 and keep the replies. Go live only on firms that say yes.

| Firm | What we need confirmed | Why |
|---|---|---|
| Tradeify | that the same self-owned bot may also run at Lucid — **YES (user, Dec 2; keep the written reply)** | Tradeify's bot rule (per 2026 summaries): "you do not use it at other prop firms" |
| Lucid | that a self-owned TradingView strategy → TradersPost → their accounts, copied across your own Lucid accounts, is fine — **YES (user, Dec 2; keep the written reply)** | Lucid's help center permits automation and copiers; get it in writing for your setup |
| Apex / TPT | nothing to automate: these accounts are traded by hand only | bots and bot-fed copiers are banned there |

**If Tradeify says no to Lucid, run the bot at ONE firm only.** Lucid is the most automation-friendly.

## 1. Accounts (bot side)

| Firm | Accounts | Plan | Risk per trade | Start |
|---|---|---|---|---|
| Tradeify | 5 | Select 50K → Flex funded | Fixed $ risk **$400** (MNQ) | 1 new account every 10 trading days |
| Lucid | 5 | Flex 50K | Fixed $ risk **$400** (MNQ) | offset 5 trading days from the Tradeify starts |

All 10 accounts take the same trade, so they win and lose together. Staggering the start dates is
the only diversification.

Simulation (5 staggered slots per firm, $80 per evaluation, 15-year MNQ data, `research/slot_roi*`):

| Slots | 2018–2026 net | 2022–2026 net | Losing years | Payouts |
|---|---|---|---|---|
| Tradeify, 5 | +$48K | +$22K | 2018, 2019, 2024 (−$1,200: every slot failed) | about 1 per slot every 3–4 months |
| Lucid, 5 | +$43K | +$19K | same | same (90% split modelled) |

This is history on unlicensed research data, not a promise. Rules are from third-party summaries.

## 2. Bot settings (TradingView, `TruePath_Bot_v1.pine` v1.6: these are now the defaults)

Chart: **MNQ1! · 5-minute · extended hours ON**.

| Input | Value |
|---|---|
| Account Plan | Tradeify Select 50K (Lucid: Custom — target 3000, trailing 2000, consistency 50) |
| Sizing Mode | **Fixed $ risk** |
| Risk per Trade ($) | **400** |
| Side Rule / First break / Momentum half size | Opening candle / On / On |
| Skip if range > × median | -1 (auto; off on MNQ) |
| Profit Exit / Flat at | 3R / 15:55 |
| Live Mode | Off until the paper checks pass, then On |
| Bridge | TradersPost; one subscription per account (`setup.md` §2b) |

## 3. Go-live checklist

1. 20 paper sessions on TradersPost paper with MNQ (the forward test MNQ shadow counts as the
   reference ledger).
2. Written replies from section 0 saved.
3. First live account: 1 Tradeify, $400. Check fills against the TradingView panel for 5 sessions.
4. Add one account every 10 trading days per firm (Lucid offset by 5 days).
5. Weekly: `/trader-review` on the journal. Monthly: `truepath.py backtest` and the 15-year check.
6. **Pause rule:** if the per-trade result of the last 60+ MNQ trades turns negative, stop new
   evaluations.

## 2b. Wide-range days (bot v1.8 default, Dec 2)

- When even 1 MNQ with the stop at the other edge would risk more than $400 (range > ~197 pts; half-size days
  > ~97 pts), the bot now trades 1 contract with the stop capped at the risk and the target 1.5× that stop,
  instead of skipping.
- 15-year NQ test (`research/wide_lab_output.txt`): 5 Tradeify slots +$67.8K vs +$53.0K skipping (2018–26),
  +$59.8K vs +$31.1K (2022–26). 2-year Monte Carlo median +$11.6K vs +$5.4K; chance of a loss 16% vs 26%.
- In 2018–21 those capped trades were break-even (74 trades, PF 1.00). Since 2022 they made money
  (393 trades, win 48%, PF 1.18): the gain comes from today's high NQ price, where most days are "wide".
- Forward-test shadow: `MNQ-CAP`.

## 2d. TruePath ML v2.0: high-confluence version (Dec 5)

`TruePath_ML_v2.0.pine`, separate from v1.9 and v1.8.
- Trades only days with an ML score ≥ 0.4750 (top ~40%).
- Risks $600 on displacement days (|09:00–10:00 body| ≥ 0.28 × ATR), $400 otherwise.
- Research (`research/combo_lab.py`), 2022–26: win 57%, +$72/trade, PF 1.54.
- Per $80 Tradeify 50K purchase: pass 68–72%, paid 58–66%, about 97–108 trading days to pass, $2.9–3.5K.
- Fast option: displacement risk $800 → about 57–75 days to pass, with lower odds.
- Forward shadow: `MNQ-ML2`.
- Go-live rule: as v1.9; switch only after 40+ shadow trades at least as good as MNQ-CAP.

## 2c. TruePath ML v1.9: separate strategy, forward-testing (Dec 4)

`TruePath_ML_v1.9.pine` is a separate TradingView strategy, so the v1.8 bot is unchanged. It is setup D:
- the v1.8 ORB with the half-size rule off
- traded only when the logistic ORB-win model scores ≥ 0.4286 at 10:00 (20 features; keeps about 60% of days)

Research (`research/ml_orb.py`, walk-forward):
- 2022–26 PF 1.38 vs 1.20
- Tradeify per $80 purchase: pass about 63–66% vs 41–51%, paid about 53–55% vs 29–40%

Use:
- MNQ1! 5-minute only (the model was fit on NQ 5-minute bars)
- it needs about 61 sessions of chart history to warm up (the panel shows the score and the session count)

Live twin: `ml_live.py`. It matched the research scores on the overlapping days: same decision on 10/10,
median difference 0.012. Forward shadow: `MNQ-ML`.

Go-live rule: switch accounts from v1.8 to v1.9 only after MNQ-ML has 40+ trades at least as good as MNQ-CAP.

## 3a. Candidate upgrade being forward-tested (do NOT switch on yet)

- Bot v1.7 has "Overnight order flow must agree" (OFF) and a 1.5R exit option.
- The forward test logs it as `MNQ-OF` ($400, 1.5R).
- Turn it on only if MNQ-OF beats the plain MNQ ORB over 60+ trades.
- Scaling risk with the balance was tested and rejected (`research/scale_sim_output.txt`). Keep fixed
  $400 and add accounts after payouts.

## 3b. 20-account simulation (Dec 2, `research/sim20*`): drop Apex for this strategy

| Plan | 1 year median | 2 years median | 3 years median | Chance of a loss after 3 years |
|---|---|---|---|---|
| All 20 (with Apex) | −$5,680 | +$7,278 | +$21,258 | 29% |
| **15: Tradeify + Lucid (bot) + TPT (manual)** | **−$1,200** | **+$16,329** | **+$34,926** | **13%** |

- Apex in the history replay (2018–26): 524 evaluations bought, 0 payouts (30-day limit), −$41,920.
- Budget about 12 months of fees before expecting a net profit.

## 4. Apex / Take Profit Trader: you enter and exit by hand

These accounts get NO bot and NO copier fed by the bot. You read the alert and place the orders
yourself, one account at a time, or a leader account copied only within the same firm with that
firm's approved copier.

**Getting the alert to your phone:** on the same TradingView alert that feeds TradersPost, tick
"Notify in app" (and email). The alert text is the order itself, e.g.
`{"ticker":"MNQ","action":"buy","orderType":"stop","stopPrice":27100,"quantity":1,"stopLoss":{"stopPrice":26886.25},"takeProfit":{"limitPrice":27741.25}}`
→ buy 1 MNQ on a stop at 27100, stop loss 26886.25, target 27741.25.

**Manual playbook (each trading day):**

| Time (ET) | Alert / panel | You do |
|---|---|---|
| ~10:00 | entry alert (buy / sell, stop price, quantity, stop loss, take profit) | place ONE stop order at the stop price with a bracket (stop loss + take profit), same quantity per $400 of risk |
| any time before the fill | `cancel` alert, or panel says "VOID: broke the other side first" | cancel the working order. No trade today. |
| 15:00 | still not filled | cancel the order |
| after the fill | — | leave the bracket alone; no moving stops |
| 15:55 | `exit` alert | flatten anything still open |
| no alert by 10:05 | panel says SKIP / no side | no trade today |

**Notes:**
- Same direction in every account, never opposite positions across accounts or firms (hedging is
  banned at Apex).
- Size each firm for its own drawdown: at 50K, $400 risk is about 20% of a $2,000 trailing drawdown.
- Apex evaluations reportedly have a 30-day limit. The ORB passes only 1–2% of 30-day windows at
  $400–500 (`research/apex_window_output.txt`). Expect most Apex evaluations to time out, not fail.
  Check the time limit and TPT's test rules before buying more.
- Hold off on the 15 extra Apex accounts until the first payout comes from the bot accounts.
- Ask Apex / TPT once, in writing, that placing your own trades by hand from your own TradingView
  alerts is fine (it should be: it is manual execution).

## 5. Messages to send

**Tradeify:**
> Hi, I'm the sole owner and developer of a TradingView strategy (opening-range breakout on MNQ, one
> trade a day, not high-frequency) that sends orders through TradersPost to my Tradeify accounts and
> is copied across my own Tradeify accounts (max 5). Am I allowed to run the same strategy on my own
> accounts at another prop firm (Lucid Trading)? If not, may I trade other firms' accounts manually
> with my own discretion? Please confirm in writing. Thank you.

**Lucid Trading:**
> Hi, I'm the sole owner of a TradingView strategy (opening-range breakout on MNQ, one trade a day,
> not high-frequency) that would send orders via TradersPost webhooks to my Lucid Flex accounts and
> be copied across my own Lucid accounts. Is this permitted on evaluation and funded accounts, and is
> there a limit on the number of accounts? Please confirm in writing. Thank you.

**Apex / TPT (only if you want copying among your own manual accounts):**
> Hi, I trade manually in one of my accounts and would like to copy those trades into my other
> accounts at your firm, all owned by me. Which copier tools are approved, and are there limits?
