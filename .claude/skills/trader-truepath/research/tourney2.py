"""Strategy tournament round 2 (pre-registered Dec 12 2026, standard settings, no tuning). Same frame as tourney.py.
Usage: python tourney2.py <data15_dir> <out_csv>"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "smc_day"))
import smc_v2 as V  # noqa: E402
import tourney as T  # noqa: E402


def rth_between(B, D, a, b):
    return [i for i in D.rth if a <= B.m[i] < b]


def stop_entry(B, D, sp, up, dn, a, b, stop_fn, tgt_fn=None):
    """First touch of a buy stop (up) or sell stop (dn) between minutes a and b; returns booked trade."""
    for i in rth_between(B, D, a, b):
        hu = up is not None and B.H[i] >= up
        hd = dn is not None and B.L[i] <= dn
        if hu and hd:
            return None
        if not (hu or hd):
            continue
        s = 1 if hu else -1
        e = max(up, B.O[i]) if s == 1 else min(dn, B.O[i])
        stop = stop_fn(s)
        if (e - stop) * s <= 0:
            return None
        tgt = tgt_fn(s, e, stop) if tgt_fn else None
        return T.book(sp, D.d, s, e, stop, T.walk(B, D.d, i, s, e, stop, tgt))
    return None


def s_williams(B, D, sp, ctx):
    if D.prev is None:
        return None
    r = D.prev.h - D.prev.l
    return stop_entry(B, D, sp, D.o + 0.5 * r, D.o - 0.5 * r, 575, 900, lambda s: D.o)


def s_crabel(B, D, sp, ctx):
    st = ctx["stretch"].get(D.d)
    if st is None or st <= 0:
        return None
    up, dn = D.o + st, D.o - st
    return stop_entry(B, D, sp, up, dn, 575, 900, lambda s: dn if s == 1 else up)


def s_ib(B, D, sp, ctx):
    ib = rth_between(B, D, 570, 630)
    if len(ib) < 12:
        return None
    hi, lo = max(B.H[i] for i in ib), min(B.L[i] for i in ib)
    mid = (hi + lo) / 2
    return stop_entry(B, D, sp, hi, lo, 630, 840, lambda s: mid, lambda s, e, st: e + s * (hi - lo))


def s_torb(B, D, sp, ctx):
    rg = rth_between(B, D, 570, 585)
    if len(rg) < 3:
        return None
    hi, lo = max(B.H[i] for i in rg), min(B.L[i] for i in rg)
    return stop_entry(B, D, sp, hi, lo, 585, 615, lambda s: lo if s == 1 else hi)


def s_vixorb(B, D, sp, ctx):
    v = ctx["vix_prev"].get(D.d)
    if v is None or v <= 20:
        return None
    return T.orb_break(B, D, sp, 570, 600, 900, 3.0)


def s_afternoon(B, D, sp, ctx):
    rg = rth_between(B, D, 690, 810)
    if len(rg) < 20:
        return None
    hi, lo = max(B.H[i] for i in rg), min(B.L[i] for i in rg)
    side = 1 if B.C[rg[-1]] > D.o else -1
    up, dn = (hi, None) if side == 1 else (None, lo)
    return stop_entry(B, D, sp, up, dn, 810, 930, lambda s: lo if s == 1 else hi, lambda s, e, st: e + s * 2 * abs(e - st))


def s_power(B, D, sp, ctx):
    b = [i for i in D.rth if B.m[i] == 895]
    if not b:
        return None
    i = b[0]
    vw, a15 = ctx["vwap"][i], ctx["atr15"][i]
    if np.isnan(vw) or np.isnan(a15):
        return None
    s = 1 if (B.C[i] > vw and B.C[i] > D.o) else -1 if (B.C[i] < vw and B.C[i] < D.o) else 0
    if s == 0 or i + 1 >= B.n:
        return None
    e = B.O[i + 1]
    stop = e - s * a15
    return T.book(sp, D.d, s, e, stop, T.walk(B, D.d, i + 1, s, e, stop, None))


def s_ema15(B, D, sp, ctx):
    e9, e21, e50, a15, is15 = ctx["e9"], ctx["e21"], ctx["e50"], ctx["atr15"], ctx["is15"]
    for i in rth_between(B, D, 600, 900):
        if not is15[i] or i + 1 >= B.n:
            continue
        j = ctx["prev15"][i]
        if j is None:
            continue
        up = e9[i] > e21[i] and e9[j] <= e21[j] and B.C[i] > e50[i]
        dn = e9[i] < e21[i] and e9[j] >= e21[j] and B.C[i] < e50[i]
        if not (up or dn):
            continue
        s = 1 if up else -1
        e = B.O[i + 1]
        stop = e - s * 1.5 * a15[i]
        return T.book(sp, D.d, s, e, stop, T.walk(B, D.d, i + 1, s, e, stop, e + s * 2 * abs(e - stop)))
    return None


def s_keltner(B, D, sp, ctx):
    e20, a15, is15 = ctx["e20"], ctx["atr15"], ctx["is15"]
    for i in rth_between(B, D, 600, 900):
        if not is15[i] or i + 1 >= B.n:
            continue
        s = 1 if B.C[i] > e20[i] + 2 * a15[i] else -1 if B.C[i] < e20[i] - 2 * a15[i] else 0
        if s == 0:
            continue
        e = B.O[i + 1]
        stop = e20[i]
        if (e - stop) * s <= 0:
            return None
        return T.book(sp, D.d, s, e, stop, T.walk(B, D.d, i + 1, s, e, stop, None))
    return None


def s_pivot(B, D, sp, ctx):
    if D.prev is None:
        return None
    P = (D.prev.h + D.prev.l + D.prev.c) / 3
    R1, S1, R2, S2 = 2 * P - D.prev.l, 2 * P - D.prev.h, P + (D.prev.h - D.prev.l), P - (D.prev.h - D.prev.l)
    if not (S1 < D.o < R1):
        return None
    for i in rth_between(B, D, 575, 900):
        s = 1 if B.C[i] > R1 else -1 if B.C[i] < S1 else 0
        if s == 0 or i + 1 >= B.n:
            continue
        e = B.O[i + 1]
        tgt = R2 if s == 1 else S2
        if (tgt - e) * s <= 0 or (e - P) * s <= 0:
            return None
        return T.book(sp, D.d, s, e, P, T.walk(B, D.d, i + 1, s, e, P, tgt))
    return None


def s_nr4(B, D, sp, ctx):
    return T.orb_break(B, D, sp, 570, 600, 900, 3.0) if ctx["nr4"].get(D.d) else None


STRATS = {"1 Williams volatility breakout": s_williams, "2 Crabel stretch breakout": s_crabel,
          "3 Initial-balance breakout": s_ib, "4 Timely ORB (TORB)": s_torb, "5 VIX>20 regime ORB": s_vixorb,
          "6 Afternoon range breakout": s_afternoon, "7 Power hour": s_power, "8 15-min EMA 9/21 trend": s_ema15,
          "9 Keltner breakout": s_keltner, "10 Floor-pivot R1/S1 breakout": s_pivot, "11 NR4 + 30-min ORB": s_nr4}


def build(data, name):
    """Returns (B, days, ctx, sp) for NQ / ES with every context series the strategies use."""
    import bisect
    vix = pd.read_csv(os.path.join(data, "VIX.csv"), parse_dates=["date"]).set_index("date")["close"]
    vix_d = {d.date(): v for d, v in vix.items()}
    vkeys = sorted(vix_d)
    sp = V.MKTS[name]
    df = pd.read_parquet(os.path.join(data, {"NQ": "nq_5m.parquet", "ES": "es_5m.parquet"}[name]))
    B = V.Bars(df, sp)
    vol = df.volume.to_numpy(float)
    days = T.prep(B, vol)
    tp = (B.H + B.L + B.C) / 3
    vw = np.full(B.n, np.nan)
    cpv = cv = 0.0
    for i in range(B.n):
        if B.m[i] == 570:
            cpv = cv = 0.0
        if 570 <= B.m[i] < 960:
            cpv += tp[i] * vol[i]
            cv += vol[i]
            vw[i] = cpv / cv if cv else np.nan
    is15 = (B.m % 15 == 10)
    idx15 = np.where(is15)[0]
    c15 = pd.Series(B.C[idx15])
    h15 = pd.Series([B.H[max(0, i - 2):i + 1].max() for i in idx15])
    l15 = pd.Series([B.L[max(0, i - 2):i + 1].min() for i in idx15])
    pc = c15.shift(1)
    tr15 = np.maximum(h15 - l15, np.maximum((h15 - pc).abs(), (l15 - pc).abs()))
    series = {k: np.full(B.n, np.nan) for k in ("e9", "e21", "e50", "e20", "atr15")}
    for k, span in (("e9", 9), ("e21", 21), ("e50", 50), ("e20", 20)):
        series[k][idx15] = c15.ewm(span=span, adjust=False).mean().to_numpy()
    series["atr15"][idx15] = tr15.ewm(alpha=1 / 14, adjust=False).mean().to_numpy()
    for k in series:
        series[k] = pd.Series(series[k]).ffill().to_numpy()
    prev15, last = {}, None
    for i in range(B.n):
        if is15[i]:
            prev15[i] = last
            last = i
    stretch, nr, vix_prev, mins, rngs = {}, {}, {}, [], []
    for D in days:
        stretch[D.d] = float(np.mean(mins[-10:])) if len(mins) >= 10 else None
        nr[D.d] = {n: len(rngs) >= n and rngs[-1] <= min(rngs[-n:]) for n in (3, 4, 5, 7)}
        k = bisect.bisect_left(vkeys, D.d) - 1
        vix_prev[D.d] = vix_d[vkeys[k]] if k >= 0 else None
        mins.append(min(D.h - D.o, D.o - D.l))
        rngs.append(D.h - D.l)
    nr4 = {d: v[4] for d, v in nr.items()}
    ctx = dict(vwap=vw, atr15=series["atr15"], e9=series["e9"], e21=series["e21"], e50=series["e50"], e20=series["e20"],
               is15=is15, prev15=prev15, stretch=stretch, nr4=nr4, nr=nr, vix_prev=vix_prev)
    return B, days, ctx, sp


def main():
    data, out_csv = sys.argv[1], sys.argv[2]
    vix = pd.read_csv(os.path.join(data, "VIX.csv"), parse_dates=["date"]).set_index("date")["close"]
    vix_d = {d.date(): v for d, v in vix.items()}
    vkeys = sorted(vix_d)
    allrows = []
    for name, f in (("NQ", "nq_5m.parquet"), ("ES", "es_5m.parquet")):
        sp = V.MKTS[name]
        df = pd.read_parquet(os.path.join(data, f))
        B = V.Bars(df, sp)
        vol = df.volume.to_numpy(float)
        days = T.prep(B, vol)
        # context
        tp = (B.H + B.L + B.C) / 3
        vw = np.full(B.n, np.nan)
        cpv = cv = 0.0
        for i in range(B.n):
            if B.m[i] == 570:
                cpv = cv = 0.0
            if 570 <= B.m[i] < 960:
                cpv += tp[i] * vol[i]
                cv += vol[i]
                vw[i] = cpv / cv if cv else np.nan
        # 15-min series on bars whose close ends a 15-min block (minute % 15 == 10)
        is15 = (B.m % 15 == 10)
        idx15 = np.where(is15)[0]
        c15 = pd.Series(B.C[idx15])
        h15 = pd.Series([B.H[max(0, i - 2):i + 1].max() for i in idx15])
        l15 = pd.Series([B.L[max(0, i - 2):i + 1].min() for i in idx15])
        pc = c15.shift(1)
        tr15 = np.maximum(h15 - l15, np.maximum((h15 - pc).abs(), (l15 - pc).abs()))
        a15s = tr15.ewm(alpha=1 / 14, adjust=False).mean()
        series = {k: np.full(B.n, np.nan) for k in ("e9", "e21", "e50", "e20", "atr15")}
        for k, span in (("e9", 9), ("e21", 21), ("e50", 50), ("e20", 20)):
            series[k][idx15] = c15.ewm(span=span, adjust=False).mean().to_numpy()
        series["atr15"][idx15] = a15s.to_numpy()
        for k in series:                          # carry forward so every 5-min bar sees the last completed 15-min value
            series[k] = pd.Series(series[k]).ffill().to_numpy()
        prev15 = {}
        last = None
        for i in range(B.n):
            if is15[i]:
                prev15[i] = last
                last = i
        # stretch (10-day mean of min(H-O, O-L)), NR4, prior VIX
        stretch, nr4, vix_prev, mins = {}, {}, {}, []
        rngs = []
        for D in days:
            stretch[D.d] = float(np.mean(mins[-10:])) if len(mins) >= 10 else None
            nr4[D.d] = len(rngs) >= 4 and rngs[-1] <= min(rngs[-4:])
            import bisect
            k = bisect.bisect_left(vkeys, D.d) - 1
            vix_prev[D.d] = vix_d[vkeys[k]] if k >= 0 else None
            mins.append(min(D.h - D.o, D.o - D.l))
            rngs.append(D.h - D.l)
        ctx = dict(vwap=vw, atr15=series["atr15"], e9=series["e9"], e21=series["e21"], e50=series["e50"], e20=series["e20"],
                   is15=is15, prev15=prev15, stretch=stretch, nr4=nr4, vix_prev=vix_prev)
        print(f"\n################ {name} -> {sp['micro']} · $400 risk · after costs")
        print(f"  {'strategy':<32} {'period':<9} {'trades/yr':>9} {'win':>5} {'PF':>5} {'(stress)':>8} {'net':>10} {'maxDD':>9} {'net/DD':>7} {'Sharpe':>7} {'yrs+':>5}")
        for sname, fn in STRATS.items():
            rows = [r for D in days if D.full for r in [fn(B, D, sp, ctx)] if r]
            for pl, a, b in (("2012-17", 2012, 2017), ("2018-21", 2018, 2021), ("2022-26", 2022, 2026), ("2018-26", 2018, 2026)):
                s = T.stats(rows, a, b)
                if s:
                    print(f"  {sname if pl == '2012-17' else '':<32} {pl:<9} {s['tpy']:9.0f} {s['win']:4.0f}% {s['pf']:5.2f} {s['pfs']:8.2f} "
                          f"{s['net']:+10,.0f} {s['dd']:+9,.0f} {s['rdd']:7.1f} {s['sh']:7.2f} {s['pos']:>2}/{s['yrs']}")
            for r in rows:
                allrows.append((name, sname, r["day"], r["pnl"]))
    pd.DataFrame(allrows, columns=["mkt", "strategy", "day", "pnl"]).to_csv(out_csv, index=False)


if __name__ == "__main__":
    main()
