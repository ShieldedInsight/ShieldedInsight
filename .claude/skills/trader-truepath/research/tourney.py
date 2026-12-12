"""Day-trading strategy tournament vs the TruePath ORB (pre-registered Dec 12 2026, textbook / published settings, no tuning).
ES / NQ 5-min 2012-2026, executed as MES / MNQ, $400 risk per trade, costs $1.55 + 1 tick per side, flat 15:55, 1 trade/day.
Usage: python tourney.py <data15_dir> <out_csv>"""
import math
import os
import statistics
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "smc_day"))
import smc_v2 as V  # noqa: E402

RISK = 400.0


class Day:
    pass


def prep(B, vol):
    by = defaultdict(list)
    for i in range(B.n):
        by[B.day[i]].append(i)
    days = []
    prev = None
    rngs = []
    for d in sorted(by):
        ix = by[d]
        rth = [i for i in ix if 570 <= B.m[i] < 960]
        if not rth:
            continue
        D = Day()
        D.d, D.ix, D.rth = d, ix, rth
        D.o, D.c = B.O[rth[0]], B.C[rth[-1]]
        D.h, D.l = max(B.H[i] for i in rth), min(B.L[i] for i in rth)
        D.prev = prev
        D.adr = statistics.mean(rngs[-14:]) if len(rngs) >= 14 else None
        D.nr7 = len(rngs) >= 7 and (prev is not None) and (prev.h - prev.l) <= min(rngs[-7:])
        D.full = d in B.full
        days.append(D)
        rngs.append(D.h - D.l)
        prev = D
    return days


def walk(B, d, i0, side, e, stop, tgt, exit_fn=None):
    """Bar-by-bar from entry bar i0 (entry at e during bar i0). Stop first if stop and target in one bar."""
    for j in range(i0, B.n):
        if B.day[j] != d or B.m[j] + B.step > 955:
            return B.O[j] if B.day[j] == d else B.C[j - 1]
        if stop is not None and ((B.L[j] <= stop) if side == 1 else (B.H[j] >= stop)):
            return (min(stop, B.O[j]) if side == 1 else max(stop, B.O[j])) if j > i0 else stop
        if tgt is not None and j > i0 and ((B.H[j] >= tgt) if side == 1 else (B.L[j] <= tgt)):
            return tgt
        if exit_fn is not None and j > i0:
            x = exit_fn(j)
            if x:
                return B.C[j]
    return B.C[B.n - 1]


