"""AMD POC Trade Setup (user-supplied indicator, MPL-2.0) ported bar-for-bar and tested as a strategy (Dec 13 2026).
Indicator defaults: accumulation 40 bars, range <= 0.1% x sqrt(tf / 1 min), search window 20 bars, POC break >= 0.15 ATR,
break body >= 0.20 ATR, close strength >= 0.65, 24 profile rows, New York session 08:00-17:00 ET. The volume profile is
built exactly as the indicator does (the accLen bars BEFORE the bar where the sweep starts).
Pre-registered entries (both use the indicator's levels: stop = sweep-side range edge, target = other range edge):
  A  limit at the POC (the indicator's drawn entry): works from the next bar until filled, until the indicator's trade
     ends (stop or target touched first) or the 16:55 flatten; fill needs a trade 1 tick through the POC
  B  market at the signal candle's close
One setup at a time, as in the indicator. $400 risk, whole micros, MNQ $4.10 / MES $5.60 round trip, flat 16:55 ET.
Stop and target in the same bar = stop. Pass rule (fixed): PF >= 1.2 in both periods, >= 100 trades each, and still
>= 1.1 with stress costs (+$1 per contract).
Usage: python amd_poc.py <data15_dir> <data5y_dir>"""
import os
import sys

import numpy as np
import pandas as pd

SPEC = {"NQ": dict(pv=2.0, tick=0.25, cost=4.10, micro="MNQ"), "ES": dict(pv=5.0, tick=0.25, cost=5.60, micro="MES")}
P = dict(accLen=40, accWidth=0.1, manLook=20, pocAtr=0.15, bodyAtr=0.20, strength=0.65, rows=24, risk=400.0)


def load(path):
    d = pd.read_parquet(path)
    ts = pd.to_datetime(d.ts)
    m = (ts.dt.hour * 60 + ts.dt.minute).to_numpy()
    return ts, m, d.open.to_numpy(float), d.high.to_numpy(float), d.low.to_numpy(float), d.close.to_numpy(float), d.volume.to_numpy(float)


def atr_rma(h, l, c, n=14):
    pc = np.r_[c[0], c[:-1]]
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    a = np.empty_like(tr)
    a[:n] = np.nan
    a[n - 1] = tr[:n].mean()
    for i in range(n, len(tr)):
        a[i] = (a[i - 1] * (n - 1) + tr[i]) / n
    return a


def signals(ts, m, o, h, l, c, v, tf_min):
    n = len(c)
    L = P["accLen"]
    eff = P["accWidth"] * np.sqrt(tf_min / 1.0)
    hh = pd.Series(h).rolling(L).max().to_numpy()
    ll = pd.Series(l).rolling(L).min().to_numpy()
    rng = (hh - ll) / ll * 100.0
    sess = (m >= 480) & (m < 1020)
    acc = (rng <= eff) & sess
    atr = atr_rma(h, l, c)
    out = []
    accH = accL = np.nan
    accEnd = -1
    manH = manL = False
    ready = False
    poc = np.nan
    active = False
    slv = tpv = np.nan
    bull = False
    for i in range(L, n):
        if acc[i] and not active:
            accH, accL, accEnd = hh[i], ll[i], i
            manH = manL = False
            ready = False
        if active:
            if bull:
                if l[i] <= slv or h[i] >= tpv:
                    active = False
            else:
                if h[i] >= slv or l[i] <= tpv:
                    active = False
        if (not acc[i]) and not np.isnan(accH) and i <= accEnd + P["manLook"] and sess[i]:
            sb = (not manH) and (not manL) and h[i] > accH
            sl_ = (not manH) and (not manL) and l[i] < accL
            if sb:
                manH = True
            elif sl_:
                manL = True
            if (sb or sl_) and not ready:
                step = (accH - accL) / P["rows"]
                if step > 0:
                    bars = max(1, accEnd - (accEnd - L + 1) + 1)
                    lo_ = l[i - bars:i]; hi_ = h[i - bars:i]; vo = v[i - bars:i]
                    br = hi_ - lo_
                    vol = np.zeros(P["rows"])
                    for r in range(P["rows"]):
                        rl = accL + step * r
                        ov = np.maximum(0.0, np.minimum(rl + step, hi_) - np.maximum(rl, lo_))
                        vol[r] = np.where(br > 0, vo * ov / np.where(br > 0, br, 1), 0.0).sum()
                    poc = accL + step * (int(np.argmax(vol)) + 0.5)
                    ready = True
            body, rg = abs(c[i] - o[i]), h[i] - l[i]
            bs = (h[i] - c[i]) / rg if rg > 0 else 0.0
            us = (c[i] - l[i]) / rg if rg > 0 else 0.0
            a = atr[i]
            if np.isnan(a):
                continue
            if manH and ready and not active and c[i] < poc - a * P["pocAtr"] and c[i] < o[i] and body >= a * P["bodyAtr"] and bs >= P["strength"]:
                out.append((i, -1, poc, accH, accL))
                slv, tpv, bull, active = accH, accL, False, True
                accH = accL = np.nan
                ready = manH = False
                continue
            if manL and ready and not active and c[i] > poc + a * P["pocAtr"] and c[i] > o[i] and body >= a * P["bodyAtr"] and us >= P["strength"]:
                out.append((i, 1, poc, accL, accH))
                slv, tpv, bull, active = accL, accH, True, True
                accH = accL = np.nan
                ready = manL = False
    return out


