"""Level-interaction benchmark: how price interacts with our key levels (ES / NQ 5-min, 2012-2026, all sessions).
For every FIRST touch of a fresh key level (PD, ON, AS, LO, OR, PW): classify the interaction in the next 12 bars, then
score real-time triggers with a symmetric race (+1 ATR in the implied direction before -1 ATR; random = 50%).
Control: minor swing highs / lows (6-bar extremes) touched the same way. Usage: python level_benchmark.py <data15_dir>"""
import os
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import smc_v2 as V  # noqa: E402

K = 12            # classification window (bars)
RACE = 24         # race horizon (bars)
CATS = ("A touch & reject", "B sweep & reverse", "C clean breakout", "D break-retest-go", "E failed breakout", "F chop")
TRIG = ("T1 reject confirmed (0.5 ATR away, no pierce)", "T2 sweep reclaimed (close back inside <= 3 bars)",
        "T3 first close beyond", "T4 retest held (touch level from beyond, close beyond)", "T5 failed break (close back inside)")


def levels(B):
    """Fresh key levels: (price, side +1 high / -1 low, name, start index, end index)."""
    ra, rb = B.spec["rth"]
    sess = {"PD": (lambda x: ra <= x < rb, "next"), "ON": (lambda x: x >= 1080 or x < ra, "day"),
            "AS": (lambda x: x >= 1200, "day"), "LO": (lambda x: 120 <= x < 300, "day"), "OR": (lambda x: ra <= x < ra + 30, "day")}
    m, day = B.m, B.day
    last_of_day = {}
    for i in range(B.n):
        last_of_day[day[i]] = i
    days = sorted(last_of_day)
    nxt = {d: days[k + 1] for k, d in enumerate(days[:-1])}
    acc, out, wk, prev_w, wk_start = {}, [], [None, None], None, []
    for i in range(B.n):
        mi, d = m[i], day[i]
        newday = i > 0 and day[i - 1] != d
        for nm, (ins, exp) in sess.items():
            if nm in acc and (newday or not ins(mi)):
                hi, lo = acc.pop(nm)
                end_day = (nxt.get(d) if not newday else d) if exp == "next" else (day[i - 1] if newday else d)
                if end_day is None:
                    continue
                end = last_of_day[end_day]
                out.append((hi, 1, nm, i, end))
                out.append((lo, -1, nm, i, end))
        if newday:
            w = pd.Timestamp(d).isocalendar()[1]
            if prev_w is not None and w != prev_w and wk[0] is not None:
                wk_start.append((i, wk[0], wk[1]))
                wk = [None, None]
            prev_w = w
        for nm, (ins, exp) in sess.items():
            if ins(mi):
                a = acc.get(nm)
                acc[nm] = [B.H[i], B.L[i]] if a is None else [max(a[0], B.H[i]), min(a[1], B.L[i])]
        wk[0] = B.H[i] if wk[0] is None else max(wk[0], B.H[i])
        wk[1] = B.L[i] if wk[1] is None else min(wk[1], B.L[i])
    for k, (i, hi, lo) in enumerate(wk_start):
        end = wk_start[k + 1][0] - 1 if k + 1 < len(wk_start) else B.n - 1
        out.append((hi, 1, "PW", i, end))
        out.append((lo, -1, "PW", i, end))
    return out


def swings(B, rng, n):
    """Control: minor swing highs / lows (bar extreme of a 6-bar window) published 1 bar later, alive for the day."""
    out = []
    last_of_day = {}
    for i in range(B.n):
        last_of_day[B.day[i]] = i
    for r in rng.integers(10, B.n - 30, n):
        side = int(rng.choice([-1, 1]))
        p = B.H[r - 5:r + 1].max() if side == 1 else B.L[r - 5:r + 1].min()
        out.append((p, side, "SW", r + 3, last_of_day[B.day[r]]))
    return out


