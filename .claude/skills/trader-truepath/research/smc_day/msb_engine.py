"""New SMC engine: "Market Structure Break & OB Probability Toolkit [LuxAlgo]" (CC BY-NC-SA 4.0, (c) LuxAlgo) ported
bar for bar for research, then two pre-registered strategies (Dec 12 2026):
  S1 MSB momentum : enter in the MSB direction at the next bar's open, stop 1 tick beyond the OB (min 0.5 ATR), 2R.
  S2 OB retest    : limit at the OB's near edge for 24 bars (a close through the OB cancels), stop beyond the OB, 2R.
Sessions / limits / flat as SMC v2. Judged on 2012-21 (clean) and 2022-26; pass = PF >= 1.2 in both, stress PF > 1.
Usage: python msb_engine.py <data15_dir>"""
import os
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import smc_v2 as V  # noqa: E402

PIVOT, ZTH = 7, 0.5


def msb_events(df):
    o, h, l_, c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    v = df["volume"].to_numpy(float)
    n = len(c)
    chg = np.r_[np.nan, np.diff(c)]
    s = pd.Series(chg)
    z = ((s - s.rolling(50).mean()) / s.rolling(50).std(ddof=0)).to_numpy()
    vs = pd.Series(v)
    # ta.percentrank(volume, 100): % of the previous 100 values <= current
    vr = vs.rolling(101).apply(lambda w: 100.0 * (w[:-1] <= w[-1]).sum() / 100.0, raw=True).to_numpy()
    lastPh = lastPl = np.nan
    ev = []
    P = PIVOT
    for i in range(2 * P, n):
        k = i - P
        if h[k] > h[k - P:k].max() and h[k] >= h[k + 1:i + 1].max():
            lastPh = h[k]
        if l_[k] < l_[k - P:k].min() and l_[k] <= l_[k + 1:i + 1].min():
            lastPl = l_[k]
        if np.isnan(z[i]):
            continue
        bull = not np.isnan(lastPh) and c[i] > lastPh and c[i - 1] <= lastPh and z[i] > ZTH
        bear = not np.isnan(lastPl) and c[i] < lastPl and c[i - 1] >= lastPl and z[i] < -ZTH
        if bull or bear:
            ob = 0
            for j in range(1, 11):
                if (bull and c[i - j] < o[i - j]) or (bear and c[i - j] > o[i - j]):
                    ob = j
                    break
            top, bot = h[i - ob], l_[i - ob]
            score = min(100.0, abs(z[i]) * 20 + (0 if np.isnan(vr[i]) else vr[i]) * 0.5)
            ev.append(dict(i=i, dir=1 if bull else -1, top=top, bot=bot, score=score, hpz=score > 80, z=z[i]))
            if bull:
                lastPh = np.nan
            else:
                lastPl = np.nan
    return ev


def make_setups(B, ev, mode):
    out = []
    for e in ev:
        d, i = e["dir"], e["i"]
        stopref = e["bot"] if d == 1 else e["top"]
        if mode == "S1":
            lim, inval = 1e12 * d, -1e12 * d
        else:
            lim, inval = (e["top"], e["bot"]) if d == 1 else (e["bot"], e["top"])
        out.append(dict(arm=i, dir=d, limit=lim, inval=inval, ext=stopref, name="MSB", t0=i, tr=i, level=stopref, gbar=i,
                        disp=e["hpz"], clean=False, opp=[], stopref=stopref, gap=(e["bot"], e["top"]), kind=mode,
                        score=e["score"], hpz=e["hpz"]))
    return out


def fmt(s):
    return f"n {s['n']:4d} win {s['win']:3.0f}% avg {s['avgR']:+.2f}R PF {s['pf']:.2f}" if s["n"] >= 2 else f"n {s['n']:4d}"


def main():
    data = sys.argv[1]
    for name, f in (("ES", "es_5m.parquet"), ("NQ", "nq_5m.parquet")):
        sp = V.MKTS[name]
        df = pd.read_parquet(os.path.join(data, f))
        B = V.Bars(df, sp)
        ev = msb_events(df)
        print(f"\n######## {name} -> {sp['micro']} · 5-min · {B.t.iloc[0].date()} – {B.t.iloc[-1].date()} · {len(ev):,} MSBs "
              f"({sum(e['hpz'] for e in ev):,} HPZ, score > 80)")
        # indicator's own 'Reliability' = share of OBs later mitigated
        for mode, fb in (("S1", 6), ("S2", 24)):
            V.FILL_BARS = fb
            S = make_setups(B, ev, mode)
            hpz_by_arm = {s["arm"]: s for s in S}
            trs = V.simulate(B, S, "T1", 2.0, sp)
            for t in trs:
                src = None
                for k in range(t["eb"] - 1, max(t["eb"] - fb - 2, 0), -1):
                    if k in hpz_by_arm and hpz_by_arm[k]["dir"] == t["dir"]:
                        src = hpz_by_arm[k]
                        break
                t["hpz"] = bool(src and src["hpz"])
                t["score"] = src["score"] if src else np.nan
            a = [t for t in trs if 2012 <= t["day"].year <= 2021]
            b = [t for t in trs if t["day"].year >= 2022]
            sa, sb = V.stats(a, sp), V.stats(b, sp)
            ta, tb = V.stats(a, sp, "stress"), V.stats(b, sp, "stress")
            lab = "S1 MSB momentum (market)" if mode == "S1" else "S2 OB retest (limit)"
            print(f"  {lab}")
            print(f"    2012-21 (clean) {fmt(sa)} (stress PF {ta['pf']:.2f})   |   2022-26 {fmt(sb)} (stress PF {tb['pf']:.2f})")
            for flag in (True, False):
                xa = [t for t in a if t["hpz"] == flag]
                xb = [t for t in b if t["hpz"] == flag]
                print(f"      {'HPZ (score > 80)' if flag else 'normal OB':<17} 2012-21 {fmt(V.stats(xa, sp))}   |   2022-26 {fmt(V.stats(xb, sp))}")
            for sess in ("Asia", "London", "New York"):
                xa = [t for t in a if t["sess"] == sess]
                xb = [t for t in b if t["sess"] == sess]
                print(f"      {sess:<17} 2012-21 {fmt(V.stats(xa, sp))}   |   2022-26 {fmt(V.stats(xb, sp))}")
            yrs = defaultdict(float)
            for t in trs:
                yrs[t["day"].year] += V.net(t, sp)
            print("      by year ($/contract): " + " · ".join(f"{y} {v:+,.0f}" for y, v in sorted(yrs.items()) if y >= 2012))
            ok = sa["pf"] >= 1.2 and sb["pf"] >= 1.2 and ta["pf"] > 1 and tb["pf"] > 1
            print(f"    VERDICT {mode} {name}: {'PASS' if ok else 'FAIL'}")
        # random-entry control for S1: same number of trades at random NY bars, random side, same stop distance logic
        V.FILL_BARS = 6


if __name__ == "__main__":
    main()