def trades(sig, ts, m, o, h, l, c, sp, mode, extra=0.0):
    res = []
    n = len(c)
    day = ts.dt.date.to_numpy()
    for (i, s, poc, stop, tgt) in sig:
        if mode == "A":
            e, j0 = None, None
            for j in range(i + 1, n):
                if day[j] != day[i] or m[j] >= 1015:
                    break
                hit_sl = (l[j] <= stop) if s == 1 else (h[j] >= stop)
                hit_tp = (h[j] >= tgt) if s == 1 else (l[j] <= tgt)
                fill = (l[j] <= poc - sp["tick"]) if s == 1 else (h[j] >= poc + sp["tick"])
                if fill:
                    e = min(poc, o[j]) if s == 1 else max(poc, o[j])
                    j0 = j
                    break
                if hit_sl or hit_tp:
                    break
            if e is None:
                continue
        else:
            e, j0 = c[i], i + 1
        risk = abs(e - stop)
        if risk <= 0 or (tgt - e) * s <= 0:
            continue
        cost = sp["cost"] + extra
        q = int(P["risk"] // (risk * sp["pv"] + cost))
        if q < 1:
            continue
        x = None
        start = j0 if mode == "A" else i + 1
        for j in range(start, n):
            if day[j] != day[i] or m[j] >= 1015:
                x = o[j] if day[j] == day[i] else c[j - 1]
                break
            hs = (l[j] <= stop) if s == 1 else (h[j] >= stop)
            ht = (h[j] >= tgt) if s == 1 else (l[j] <= tgt)
            if hs:
                x = (min(stop, o[j]) if s == 1 else max(stop, o[j])) if j > start or mode == "B" else stop
                break
            if ht:
                x = tgt
                break
        if x is None:
            x = c[-1]
        res.append((ts.iloc[i], q * (s * (x - e) * sp["pv"] - cost), s * (x - e) / risk, abs(tgt - e) / risk))
    return res


def st(rows, a, b):
    x = np.array([r[1] for r in rows if a <= r[0].year <= b])
    if len(x) < 10:
        return None
    g, ls = x[x > 0].sum(), -x[x < 0].sum()
    eq = np.cumsum(x)
    return dict(n=len(x), pf=g / ls if ls else np.nan, net=x.sum(), dd=(eq - np.maximum.accumulate(eq)).min(), win=100 * (x > 0).mean(),
                rr=np.mean([r[3] for r in rows if a <= r[0].year <= b]))


def main():
    d15, d5 = sys.argv[1], sys.argv[2]
    runs = [("1m", 1, d5, "_1m", ((2022, 2024), (2025, 2026))), ("3m", 3, d5, "_3m", ((2022, 2024), (2025, 2026))),
            ("5m", 5, d15, "_5m", ((2012, 2017), (2018, 2021), (2022, 2026)))]
    for name, sp in SPEC.items():
        for lab, tf, d, suf, pers in runs:
            ts, m, o, h, l, c, v = load(os.path.join(d, name.lower() + suf + ".parquet"))
            sig = signals(ts, m, o, h, l, c, v, tf)
            for mode in ("A", "B"):
                tr = trades(sig, ts, m, o, h, l, c, sp, mode)
                trs = trades(sig, ts, m, o, h, l, c, sp, mode, extra=1.0)
                line, ok = [], True
                for a, b in pers:
                    s1, s2 = st(tr, a, b), st(trs, a, b)
                    if s1:
                        line.append(f"{a}-{b}: n {s1['n']:4d} win {s1['win']:3.0f}% R:R {s1['rr']:.2f} PF {s1['pf']:.2f} (stress {s2['pf']:.2f}) net ${s1['net']:+8,.0f} DD ${s1['dd']:+7,.0f}")
                        if a >= 2018 or len(pers) == 2:
                            ok &= s1["pf"] >= 1.2 and s1["n"] >= 100 and s2["pf"] >= 1.1
                    else:
                        line.append(f"{a}-{b}: n/a")
                        ok = False
                print(f"{sp['micro']} {lab} entry {mode} ({len(sig)} signals): " + " | ".join(line) + ("  <- PASSES" if ok else ""))


if __name__ == "__main__":
    main()
