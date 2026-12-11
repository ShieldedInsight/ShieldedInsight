"""New entries: FVG break & reclaim, IFVG break & reclaim, continuation; vs the v2.0 FVG / IFVG entries. ES and NQ 5-min.
Usage: python study_reclaim.py <bars_dir>"""
import os, sys
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import smc_v2 as V  # noqa: E402

def fmt(s):
    return f"n {s['n']:4d} win {s['win']:3.0f}% avg {s['avgR']:+.2f}R PF {s['pf']:.2f}" if s["n"] >= 2 else f"n {s['n']:4d}"

for name, f in (("ES", "es_5m.parquet"), ("NQ", "nq_5m.parquet")):
    B = V.Bars(pd.read_parquet(os.path.join(sys.argv[1], f)), V.MKTS[name]); sp = V.MKTS[name]
    ev = V.key_levels(B)
    print(f"\n######## {name} -> {sp['micro']} · 5-min · {B.t.iloc[0].date()} – {B.t.iloc[-1].date()}")
    for entry in ("FVG", "IFVG", "FVG_RECLAIM", "IFVG_RECLAIM", "CONT"):
        S = V.setups(B, ev, entry)
        for tm, R in (("T1", 2.0), ("T3", None)):
            tr = V.simulate(B, S, tm, R, sp)
            is_ = [t for t in tr if t["day"] <= V.IS_END]; oos = [t for t in tr if t["day"] > V.IS_END]
            gA = lambda t: t["crit"]["level"] and t["atr_reg"] >= 1.5  # noqa: E731
            st = V.stats(oos, sp, "stress")
            print(f"  {entry:<12} {tm}{' 2R' if R else '   '} | 2022-24 {fmt(V.stats(is_, sp))} | 2025-26 {fmt(V.stats(oos, sp))} (stress PF {st['pf']:.2f})"
                  f" | grade A: {fmt(V.stats([t for t in is_ if gA(t)], sp))} / {fmt(V.stats([t for t in oos if gA(t)], sp))}"
                  f" | sessions A/L/NY {sum(t['sess']=='Asia' for t in tr)}/{sum(t['sess']=='London' for t in tr)}/{sum(t['sess']=='New York' for t in tr)}")
