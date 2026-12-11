"""(1) Trades the v2.0 rules blocked: relax one sweep / break rule at a time and measure ONLY the extra trades it adds.
(2) Grade criteria re-test: each criterion, plus candidate new ones, in-sample (2022-24) and out-of-sample (2025-26) apart.
Usage: python missed_and_grades.py <bars_dir>"""
import os
import sys
from collections import defaultdict

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import smc_v2 as V  # noqa: E402

VARIANTS = [
    ("baseline v2.0", {}),
    ("deeper sweeps allowed (<= 1.5 ATR)", dict(MAX_DEPTH_ATR=1.5)),
    ("deeper sweeps allowed (<= 2.0 ATR)", dict(MAX_DEPTH_ATR=2.0)),
    ("slower reclaim (within 6 bars)", dict(SWEEP_BARS=6)),
    ("sweep-then-break re-anchored (stop beyond new extreme)", dict(FAIL_MODE="reanchor")),
    ("same level swept again (2 sweeps / level / day)", dict(RESWEEP=2)),
    ("pre-NY window 05:00-09:30 tradable", dict(EXTRA_WINDOWS=((300, 570, "Pre-NY"),))),
]
DEFAULTS = dict(MAX_DEPTH_ATR=1.0, SWEEP_BARS=3, FAIL_MODE="cancel", RESWEEP=1, EXTRA_WINDOWS=())
CELLS = (("IFVG", "T1", 2.0), ("IFVG", "T3", None), ("FVG", "T1", 2.0), ("FVG", "T3", None))


def run(B, cfg):
    for k, v in {**DEFAULTS, **cfg}.items():
        setattr(V, k, v)
    ev = V.key_levels(B)
    out = {}
    for entry, tm, R in CELLS:
        S = V.setups(B, ev, entry)
        out[(entry, tm, R)] = V.simulate(B, S, tm, R, V.MKTS[B.name])
    return out, len(ev)


def line(trs, sp):
    a = V.stats([t for t in trs if t["day"] <= V.IS_END], sp)
    b = V.stats([t for t in trs if t["day"] > V.IS_END], sp)
    f = lambda s: f"n {s['n']:4d} avg {s['avgR']:+.2f}R PF {s['pf']:.2f}" if s["n"] >= 2 else f"n {s['n']:4d}"  # noqa: E731
    return f"2022-24 {f(a)}  |  2025-26 {f(b)}"


def htf_trend(B):
    ema = pd.Series(B.C).ewm(span=600, adjust=False).mean().to_numpy()      # ~50 hours of 5-min bars
    return ema


for name, f in (("ES", "es_5m.parquet"), ("NQ", "nq_5m.parquet")):
    B = V.Bars(pd.read_parquet(os.path.join(sys.argv[1], f)), V.MKTS[name])
    B.name = name
    sp = V.MKTS[name]
    print(f"\n################ {name} (executed on {sp['micro']}) · 5-min · {B.t.iloc[0].date()} – {B.t.iloc[-1].date()}")
    base, nev0 = run(B, {})
    print("\n  PART 1 · trades the rules blocked (only the EXTRA trades each relaxation adds; per contract, after costs)")
    for lab, cfg in VARIANTS[1:]:
        res, nev = run(B, cfg)
        print(f"\n  {lab}  (sweeps {nev0:,} -> {nev:,})")
        for cell in CELLS:
            have = {(t["eb"], t["dir"]) for t in base[cell]}
            extra = [t for t in res[cell] if (t["eb"], t["dir"]) not in have]
            lost = len(base[cell]) - sum(1 for t in res[cell] if (t["eb"], t["dir"]) in have)
            print(f"    {cell[0]:<4} {cell[1]}{'' if cell[2] is None else ' 2R'}: extra trades {line(extra, sp)}"
                  f"{f'  (displaced {lost} baseline trades)' if lost else ''}")
    # PART 2: grade criteria
    print("\n  PART 2 · grade criteria re-test (baseline IFVG T1 2R + FVG T1 2R pooled; avg R when the criterion passes vs fails)")
    ema = htf_trend(B)
    trs = base[("IFVG", "T1", 2.0)] + base[("FVG", "T1", 2.0)]
    for t in trs:
        t["crit"]["NY session"] = t["sess"] == "New York"
        t["crit"]["wide ATR (>=1.5x)"] = t["atr_reg"] >= 1.5
        t["crit"]["HTF trend agrees"] = (B.C[t["eb"] - 1] - ema[t["eb"] - 1]) * t["dir"] > 0
        t["crit"]["IFVG entry"] = False
    for t in base[("IFVG", "T1", 2.0)]:
        t["crit"]["IFVG entry"] = True
    for crit in ("level", "time", "clean", "disp", "room", "discount", "NY session", "wide ATR (>=1.5x)", "HTF trend agrees",
                 "IFVG entry"):
        row = []
        for per, sel in (("2022-24", lambda t: t["day"] <= V.IS_END), ("2025-26", lambda t: t["day"] > V.IS_END)):
            y = V.stats([t for t in trs if sel(t) and t["crit"][crit]], sp)
            n_ = V.stats([t for t in trs if sel(t) and not t["crit"][crit]], sp)
            row.append(f"{per}: pass {y['avgR']:+.2f}R (n {y['n']}) vs fail {n_['avgR']:+.2f}R (n {n_['n']}) "
                       f"→ {'helps' if y['avgR'] - n_['avgR'] > 0.05 else 'hurts' if y['avgR'] - n_['avgR'] < -0.05 else 'flat'}")
        print(f"    {crit:<20} " + "  ·  ".join(row))