def book(sp, d, side, e, stop, x):
    risk = abs(e - stop)
    if risk <= 0:
        return None
    q = int(RISK // (risk * sp["pv"] + sp["base"]))
    if q < 1:
        return None
    return dict(day=d, pnl=q * (side * (x - e) * sp["pv"] - sp["base"]), pnls=q * (side * (x - e) * sp["pv"] - sp["stress"]),
                pts=side * (x - e), riskpts=risk, side=side)


def orb_break(B, D, sp, a_min, b_min, last_entry, R, side_rule=None):
    rng = [i for i in D.rth if a_min <= B.m[i] < b_min]
    if len(rng) < (b_min - a_min) // B.step:
        return None
    hi, lo = max(B.H[i] for i in rng), min(B.L[i] for i in rng)
    for i in [i for i in D.rth if b_min <= B.m[i] < last_entry]:
        up, dn = B.H[i] >= hi, B.L[i] <= lo
        if up and dn:
            return None
        if not (up or dn):
            continue
        s = 1 if up else -1
        if side_rule is not None and s != side_rule:
            return None
        e = max(hi, B.O[i]) if s == 1 else min(lo, B.O[i])
        stop = lo if s == 1 else hi
        tgt = e + s * R * abs(e - stop)
        return book(sp, D.d, s, e, stop, walk(B, D.d, i, s, e, stop, tgt))
    return None


def s_orb5(B, D, sp, ctx):
    b = D.rth[0]
    s = 1 if B.C[b] > B.O[b] else -1 if B.C[b] < B.O[b] else 0
    if s == 0 or len(D.rth) < 2:
        return None
    i = D.rth[1]
    e = B.O[i]
    stop = B.L[b] if s == 1 else B.H[b]
    if (e - stop) * s <= 0:
        return None
    return book(sp, D.d, s, e, stop, walk(B, D.d, i, s, e, stop, e + s * 10 * abs(e - stop)))


def s_orb15(B, D, sp, ctx):
    return orb_break(B, D, sp, 570, 585, 720, 2.0)


def s_orb30(B, D, sp, ctx):
    return orb_break(B, D, sp, 570, 600, 900, 3.0)


def s_nr7(B, D, sp, ctx):
    return orb_break(B, D, sp, 570, 600, 900, 3.0) if D.nr7 else None


def s_gapfade(B, D, sp, ctx):
    if D.prev is None or D.adr is None or len(D.rth) < 2:
        return None
    g = D.o - D.prev.c
    if not (0.2 * D.adr <= abs(g) <= 1.0 * D.adr):
        return None
    s = -1 if g > 0 else 1
    i = D.rth[1]
    e = B.O[i]
    if (D.prev.c - e) * s <= 0:
        return None
    stop = e - s * 0.5 * D.adr
    return book(sp, D.d, s, e, stop, walk(B, D.d, i, s, e, stop, D.prev.c))


def s_gapgo(B, D, sp, ctx):
    if D.prev is None or D.adr is None:
        return None
    g = D.o - D.prev.c
    if abs(g) < 0.3 * D.adr:
        return None
    s = 1 if g > 0 else -1
    first = [i for i in D.rth if B.m[i] < 585]
    if len(first) < 3:
        return None
    if (B.C[first[-1]] - D.o) * s <= 0:
        return None
    nxt = [i for i in D.rth if B.m[i] >= 585]
    if not nxt:
        return None
    i = nxt[0]
    e = B.O[i]
    stop = min(B.L[j] for j in first) if s == 1 else max(B.H[j] for j in first)
    if (e - stop) * s <= 0:
        return None
    return book(sp, D.d, s, e, stop, walk(B, D.d, i, s, e, stop, e + s * 2 * abs(e - stop)))


def s_noise(B, D, sp, ctx):
    """Noise-area momentum: band = open * (1 +/- sigma(t)), sigma(t) = 14-day mean of |close(t)/open - 1| at that time."""
    hist = ctx["noise_hist"]
    out = None
    vw = ctx["vwap"]
    for i in D.rth:
        mi = B.m[i]
        if mi < 600 or mi >= 930 or (mi - 570) % 30 != 25:
            continue
        sig = hist.get(mi)
        if sig is None or len(sig) < 14:
            continue
        sgm = statistics.mean(sig[-14:])
        up, dn = D.o * (1 + sgm), D.o * (1 - sgm)
        s = 1 if B.C[i] > up else -1 if B.C[i] < dn else 0
        if s == 0 or i + 1 >= B.n or B.day[i + 1] != D.d:
            continue
        e = B.O[i + 1]
        band = up if s == 1 else dn
        stop = band if (e - band) * s > 0 else e - s * B.atr[i]

        def ex(j, s=s, band=band):
            ref = max(band, vw[j]) if s == 1 else min(band, vw[j])
            return (B.C[j] < ref) if s == 1 else (B.C[j] > ref)
        out = book(sp, D.d, s, e, stop, walk(B, D.d, i + 1, s, e, None, None, ex))
        if out:
            # stop used only for sizing (exit is the band / VWAP rule, as in the paper)
            pass
        break
    for i in D.rth:
        if (B.m[i] - 570) % 5 == 0:
            hist.setdefault(B.m[i], []).append(abs(B.C[i] / D.o - 1))
    return out


def s_rsi2(B, D, sp, ctx):
    r, sma = ctx["rsi2"], ctx["sma200"]
    for i in D.rth:
        if B.m[i] < 600 or B.m[i] >= 900 or i + 1 >= B.n:
            continue
        s = 1 if (r[i] < 10 and B.C[i] > sma[i]) else -1 if (r[i] > 90 and B.C[i] < sma[i]) else 0
        if s == 0:
            continue
        e = B.O[i + 1]
        stop = e - s * 1.5 * B.atr[i]
        ex = (lambda j, s=s: (r[j] > 50) if s == 1 else (r[j] < 50))
        return book(sp, D.d, s, e, stop, walk(B, D.d, i + 1, s, e, stop, None, ex))
    return None


STRATS = {"1 5-min ORB (Zarattini 2024)": s_orb5, "2 15-min ORB, 2R": s_orb15, "3 30-min ORB both sides, 3R": s_orb30,
          "4 NR7 + 30-min ORB": s_nr7, "5 Gap fade to prior close": s_gapfade, "6 Gap & go": s_gapgo,
          "7 Noise-area momentum": s_noise, "8 RSI(2) mean reversion": s_rsi2}


def stats(rows, a, b):
    x = [r for r in rows if a <= r["day"].year <= b]
    if len(x) < 5:
        return None
    p = np.array([r["pnl"] for r in x])
    ps = np.array([r["pnls"] for r in x])
    g, l = p[p > 0].sum(), -p[p < 0].sum()
    gs, ls = ps[ps > 0].sum(), -ps[ps < 0].sum()
    eq = np.cumsum(p)
    dd = (eq - np.maximum.accumulate(eq)).min()
    days = {r["day"] for r in x}
    yrs = len({r["day"].year for r in x})
    by = defaultdict(float)
    for r in x:
        by[r["day"].year] += r["pnl"]
    n_days = 252 * (b - a + 1) if b < 2026 else 252 * (2026 - a) + 230
    daily = np.zeros(n_days)
    daily[:len(p)] = p
    sh = daily.mean() / daily.std() * math.sqrt(252) if daily.std() else float("nan")
    return dict(n=len(x), tpy=len(x) / max(1, yrs), win=100 * (p > 0).mean(), pf=g / l if l else float("nan"),
                pfs=gs / ls if ls else float("nan"), net=p.sum(), dd=dd, rdd=p.sum() / -dd if dd < 0 else float("nan"),
                sh=sh, pos=sum(v > 0 for v in by.values()), yrs=yrs)


def main():
    data, out_csv = sys.argv[1], sys.argv[2]
    allrows = []
    for name, f in (("NQ", "nq_5m.parquet"), ("ES", "es_5m.parquet")):
        sp = V.MKTS[name]
        df = pd.read_parquet(os.path.join(data, f))
        B = V.Bars(df, sp)
        vol = df.volume.to_numpy(float)
        days = prep(B, vol)
        # context series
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
        d = pd.Series(B.C).diff()
        up, dn = d.clip(lower=0), -d.clip(upper=0)
        rs = up.ewm(alpha=0.5, adjust=False).mean() / dn.ewm(alpha=0.5, adjust=False).mean()
        rsi2 = (100 - 100 / (1 + rs)).to_numpy()
        sma200 = pd.Series(B.C).rolling(200).mean().to_numpy()
        print(f"\n################ {name} -> {sp['micro']} · $400 risk · after costs")
        print(f"  {'strategy':<32} {'period':<9} {'trades/yr':>9} {'win':>5} {'PF':>5} {'(stress)':>8} {'net':>10} {'maxDD':>9} {'net/DD':>7} {'Sharpe':>7} {'yrs+':>5}")
        for sname, fn in STRATS.items():
            ctx = dict(noise_hist={}, vwap=vw, rsi2=rsi2, sma200=sma200)
            rows = []
            for D in days:
                if not D.full:
                    if fn is s_noise:
                        for i in D.rth:
                            if (B.m[i] - 570) % 5 == 0:
                                ctx["noise_hist"].setdefault(B.m[i], []).append(abs(B.C[i] / D.o - 1))
                    continue
                r = fn(B, D, sp, ctx)
                if r:
                    rows.append(r)
            for pl, a, b in (("2012-17", 2012, 2017), ("2018-21", 2018, 2021), ("2022-26", 2022, 2026), ("2018-26", 2018, 2026)):
                s = stats(rows, a, b)
                if s:
                    print(f"  {sname if pl == '2012-17' else '':<32} {pl:<9} {s['tpy']:9.0f} {s['win']:4.0f}% {s['pf']:5.2f} {s['pfs']:8.2f} "
                          f"{s['net']:+10,.0f} {s['dd']:+9,.0f} {s['rdd']:7.1f} {s['sh']:7.2f} {s['pos']:>2}/{s['yrs']}")
            for r in rows:
                allrows.append((name, sname, r["day"], r["pnl"]))
    pd.DataFrame(allrows, columns=["mkt", "strategy", "day", "pnl"]).to_csv(out_csv, index=False)


if __name__ == "__main__":
    main()
