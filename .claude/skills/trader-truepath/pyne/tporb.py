"""
@pyne

TruePath ORB (TP-ORB-forward-4 rules) written directly in PyneCore - no PyneComp conversion needed.
Range 09:00-10:00 ET; side = that candle; first break must be on the side (opposite-edge touch
voids the day); stop at the other edge; target 3R; flat 15:55 ET; size = risk / (range x point
value + costs), half size against the 5-day trend; MES-style skip when the range is wider than
1.5x the median of the last 20 ranges.
"""
from pynecore import Persistent
from pynecore.lib import (script, input, strategy, syminfo, open, high, low, close, hour, minute,
                          year, month, dayofmonth, math, array, na)

TZ = "America/New_York"
# CME early-close / holiday days (no trading), as yyyymmdd; check CME's holiday calendar each year
EARLY = (20261126, 20261127, 20261224, 20261231, 20270118, 20270215, 20270531, 20270618, 20270702,
         20270906, 20271125, 20271126, 20271223, 20271224, 20271230, 20271231)


@script.strategy("TruePath ORB (PyneCore)", overlay=True, initial_capital=50000,
                 default_qty_type=strategy.fixed, default_qty_value=1,
                 commission_type=strategy.commission.cash_per_contract, commission_value=1.55,
                 slippage=1, pyramiding=0, margin_long=0, margin_short=0)
def main(
    risk_usd: float = input.float(400.0, "Risk per trade ($)"),
    wide_k: float = input.float(1.5, "Skip if range > x 20-day median (0 = off)"),
    mom_half: bool = input.bool(True, "Half size against the 5-day trend"),
):
    m = hour(None, TZ) * 60 + minute(None, TZ)          # bar OPEN time, minutes after midnight ET

    prev_m: Persistent[int] = 0
    last_close: Persistent[float] = na
    closes: Persistent = array.new_float(0)            # session closes, oldest first
    widths: Persistent = array.new_float(0)            # last 20 opening-range widths
    or_o: Persistent[float] = na
    or_h: Persistent[float] = na
    or_l: Persistent[float] = na
    or_c: Persistent[float] = na
    side: Persistent[int] = 0
    armed: Persistent[bool] = False
    traded: Persistent[bool] = False

    # new CME trading day at 18:00 ET: store the finished session's close, reset the day
    if m >= 18 * 60 and prev_m < 18 * 60:
        if not na(last_close):
            array.push(closes, last_close)
        or_o = na
        or_h = na
        or_l = na
        or_c = na
        side = 0
        armed = False
        traded = False
    prev_m = m
    last_close = close

    # opening range 09:00-10:00
    if 9 * 60 <= m < 10 * 60:
        if na(or_o):
            or_o = open
        or_h = high if na(or_h) else max(or_h, high)
        or_l = low if na(or_l) else min(or_l, low)
        or_c = close

    if strategy.position_size != 0:
        traded = True

    # range complete on the 09:55 bar's close: decide side, filters, size; place the bracket
    ymd = year(None, TZ) * 10000 + month(None, TZ) * 100 + dayofmonth(None, TZ)
    if m == 9 * 60 + 55 and not na(or_h) and ymd in EARLY:
        array.push(widths, or_h - or_l)
        if array.size(widths) > 20:
            array.shift(widths)
    elif m == 9 * 60 + 55 and not na(or_h):
        w = or_h - or_l
        side = 1 if or_c > or_o else -1 if or_c < or_o else 0
        n = array.size(widths)
        skip = False
        if wide_k > 0:
            if n >= 20:
                srt = array.copy(widths)
                array.sort(srt)
                med = (array.get(srt, n // 2 - 1) + array.get(srt, n // 2)) / 2
                skip = w > wide_k * med
            else:
                skip = True
        array.push(widths, w)
        if array.size(widths) > 20:
            array.shift(widths)
        mult = 1.0
        nc = array.size(closes)
        if mom_half and nc >= 6:
            r5 = array.get(closes, nc - 1) - array.get(closes, nc - 6)
            mom = 1 if r5 > 0 else -1 if r5 < 0 else 0
            if mom != 0 and mom != side:
                mult = 0.5
        cost = 2 * (1.55 + syminfo.mintick * syminfo.pointvalue)
        qty = math.floor(risk_usd * mult / (w * syminfo.pointvalue + cost)) if w > 0 else 0
        if side != 0 and not skip and qty >= 1:
            if side == 1:
                strategy.entry("L", strategy.long, qty=qty, stop=or_h)
                strategy.exit("XL", "L", stop=or_l, limit=or_h + 3 * w)
            else:
                strategy.entry("S", strategy.short, qty=qty, stop=or_l)
                strategy.exit("XS", "S", stop=or_h, limit=or_l - 3 * w)
            armed = True

    # first break must be on the side: an opposite-edge touch before the fill voids the day
    if armed and strategy.position_size == 0 and not traded and 10 * 60 <= m:
        if (side == 1 and low <= or_l) or (side == -1 and high >= or_h) or m >= 15 * 60:
            strategy.cancel("L")
            strategy.cancel("S")
            armed = False

    # flat by 15:55 ET (close of the 15:50 bar)
    if m == 15 * 60 + 50 and strategy.position_size != 0:
        strategy.close_all(comment="EOD")
