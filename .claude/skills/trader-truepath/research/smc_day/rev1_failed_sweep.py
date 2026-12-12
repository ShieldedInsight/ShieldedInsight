"""Revision 1 (pre-registered Dec 12 2026): FAILED-SWEEP BREAKOUT, New York session.
A reclaimed sweep (v2 rules) whose extreme is then taken out by a CLOSE within 12 bars -> enter in the breakout direction at the
next bar's open. Stop beyond the reclaim candle (min 0.5 ATR, tick-rounded), target 2R, flat 15:55, 1 NY trade per day.
Judged on 2012-2021 (never used by any SMC test) and 2022-2026. Pass: PF >= 1.2 in both, and stress-cost PF > 1.
Comparison: the current reversal entries (IFVG / FVG / continuation, NY only) on the same periods.
Usage: python rev1_failed_sweep.py <data15_dir>"""
import os
import sys
from collections import defaultdict

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import smc_v2 as V  # noqa: E402

FAIL_BARS = 12
PERIODS = (("2012-16", 2012, 2016), ("2017-21", 2017, 2021), ("2012-21 (clean)", 2012, 2021), ("2022-26", 2022, 2026))


def in_ny(B, m):
    return any(a <= m < b for a, b in B.spec["ny"])


def failed_sweep_setups(B, events):
    out = []
    for e in events:
        tr, rev = e["tr"], e["dir"]          # rev = reversal direction the old strategy traded
        brk = -rev                           # breakout direction
        stopref = B.L[tr] if brk == 1 else B.H[tr]
        for j in range(tr + 1, min(tr + 1 + FAIL_BARS, B.n)):
            if B.day[j] != B.day[tr]:
                break
            if (brk == 1 and B.C[j] > e["ext"]) or (brk == -1 and B.C[j] < e["ext"]):
                if in_ny(B, B.m[j]):
                    out.append(dict(arm=j, dir=brk, limit=1e12 * brk, inval=-1e12 * brk, ext=stopref, name=e["name"],
                                    t0=e["t0"], tr=j, level=e["level"], gbar=j, disp=False, clean=False, opp=[],
                                    stopref=stopref, gap=(e["level"], e["ext"]), kind="FAILED_SWEEP"))
                break
    return out


def show(lab, trs, sp):
    row = []
    for plab, a, b in PERIODS:
        sub = [t for t in trs if a <= t["day"].year <= b]
        s, ss = V.stats(sub, sp), V.stats(sub, sp, "stress")
        row.append(f"{plab}: n {s['n']:4d} win {s['win']:3.0f}% avg {s['avgR']:+.2f}R PF {s['pf']:.2f} (stress {ss['pf']:.2f})")
    print(f"  {lab}")
    for x in row:
        print(f"      {x}")
    return {plab: (V.stats([t for t in trs if a <= t["day"].year <= b], sp),
                   V.stats([t for t in trs if a <= t["day"].year <= b], sp, "stress")) for plab, a, b in PERIODS}


def main():
    data = sys.argv[1]
    for name, f in (("ES", "es_5m.parquet"), ("NQ", "nq_5m.parquet")):
        sp = V.MKTS[name]
        B = V.Bars(pd.read_parquet(os.path.join(data, f)), sp)
        ev = V.key_levels(B)
        print(f"\n######## {name} -> {sp['micro']} · 5-min · {B.t.iloc[0].date()} – {B.t.iloc[-1].date()} · {len(ev):,} reclaimed sweeps")
        fs = V.simulate(B, failed_sweep_setups(B, ev), "T1", 2.0, sp)
        fs = [t for t in fs if t["sess"] == "New York"]
        r = show("REVISION 1: failed-sweep breakout", fs, sp)
        base = []
        for entry in ("IFVG", "FVG", "CONT"):
            base += [t for t in V.simulate(B, V.setups(B, ev, entry), "T1", 2.0, sp) if t["sess"] == "New York"]
        show("current reversals (NY)", base, sp)
        yrs = defaultdict(float)
        for t in fs:
            yrs[t["day"].year] += V.net(t, sp)
        print("  revision 1 by year ($ per contract): " + " · ".join(f"{y} {v:+,.0f}" for y, v in sorted(yrs.items())))
        a, b = r["2012-21 (clean)"], r["2022-26"]
        ok = a[0]["pf"] >= 1.2 and b[0]["pf"] >= 1.2 and a[1]["pf"] > 1 and b[1]["pf"] > 1
        print(f"  VERDICT revision 1 on {name}: {'PASS' if ok else 'FAIL'} (PF {a[0]['pf']:.2f} 2012-21, {b[0]['pf']:.2f} 2022-26; "
              f"stress {a[1]['pf']:.2f} / {b[1]['pf']:.2f})")


if __name__ == "__main__":
    main()