def first_touch(B, lv):
    p, s, nm, st, en = lv
    if st >= en:
        return None
    seg = B.H[st:en + 1] >= p if s == 1 else B.L[st:en + 1] <= p
    if not seg.any():
        return None
    t = st + int(np.argmax(seg))
    if t == st and (B.O[t] >= p if s == 1 else B.O[t] <= p):
        return None                                   # opened beyond: not a touch from inside
    return t


def race(B, i, d, a):
    """From close of bar i: +1 ATR in direction d before -1 ATR? Returns 1 / 0 / None."""
    c = B.C[i]
    up, dn = c + d * a, c - d * a
    for k in range(i + 1, min(i + 1 + RACE, B.n)):
        if B.day[k] != B.day[i]:
            return None
        hu = B.H[k] >= up if d == 1 else B.L[k] <= up
        hd = B.L[k] <= dn if d == 1 else B.H[k] >= dn
        if hu and hd:
            return None
        if hu:
            return 1
        if hd:
            return 0
    return None


def classify(B, t, p, s):
    """Returns (category, {trigger: (bar, direction)})."""
    a, tick = B.atr[t - 1], B.spec["tick"]
    if np.isnan(a) or a <= 0:
        return None, {}
    beyond = lambda j: (B.C[j] > p) if s == 1 else (B.C[j] < p)            # noqa: E731
    pierce = lambda j: (B.H[j] >= p + tick) if s == 1 else (B.L[j] <= p - tick)  # noqa: E731
    depth = lambda j: ((B.H[j] - p) if s == 1 else (p - B.L[j])) / a        # noqa: E731
    away_in = lambda j, x: (B.L[j] <= p - x * a) if s == 1 else (B.H[j] >= p + x * a)  # noqa: E731
    away_out = lambda j, x: (B.H[j] >= p + x * a) if s == 1 else (B.L[j] <= p - x * a)  # noqa: E731
    touch_back = lambda j: (B.L[j] <= p) if s == 1 else (B.H[j] >= p)       # noqa: E731
    trig, pierced, maxd, cb, inside_again, retest = {}, False, 0.0, None, None, False
    end = min(t + K, B.n)
    for j in range(t, end):
        if B.day[j] != B.day[t]:
            break
        maxd = max(maxd, depth(j))
        if cb is None:
            pierced = pierced or pierce(j)
            if beyond(j):
                cb = j
                trig["T3"] = (j, s)
                continue
            if pierce(j) and "T2" not in trig and maxd <= 1.0:
                trig["T2"] = (j, -s)                  # wick through and closed back inside on the same bar
            if away_in(j, 0.5):
                if not pierced:
                    trig["T1"] = (j, -s)
                    return CATS[0], trig
                if maxd <= 1.0:
                    trig.setdefault("T2", (j, -s))
                    return CATS[1], trig
                return CATS[5], trig
            continue
        # after a close beyond
        if inside_again is None:
            if not beyond(j):
                inside_again = j
                quick = j - cb <= 2 and maxd <= 1.0
                trig["T2" if quick else "T5"] = (j, -s)
                continue
            if touch_back(j) and j > cb:
                retest = True
                trig.setdefault("T4", (j, s))
            if away_out(j, 1.0):
                return (CATS[3] if retest else CATS[2]), trig
        else:
            if away_in(j, 0.5):
                quick = "T2" in trig and trig["T2"][0] == inside_again
                return (CATS[1] if quick else CATS[4]), trig
            if beyond(j):
                inside_again, cb = None, j
    return CATS[5], trig


