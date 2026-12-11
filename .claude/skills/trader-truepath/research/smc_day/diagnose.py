"""Critical diagnosis of SMC v2 (5-min ES / NQ, all years; descriptive, used to choose what to TEST next, not to tune).
Usage: python diagnose.py <bars_dir>"""
import os, sys, statistics as st
from collections import defaultdict
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import smc_v2 as V  # noqa: E402

def pct(x): return f"{100 * x:.0f}%"

for name, f in (("ES", "es_5m.parquet"), ("NQ", "nq_5m.parquet")):
    B = V.Bars(pd.read_parquet(os.path.join(sys.argv[1], f)), V.MKTS[name]); sp = V.MKTS[name]
    ev = V.key_levels(B)
    print(f"\n################ {name}")
    # 1) Does the sweep itself predict reversal? Forward move from the reclaim close, in ATR, in the reversal direction
    rows = []
    for e in ev:
        i = e["tr"]
        if i + 25 >= B.n or np.isnan(B.atr[i]):
            continue
        a = B.atr[i]
        r = {h: e["dir"] * (B.C[i + h] - B.C[i]) / a for h in (6, 12, 24)}
        fav = e["dir"] * ((B.H[i + 1:i + 13].max() if e["dir"] == 1 else B.L[i + 1:i + 13].min()) - B.C[i]) / a
        adv = -e["dir"] * ((B.L[i + 1:i + 13].min() if e["dir"] == 1 else B.H[i + 1:i + 13].max()) - B.C[i]) / a
        rows.append(dict(sess=V.session_of(B, B.m[i]) or "other", lvl=e["name"][:2], r6=r[6], r12=r[12], r24=r[24],
                         back=(B.L[i + 1:i + 13].min() < e["ext"]) if e["dir"] == 1 else (B.H[i + 1:i + 13].max() > e["ext"]), fav=fav, adv=adv))
    d = pd.DataFrame(rows)
    # random baseline: same bars count, random bar, random direction
    rng = np.random.default_rng(1); idx = rng.integers(30, B.n - 30, 20000); dirs = rng.choice([-1, 1], 20000)
    rb = np.array([dirs[k] * (B.C[i + 12] - B.C[i]) / B.atr[i] for k, i in enumerate(idx) if not np.isnan(B.atr[i])])
    print(f"1 SWEEP EDGE · {len(d)} reclaimed sweeps · move in the REVERSAL direction after the reclaim close (ATR units):")
    print(f"   +6 bars {d.r6.mean():+.3f} · +12 bars {d.r12.mean():+.3f} · +24 bars {d.r24.mean():+.3f}  (random bar, random side: {rb.mean():+.3f})")
    print(f"   price takes out the sweep extreme within 12 bars (sweep fails): {pct(d.back.mean())}")
    print(f"   max favourable vs max adverse excursion in 12 bars: {d.fav.mean():.2f} vs {d.adv.mean():.2f} ATR")
    for k, g in d.groupby("sess"):
        print(f"     session {k:<9} n {len(g):5d} · +12 bars {g.r12.mean():+.3f} ATR · sweep fails {pct(g.back.mean())}")
    for k, g in d.groupby("lvl"):
        print(f"     level   {k:<9} n {len(g):5d} · +12 bars {g.r12.mean():+.3f} ATR · sweep fails {pct(g.back.mean())}")
    # 2-4) trades: IFVG + FVG + CONT at 2R
    trs = []
    for entry in ("IFVG", "FVG", "CONT"):
        trs += V.simulate(B, V.setups(B, ev, entry), "T1", 2.0, sp)
    # day trend: RTH open -> close of the trade's day
    o, c = {}, {}
    for i in np.where((B.m >= 570) & (B.m < 960))[0]:
        o.setdefault(B.day[i], B.O[i]); c[B.day[i]] = B.C[i]
    dayatr = {}
    for i in np.where(B.m == 955)[0]:
        dayatr[B.day[i]] = B.atr[i] * 8
    print(f"\n2 WRONG SIDE · {len(trs)} trades (IFVG + FVG + continuation, 2R)")
    tdy = defaultdict(list)
    for t in trs:
        mv = (c.get(t["day"], np.nan) - o.get(t["day"], np.nan))
        big = abs(mv) >= dayatr.get(t["day"], np.inf)
        k = "trend day, trade WITH it" if big and np.sign(mv) == t["dir"] else "trend day, trade AGAINST it" if big else "normal day"
        tdy[k].append(t)
    for k, g in tdy.items():
        s = V.stats(g, sp)
        print(f"   {k:<28} n {s['n']:4d} · win {s['win']:3.0f}% · avg {s['avgR']:+.2f} R")
    lon = defaultdict(list)
    for t in trs:
        lon["long" if t["dir"] == 1 else "short"].append(t)
    for k, g in lon.items():
        s = V.stats(g, sp); print(f"   {k:<28} n {s['n']:4d} · win {s['win']:3.0f}% · avg {s['avgR']:+.2f} R")
    # 3) exits: MFE / MAE in R
    mfe, stopped_after_1r, stopped_then_target, flat, flatp = [], 0, 0, 0, []
    for t in trs:
        e, r, dr = t["entry"], t["risk"], t["dir"]
        seg = slice(t["eb"], t["xb"] + 1)
        best = (B.H[seg].max() - e) / r if dr == 1 else (e - B.L[seg].min()) / r
        mfe.append(best)
        if abs(t["exit"] - t["stop"]) < 1e-9 or dr * (t["exit"] - t["stop"]) <= 1e-9:
            if best >= 1: stopped_after_1r += 1
            j = t["xb"]; end = j
            while end < B.n and B.day[end] == t["day"] and B.m[end] < 955: end += 1
            if end > j and ((B.H[j:end].max() >= t["tgt"]) if dr == 1 else (B.L[j:end].min() <= t["tgt"])): stopped_then_target += 1
        elif abs(t["exit"] - t["tgt"]) > 1e-9:
            flat += 1; flatp.append(V.net(t, sp) / (t["risk"] * sp["pv"] + sp["base"]))
    nstop = sum(1 for t in trs if dr * 0 == 0 and (abs(t["exit"] - t["stop"]) < 1e-9 or t["dir"] * (t["exit"] - t["stop"]) <= 1e-9))
    print(f"\n3 EXITS · stopped {nstop} · of those, reached +1R first: {stopped_after_1r} ({pct(stopped_after_1r / max(nstop, 1))}) · "
          f"target hit later the same day: {stopped_then_target} ({pct(stopped_then_target / max(nstop, 1))})")
    print(f"   flat at 15:55: {flat} trades, avg {np.mean(flatp):+.2f} R · median MFE {st.median(mfe):.2f} R · reached 1R {pct(np.mean([m >= 1 for m in mfe]))} · reached 2R {pct(np.mean([m >= 2 for m in mfe]))}")
    # 4) costs
    cr = [sp["base"] / (t["risk"] * sp["pv"]) for t in trs]
    small = [t for t in trs if sp["base"] / (t["risk"] * sp["pv"]) > 0.10]
    print(f"\n4 COSTS · round-trip cost / risk: median {pct(st.median(cr))} · trades where cost > 10% of risk: {len(small)} "
          f"(avg {V.stats(small, sp)['avgR']:+.2f} R) vs rest avg {V.stats([t for t in trs if t not in small], sp)['avgR']:+.2f} R")
    bysess = defaultdict(list)
    for t in trs: bysess[t["sess"]].append(sp["base"] / (t["risk"] * sp["pv"]))
    print("   cost / risk by session: " + " · ".join(f"{k} {pct(st.median(v))}" for k, v in bysess.items()))
