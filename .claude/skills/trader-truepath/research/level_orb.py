"""Key levels as context for the TruePath ORB (pre-registered Dec 12 2026).
Base: 09:00-10:00 range, opening-candle side, first break on that side 10:00-15:00, stop at the other edge, 3R, flat 15:55.
Levels at 10:00: prior-day RTH high/low (PD), overnight 18:00-09:30 high/low (ON), prior-week full-session high/low (PW).
  L1 room       : nearest level ahead of the entry >= 1R away (or none)
  L2 confluence : a key level within 0.25R of the breakout edge
  L3 level target: target = nearest level ahead if 1.5R-3R away, else 3R
  L4            : L1 + L3
Chosen on 2018-21 (net/DD, PF must improve), checked on 2022-26. Writes the per-day filter flags for the prop step.
Usage: python level_orb.py <data15_dir>"""
import math
import os
import statistics
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "smc_day"))
import smc_v2 as V  # noqa: E402
import tourney as T  # noqa: E402

RISK = 400.0


def weekly_levels(B, days):
    wk = defaultdict(lambda: [-1e18, 1e18])
    for D in days:
        key = pd.Timestamp(D.d).isocalendar()[:2]
        for i in D.ix:
            wk[key][0] = max(wk[key][0], B.H[i])
            wk[key][1] = min(wk[key][1], B.L[i])
    keys = sorted(wk)
    prev = {k2: wk[k1] for k1, k2 in zip(keys, keys[1:])}
    return {D.d: prev.get(pd.Timestamp(D.d).isocalendar()[:2]) for D in days}