def run(B, lvls, sp):
    cat_rows, trig_rows = [], []
    for lv in lvls:
        t = first_touch(B, lv)
        if t is None or t < 20:
            continue
        p, s, nm = lv[0], lv[1], lv[2]
        cat, trig = classify(B, t, p, s)
        if cat is None:
            continue
        sess = V.session_of(B, B.m[t]) or "Other"
        yr = B.day[t].year
        cat_rows.append(dict(cat=cat, lvl=nm, sess=sess, yr=yr))
        for k, (j, d) in trig.items():
            a = B.atr[j]
            r = race(B, j, d, a)
            if r is not None:
                trig_rows.append(dict(trig=k, win=r, lvl=nm, sess=sess, yr=yr, costR=sp["base"] / (a * sp["pv"])))
    return pd.DataFrame(cat_rows), pd.DataFrame(trig_rows)


def main():
    rng = np.random.default_rng(21)
    for name, f in (("ES", "es_5m.parquet"), ("NQ", "nq_5m.parquet")):
        sp = V.MKTS[name]
        B = V.Bars(pd.read_parquet(os.path.join(sys.argv[1], f)), sp)
        B.atr = B.atr
        key = [lv for lv in levels(B) if B.day[lv[3]].year >= 2012]
        ctl = swings(B, rng, len(key))
        ck, tk = run(B, key, sp)
        cc, tc = run(B, ctl, sp)
        print(f"\n################ {name} -> {sp['micro']} · 5-min · first touches: key levels {len(ck):,} · control swings {len(cc):,}")
        print("\n  1) WHAT PRICE DOES AT THE LEVEL (share of first touches, next 12 bars)")
        print(f"     {'interaction':<22} {'key levels':>11} {'2012-21':>8} {'2022-26':>8} {'control':>8}")
        for c in CATS:
            a1 = (ck.cat == c).mean(); a2 = (ck[ck.yr <= 2021].cat == c).mean(); a3 = (ck[ck.yr >= 2022].cat == c).mean()
            print(f"     {c:<22} {100 * a1:10.1f}% {100 * a2:7.1f}% {100 * a3:7.1f}% {100 * (cc.cat == c).mean():7.1f}%")
        print("\n     by level type (key levels): " + " | ".join(
            f"{lv}: " + " ".join(f"{c[0]} {100 * (g.cat == c).mean():.0f}%" for c in CATS) for lv, g in ck.groupby("lvl")))
        print("     by session (key levels):    " + " | ".join(
            f"{ss}: " + " ".join(f"{c[0]} {100 * (g.cat == c).mean():.0f}%" for c in CATS) for ss, g in ck.groupby("sess")))
        print("\n  2) WHAT HAPPENS NEXT (real-time trigger -> +1 ATR the implied way before -1 ATR; random = 50%)")
        print(f"     {'trigger':<55} {'n':>6} {'win':>6} {'2012-21':>8} {'2022-26':>8} {'control':>8} {'E[R] gross':>10} {'E[R] net':>9}")
        for k, lab in zip(("T1", "T2", "T3", "T4", "T5"), TRIG):
            g, gc = tk[tk.trig == k], tc[tc.trig == k]
            if len(g) < 30:
                continue
            w = g.win.mean()
            er = 2 * w - 1
            print(f"     {lab:<55} {len(g):6d} {100 * w:5.1f}% {100 * g[g.yr <= 2021].win.mean():7.1f}% "
                  f"{100 * g[g.yr >= 2022].win.mean():7.1f}% {100 * gc.win.mean():7.1f}% {er:+10.3f} {er - g.costR.median():+9.3f}")
        print("\n     trigger win % by level type / session (key levels; n in brackets):")
        for k in ("T1", "T2", "T3", "T4", "T5"):
            g = tk[tk.trig == k]
            if len(g) < 30:
                continue
            parts = [f"{lv} {100 * x.win.mean():.0f}% ({len(x)})" for lv, x in g.groupby("lvl") if len(x) >= 40]
            parts2 = [f"{ss} {100 * x.win.mean():.0f}% ({len(x)})" for ss, x in g.groupby("sess") if len(x) >= 40]
            print(f"       {k}: " + " · ".join(parts) + "  ||  " + " · ".join(parts2))


if __name__ == "__main__":
    main()
