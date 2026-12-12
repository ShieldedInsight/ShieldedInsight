"""Revision 1 sensitivity: failed-sweep breakout trigger window n = 1..25 bars after the reclaim (everything else as test 1).
Usage: python rev1_nbars.py <data15_dir>"""
import os, sys
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import smc_v2 as V  # noqa: E402
import rev1_failed_sweep as R1  # noqa: E402

for name, f in (("ES", "es_5m.parquet"), ("NQ", "nq_5m.parquet")):
    sp = V.MKTS[name]
    B = V.Bars(pd.read_parquet(os.path.join(sys.argv[1], f)), sp)
    ev = V.key_levels(B)
    print(f"\n######## {name} -> {sp['micro']} · failed-sweep breakout, NY, 2R · PF by trigger window n (stress PF in brackets)")
    print("   n |   2012-21 (clean)              |   2022-26                      | pass")
    npass = 0
    for n in range(1, 26):
        R1.FAIL_BARS = n
        trs = [t for t in V.simulate(B, R1.failed_sweep_setups(B, ev), "T1", 2.0, sp) if t["sess"] == "New York"]
        a = [t for t in trs if 2012 <= t["day"].year <= 2021]; b = [t for t in trs if t["day"].year >= 2022]
        sa, sb, ta, tb = V.stats(a, sp), V.stats(b, sp), V.stats(a, sp, "stress"), V.stats(b, sp, "stress")
        ok = sa["pf"] >= 1.2 and sb["pf"] >= 1.2 and ta["pf"] > 1 and tb["pf"] > 1
        npass += ok
        print(f"  {n:2d} | n {sa['n']:4d} avg {sa['avgR']:+.2f}R PF {sa['pf']:.2f} ({ta['pf']:.2f}) | "
              f"n {sb['n']:4d} avg {sb['avgR']:+.2f}R PF {sb['pf']:.2f} ({tb['pf']:.2f}) | {'PASS' if ok else '-'}")
    print(f"  windows passing: {npass} of 25")
