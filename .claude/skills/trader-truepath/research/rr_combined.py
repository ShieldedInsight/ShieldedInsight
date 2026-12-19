"""Combined check of the two target changes that passed rr_study.py: E 1.5R -> 3R and D time exit -> 3R (Dec 19 2026)."""
import importlib, os, sys
import numpy as np, pandas as pd
data = sys.argv[1]
os.environ["ML_MODE"] = "wf"
BOOKS = {"PHASES": {"NQ": {"VOLATILE": "ABNDKW", "TRENDING": "DE", "CHOPPY": "BEG"}, "ES": {}}}
for label, env in (("current", {}), ("E 3R + D 3R", {"E_R": "3", "D_R": "3"})):
    for k in ("E_R", "D_R"):
        os.environ.pop(k, None)
    os.environ.update(env)
    import phases_backtest as P
    importlib.reload(P)
    dd = os.path.join(P.HERE, "data_days")
    rd = lambda f: {x.strip() for x in open(os.path.join(dd, f)) if x.strip()}
    cal = dict(cpi=rd("cpi_dates.txt"), nfp=rd("nfp_dates_checked.txt"))
    for mode in ("OFF", "EVAL"):
        P.run.last_book = {}
        T, D, acc = P.run("NQ", BOOKS["PHASES"], mode, data, cal)
        P.report(f"PHASES, {label}", T, D, acc, "NQ")
