"""Run the LOCKED strategy rules (no new tuning) on the 15-year NQ / ES 1-minute data, year by year.
Bars come from load15y.py. Micro contract costs: MNQ $1.55/side + 1 tick, MES the same.

  1 ORB (TP-ORB-forward-4, the bot)   5m · range 09:00-10:00, candle side, first break, 3R, flat 15:55,
                                       MES 1.5x median-range skip · per-contract results (sizing off)
  2 VWAP reclaim / trap               5m and 1h · RTH 10:00-15:00 · plateau: stop {pierce bar, 3-bar swing}
                                       x exit {2R, 3R, end of day}
  3 Supertrend short only             1h · ST(10, 3) and ST(14, 3) · RTH · stop {2 ATR, 5-bar swing} x
                                       exit {2R, 3R, flip}
  4 Overnight reversal long           1h · after a down cash session (09:00 open -> 16:00 close), 18:00
                                       open -> 09:00 open · stop {1, 2 ATR} x exit {09:00, 2R}
Usage: python run15y.py <data_dir> [nq|es ...]"""
import datetime as dt
import math
import os
import statistics
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import vwap_lab as L                       # noqa: E402
import vwap_robust as VR                   # noqa: E402
import trend_robust as TR                  # noqa: E402
import mr_robust as MR                     # noqa: E402
import forward as F                        # noqa: E402

PV = {"nq": 2.0, "es": 5.0}
NAME = {"nq": "MNQ", "es": "MES"}


def bars(data, sym, tf):
    d = pd.read_parquet(os.path.join(data, f"{sym}_{tf}.parquet"))
    return [(t.to_pydatetime(), o, h, l_, c, v) for t, o, h, l_, c, v in
            zip(d.ts, d.open, d.high, d.low, d.close, d.volume)]


def pf(p):
    g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
    return g / lo if lo else (9.99 if g else 0.0)


def tstat(p):
    if len(p) < 3:
        return 0.0
    m = statistics.mean(p)
    s = statistics.stdev(p)
    return m / (s / math.sqrt(len(p))) if s else 0.0


def table(title, groups, pv, years):
    """groups: {config label: [(date, side, pts)]}. Prints the per-year PF of the plateau median and
    the pooled $ per trade, and the share of configs profitable each year."""
    print(f"\n{title}")
    print(f"  {'year':<6}{'trades/cfg':>11}{'median PF':>10}{'cfgs > 1':>9}{'$/trade/ct':>11}   by side (median PF)")
    allrows = []
    for y in years:
        pfs, n, usd, pl, ps = [], [], [], [], []
        for lab, tr in groups.items():
            p = [x for d, s, x in tr if d.year == y]
            if len(p) < 5:
                continue
            pfs.append(pf(p))
            n.append(len(p))
            usd.append(sum(p) / len(p) * pv)
            pl.append(pf([x for d, s, x in tr if d.year == y and s == 1]))
            ps.append(pf([x for d, s, x in tr if d.year == y and s == -1]))
        if not pfs:
            continue
        allrows.append((y, statistics.median(pfs)))
        side = f"L {statistics.median(pl):4.2f} S {statistics.median(ps):4.2f}" if any(pl) and any(ps) else ""
        print(f"  {y:<6}{statistics.median(n):>11.0f}{statistics.median(pfs):>10.2f}{sum(v > 1 for v in pfs):>5}/{len(pfs):<3}{statistics.median(usd):>+11.2f}   {side}")
    good = sum(v > 1 for _, v in allrows)
    full = [x for tr in groups.values() for d, s, x in tr]
    print(f"  → {good} of {len(allrows)} years with median PF > 1 · all years pooled: PF {pf(full):.2f}, "
          f"{statistics.mean(full) * pv if full else 0:+.2f} $/trade/ct, t {tstat(full) / math.sqrt(max(len(groups), 1)):+.2f} (t divided by √configs)")


