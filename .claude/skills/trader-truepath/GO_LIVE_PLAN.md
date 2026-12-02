# True Path Collective · go-live plan (Dec 2 2026)

Strategy: TruePath ORB, MNQ only, locked rules (TP-ORB-forward-4).
- Evidence: 15-year test, positive every year 2018–2026 on the days the account can take; 2022–26
  PF 1.24.
- Thin and regime-dependent. See `research/RESULTS_15Y.md`.

## 0. Before buying anything: written confirmations

Send the three messages in section 5 and keep the replies. Go live only on firms that say yes.

| Firm | What we need confirmed | Why |
|---|---|---|
| Tradeify | that the same self-owned bot may also run at Lucid — **YES (user, Dec 2; keep the written reply)** | Tradeify's bot rule (per 2026 summaries): "you do not use it at other prop firms" |
| Lucid | that a self-owned TradingView strategy → TradersPost → their accounts, copied across your own Lucid accounts, is fine | Lucid's help center permits automation and copiers; get it in writing for your setup |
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

## 4. Apex / Take Profit Trader (manual)

- You trade these yourself. No bot and no copier fed by the bot.
- If you trade the ORB levels by hand, Tradeify's "not at other firms" rule may still apply. Include
  that in the Tradeify question.
- Apex evaluations reportedly have a 30-day limit. In simulation the ORB at $400–500 passes only 1–2%
  of 30-day windows (`research/apex_window_output.txt`), so it is a poor fit there.
- Hold off on the 15 extra Apex accounts.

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
