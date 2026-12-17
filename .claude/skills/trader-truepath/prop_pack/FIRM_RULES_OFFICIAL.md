# Firm rules from official websites (read Dec 12 2026)

## Tradeify: https://tradeify.co/#pricing (pricing table, read with a browser on Dec 12 2026)

| Plan | Phase | Price (list / with code DEC) | Profit target | Max drawdown (EOD trailing) | Daily loss limit | Consistency | Max contracts | Payouts |
|---|---|---|---|---|---|---|---|---|
| Select 150K | Evaluation | $369 / $258 | $9,000 | $4,500 | None | 30% / 40% / 50% (options shown) | 12 minis / 120 micros | |
| Select 150K | Funded, Daily path | | | $3,500 | $1,750 | None | | Daily, max $2,500 |
| Select 150K | Funded, Flex path | | | $4,500 | None | None | | Every 5 days, max $4,500 |
| Growth 150K | Evaluation | $369 / $258 | $9,000 | $5,000 | $3,750 (rises to the drawdown once profit hits 6%) | None | 12 minis / 120 micros | |
| Growth 150K | Funded | | | $5,000 | $3,750 (same rule) | 35% | 12 minis / 120 micros | Every 5 days; max accounts 5 |
| Lightning 150K | Instant funded | $796 / $557 | n/a | $5,250 | $3,000 (same 6% rule) | 20% (25% payout 2, 30% payout 3+) | 12 minis / 120 micros | Every 5 days |
| Select 300K | Evaluation | $525 / $368 | $14,000 | $8,000 | $4,000 | 40% | 16 minis / 160 micros | |
| Select 300K | Funded | | | Daily $6,000 / Flex $8,000 (max loss limit) | Daily $3,000 / Flex $4,000 | | 16 minis / 160 micros | Daily max $4,000 / Flex max $10,000 |

Not stated in the pricing table (not assumed as fact): whether the trailing drawdown locks at the start balance,
the winning-day threshold for a payout, the profit split, and how a daily-loss-limit breach is treated.
help.tradeify.co could not be read (Cloudflare bot check).

## Lucid Trading: lucidtrading.com

Not read: the site serves a Cloudflare bot check that automated browsers here cannot pass. Rules needed from the user.

## Dec 17 2026 addendum: Google AI Overview screenshot from the user (UNVERIFIED, not an official page)
Select 150K:
- Evaluation: $9,000 target, $4,500 EOD trailing drawdown ("enforced in real time if touched"), no DLL.
- Consistency: 40% or 30% (50% add-on available) in the evaluation, none funded.
- Funded DLL: $1,750 (Select Daily/Flex).
- Contracts: up to 12 minis / 120 micros. Select Daily/Flex funded accounts start at 3 minis / 30 micros and scale up.
- Payouts: 90% profit split. The Daily path needs a $3,600 buffer above the starting balance; withdrawals are capped at 2x the cycle's profit, up to $2,500. The Flex cap is shown as up to $4,500.

Sizing check (NQ 09:00-10:00 range, 2022-26, ORB at $900 risk): median 3 MNQ, 95th percentile 8, max 26, so it never exceeds 30 micros. At $1,200 risk, 4 of 1,266 days exceed 30 micros; at $1,500, 6 days do. Funded accounts must clamp to the current contract limit.
Still unknown: whether the drawdown locks at the start balance, whether a DLL breach fails the account or pauses the day, the winning-day rules, and the Lucid 150K rules.

## Dec 17 2026: Tradeify drawdown mechanics (second screenshot from the user; Google AI summary citing the Tradeify Help Center, unverified)
- The floor trails the highest END-OF-DAY balance and never moves down.
- **Real-time breach:** touching the floor intraday (net liquidation value) fails the account for good, even if price recovers.
- **Lock:** once the EOD balance exceeds start + drawdown + $100, the floor locks at start + $100.
- **DLL is a soft pause** for the rest of the session, not a fail. Slippage can still push the account into a drawdown breach.
- Requesting a payout before the EOD lock or reconciliation can leave a higher anchored floor.
These rules are modelled in `research/prop_rules_v2.py`.

## Dec 17 2026: OFFICIAL Tradeify help article "Rules: Trailing Max Drawdowns" (10495897), text pasted by the user
- Applies to all accounts (Growth, Select, Lightning). All use an EOD trailing drawdown.
- The limit trails the highest EOD balance and updates only at the end of the day. It is ENFORCED in real time against net liquidation value (balance plus open P&L). Touching it fails the account permanently; recovering before the close does not undo it.
- **Evaluations never lock.** Sim Funded accounts lock when profit exceeds the drawdown by $100, or immediately on a payout request, whichever comes first. The floor then becomes start + $100 permanently.
- 150K lock balances, which imply the funded drawdowns:

| Plan | Lock balance | Funded drawdown |
|---|---|---|
| Growth | $155,100 | $5,000 |
| Lightning | $155,350 | $5,250 |
| Select Flex | $154,600 | $4,500 |
| Select Daily | $153,600 | $3,500 |

- The DLL is a soft breach: it pauses trading and does not fail the account.
- This supersedes the AI-summary addenda above wherever they differ (they implied evaluations lock).

## Dec 17 2026: user's account and payout decisions
- **Path:** Select 150K evaluation, then Select Daily funded. Funded drawdown $3,500 EOD; locks at $153,600, floor $150,100; DLL $1,750.
- **First payout:** request only once Select Daily's payout criteria are met AND $2,000 sits on top of them. With the $3,600 buffer (AI summary, unverified), request at a balance of $155,600 or more. After a $2,500 maximum withdrawal: about $153,100 against a $150,100 floor.
- **Bot limits:** max 3 trades a day; $2,000 daily loss limit ($1,750 on Select Daily funded). No opposite-direction trades on like index instruments (MNQ/MES/NQ/ES). 1 micro on CPI/NFP/FOMC days.