def orb(sym, B5, years):
    m = dict(F.MARKETS[NAME[sym]])
    pv = m["pv"]
    byday = {}
    for b in B5:
        byday.setdefault(b[0].date(), []).append(b)
    days = sorted(d for d in byday if d.weekday() < 5)
    widths, closes, trades = [], [], []
    for d in days:
        db = byday[d]
        w = F.or_width(db, d)
        med = None
        if len(widths) >= 20:
            s = sorted(widths[-20:])
            med = (s[9] + s[10]) / 2
        mom = 0
        if len(closes) >= 6:
            r5 = closes[-1] - closes[-6]
            mom = 1 if r5 > 0 else -1 if r5 < 0 else 0
        F.prior_median_width = lambda bars_, day_, n=20, _m=med: _m
        r = F.settle_day(db, d, m, mom)
        if w is not None:
            widths.append(w)
        cash = [x for x in db if 9 * 60 + 30 <= x[0].hour * 60 + x[0].minute < 16 * 60]
        if cash:
            closes.append(cash[-1][4])
        if r and r.get("result") in ("target", "stop", "end of day"):
            side = 1 if r["side"] == "long" else -1
            trades.append((d, side, r["pts"] - 2 * (1.55 / pv + 0.25)))
    table(f"{NAME[sym]} · 1 ORB (the bot's rules) · 5m", {"orb": trades}, pv, years)


def vwap(sym, B, tf, years):
    P = {"tick": 0.25, "bar": 5 if tf == "5m" else 60, "cost": 2 * (1.55 / PV[sym] + 0.25)}
    groups = {}
    for stop in ("bar", "swing3"):
        for tgt in ("2R", "3R", "eod"):
            sig = VR.trend_signal(VR.raw_trap, stop, tgt, "none")
            groups[f"{stop}/{tgt}"] = [(d, 0, p) for d, p in VR.run(B, sig, P, "RTH")]
    table(f"{NAME[sym]} · 2 VWAP reclaim / trap · {tf} · RTH", groups, PV[sym], years)


def supertrend(sym, B, years):
    P = {"tick": 0.25, "bar": 60, "cost": 2 * (1.55 / PV[sym] + 0.25)}
    groups = {}
    for n, mult in ((10, 3), (14, 3)):
        st = [-1 if s == -1 else 0 for s in TR.supertrend(B, n, mult)]
        for stop in ("atr2", "swing5"):
            for ex in ("2R", "3R", "opp"):
                if ex == "opp":
                    full = TR.supertrend(B, n, mult)
                    st_x = [s if s == -1 else (1 if f == 1 else 0) for s, f in zip(st, full)]
                    tr = [t for t in TR.run(B, st_x, P, "RTH", stop, ex) if t[1] == -1]
                else:
                    tr = TR.run(B, st, P, "RTH", stop, ex)
                groups[f"{n}x{mult}/{stop}/{ex}"] = tr
    table(f"{NAME[sym]} · 3 Supertrend SHORT only · 1h · RTH", groups, PV[sym], years)


def overnight(sym, B, years):
    P = {"tick": 0.25, "bar": 60, "cost": 2 * (1.55 / PV[sym] + 0.25)}
    sig = MR.fam_signals()["Overnight rev."]["x0.0"]
    groups = {}
    for stop in ("atr1", "atr2"):
        for ex in ("eod", "2R"):
            groups[f"{stop}/{ex}"] = MR.run(B, sig, P, "ON", stop, ex, "Overnight rev.")
    table(f"{NAME[sym]} · 4 Overnight reversal LONG · 1h", groups, PV[sym], years)


def main():
    data = sys.argv[1]
    for sym in (sys.argv[2:] or ["nq", "es"]):
        b60 = bars(data, sym, "60m")
        years = sorted({b[0].year for b in b60})[1:]          # skip the partial first year
        B60 = L.annotate(b60)
        VR.add_atr(B60)
        MR.prep(B60)
        print(f"\n===== {NAME[sym]} ({sym.upper()} 1-minute data, {b60[0][0]:%Y-%m-%d} – {b60[-1][0]:%Y-%m-%d}) =====")
        supertrend(sym, B60, years)
        overnight(sym, B60, years)
        vwap(sym, B60, "1h", years)
        b5 = bars(data, sym, "5m")
        orb(sym, b5, years)
        B5 = L.annotate(b5)
        vwap(sym, B5, "5m", years)
        del b5, B5


if __name__ == "__main__":
    main()