def orb_trades(B, days, sp):
    pw = weekly_levels(B, days)
    out = []
    for D in days:
        if not D.full or D.prev is None:
            continue
        m = B.m
        rng = [i for i in D.ix if 540 <= m[i] < 600]
        on = [i for i in D.ix if m[i] >= 1080 or m[i] < 570]
        aft = [i for i in D.ix if 600 <= m[i] < 955]
        if len(rng) < 12 or not aft or not on:
            continue
        hi, lo = max(B.H[i] for i in rng), min(B.L[i] for i in rng)
        side = 1 if B.C[rng[-1]] > B.O[rng[0]] else -1 if B.C[rng[-1]] < B.O[rng[0]] else 0
        if side == 0 or hi <= lo:
            continue
        lv = [D.prev.h, D.prev.l, max(B.H[i] for i in on), min(B.L[i] for i in on)]
        if pw.get(D.d):
            lv += list(pw[D.d])
        fill = None
        for i in aft:
            if m[i] >= 900:
                break
            up, dn = B.H[i] >= hi, B.L[i] <= lo
            if up and dn:
                break
            if not (up or dn):
                continue
            if (1 if up else -1) != side:
                break
            fill = (i, max(hi, B.O[i]) if side == 1 else min(lo, B.O[i]))
            break
        if fill is None:
            continue
        i0, e = fill
        stop = lo if side == 1 else hi
        risk = abs(e - stop)
        edge = hi if side == 1 else lo
        ahead = [x for x in lv if (x - e) * side > 0]
        near = min(ahead, key=lambda x: abs(x - e)) if ahead else None
        room = abs(near - e) / risk if near is not None else float("inf")
        conf = any(abs(x - edge) <= 0.25 * risk for x in lv)

        def walk(tgt_pts):
            tp = e + side * tgt_pts
            for j in range(i0, B.n):
                if B.day[j] != D.d or B.m[j] + B.step > 955:
                    return B.O[j] if B.day[j] == D.d else B.C[j - 1]
                hs = B.L[j] <= stop if side == 1 else B.H[j] >= stop
                ht = (B.H[j] >= tp if side == 1 else B.L[j] <= tp) and j > i0
                if hs:
                    return (min(stop, B.O[j]) if side == 1 else max(stop, B.O[j])) if j > i0 else stop
                if ht:
                    return tp
            return B.C[-1]
        x3 = walk(3 * risk)
        lvl_t = abs(near - e) if (near is not None and 1.5 <= room <= 3.0) else 3 * risk
        xl = walk(lvl_t) if lvl_t != 3 * risk else x3
        q = int(RISK // (risk * sp["pv"] + sp["base"]))
        if q < 1:
            continue
        pn = lambda x: q * (side * (x - e) * sp["pv"] - sp["base"])  # noqa: E731
        out.append(dict(day=D.d, side=side, room=room, conf=conf, pnl3=pn(x3), pnlL=pn(xl)))
    return out


def stats(rows, key, a, b):
    x = [r[key] for r in rows if a <= r["day"].year <= b]
    if len(x) < 5:
        return None
    p = np.array(x)
    g, l = p[p > 0].sum(), -p[p < 0].sum()
    eq = np.cumsum(p)
    dd = (eq - np.maximum.accumulate(eq)).min()
    return dict(n=len(p), pf=g / l if l else float("nan"), net=p.sum(), dd=dd, rdd=p.sum() / -dd if dd < 0 else float("nan"),
                win=100 * (p > 0).mean())


def main():
    data = sys.argv[1]
    flags = {}
    for name, f in (("NQ", "nq_5m.parquet"), ("ES", "es_5m.parquet")):
        sp = V.MKTS[name]
        df = pd.read_parquet(os.path.join(data, f))
        B = V.Bars(df, sp)
        days = T.prep(B, df.volume.to_numpy(float))
        tr = orb_trades(B, days, sp)
        variants = {
            "BASE ORB (3R)": (lambda r: True, "pnl3"),
            "L1 room >= 1R": (lambda r: r["room"] >= 1.0, "pnl3"),
            "L2 confluence": (lambda r: r["conf"], "pnl3"),
            "L3 level target": (lambda r: True, "pnlL"),
            "L4 room + level target": (lambda r: r["room"] >= 1.0, "pnlL"),
            "(info) blocked: room < 1R": (lambda r: r["room"] < 1.0, "pnl3"),
            "(info) no confluence": (lambda r: not r["conf"], "pnl3"),
        }
        print(f"\n######## {name} -> {sp['micro']} · ORB with key-level context · $400 risk · after costs")
        res = {}
        for lab, (fn, key) in variants.items():
            rows = [dict(day=r["day"], v=r[key]) for r in tr if fn(r)]
            res[lab] = rows
            line = []
            for pl, a, b in (("2012-17", 2012, 2017), ("2018-21", 2018, 2021), ("2022-26", 2022, 2026)):
                s = stats(rows, "v", a, b)
                line.append(f"{pl}: n {s['n']:4d} win {s['win']:3.0f}% PF {s['pf']:.2f} net ${s['net']:+8,.0f} DD ${s['dd']:+7,.0f}" if s else f"{pl}: n/a")
            print(f"  {lab:<28} " + " | ".join(line))
        base_a = stats(res["BASE ORB (3R)"], "v", 2018, 2021)
        cands = {k: stats(v, "v", 2018, 2021) for k, v in res.items() if k[0] == "L"}
        better = {k: s for k, s in cands.items() if s and s["pf"] > base_a["pf"]}
        pick = max(better, key=lambda k: better[k]["rdd"]) if better else None
        print(f"  CHOSEN on 2018-21: {pick or 'none (no filter beats the base PF)'}")
        if pick:
            c = stats(res[pick], "v", 2022, 2026)
            b0 = stats(res["BASE ORB (3R)"], "v", 2022, 2026)
            print(f"  2022-26 check: {pick} PF {c['pf']:.2f} net/DD {c['rdd']:.1f}  vs base PF {b0['pf']:.2f} net/DD {b0['rdd']:.1f}"
                  f"  -> {'HOLDS' if c['pf'] > b0['pf'] else 'does not hold'}")
        if name == "NQ":
            for r in tr:
                flags[str(r["day"])] = dict(room=r["room"] >= 1.0, conf=r["conf"], side=r["side"])
    pd.DataFrame.from_dict(flags, orient="index").to_csv(os.path.join(HERE, "level_orb_flags_mnq.csv"))


if __name__ == "__main__":
    main()
