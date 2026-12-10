# TruePath SMC Day Trading Strategy: playbook (v1.0, Dec 2026)

Signals come from NQ / ES (1, 3, 5 or 15 minutes). Orders execute on MNQ / MES.
- **Fills:** only 09:30-11:30 and 13:30-15:00 ET. Flat at 15:55.
- **Daily limits:** max 2 trades a day. The first loss ends the day.
- **Pine:** `TruePath_SMC_Day_v1.0.pine`. **Python twin:** `smc_day.py`.

## Key levels
Each level is used only after its session ends, and only while fresh (not swept or broken since it formed). Each level gives
at most one setup.
- **Prior day:** RTH high / low (09:30-16:00).
- **Overnight:** high / low (18:00-09:30).
- **Asia:** high / low (20:00-00:00).
- **London:** high / low (02:00-05:00).
- **Opening range:** high / low (09:30-10:00).
- **Prior week:** high / low.

## LONG
1. **Trigger (sell-side sweep):**
   - a bar trades at least 1 tick below a fresh low level;
   - a bar closes back above it within 3 bars;
   - the low beyond the level is at most 1 x ATR(14) deep.
   - Otherwise it is a breakdown: the level is retired and there is no trade.
2. **Entry:**
   - **FVG:** within 6 bars of the reclaim, a bullish FVG forms after the sweep:
     - candle 3 low > candle 1 high;
     - gap >= 0.25 ATR;
     - bullish middle candle with body >= 60% of its range.
     - Buy limit at the gap's top edge.
   - **IFVG:** a bearish FVG from the drop into the level (10 bars before the reclaim). Within 6 bars of the reclaim, a candle
     closes above its top. Buy limit at its top edge.
   - **Optional:** a LuxAlgo internal bullish CHoCH must print between the sweep and the order.
3. **Cancelled before fill:**
   - a close below the gap's bottom;
   - no fill in 6 bars;
   - the window ends;
   - an opposite setup arms at the same time;
   - the daily limits are reached.
4. **Stop:** 1 tick below the sweep low (at least 0.5 x ATR from entry).
5. **Target:** entry + R x risk (R = 1, 2 or 3). If stop and target are hit in the same bar, it counts as the stop.
   Flat at 15:55.

## SHORT
The mirror image:
- **Trigger:** a buy-side sweep of a high level, then a close back below it.
- **FVG entry:** a bearish FVG, sell limit at its bottom edge.
- **IFVG entry:** a bullish FVG from the run-up gets a close below its bottom; sell limit at its bottom edge.
- **Stop:** 1 tick above the sweep high.
- **Target:** entry - R x risk.

## Sizing
- **Contracts:** $400 / (stop distance x point value + costs), rounded down, max 50 micros.
- **Point value:** MNQ $2, MES $5.
- **Round-trip costs:** MNQ $4.10, MES $5.60.
