"""Core A+K (VOLATILE days only), walk-forward ML: risk x1.0 / x1.5 / x2.0 on Select 150K evaluations (Dec 19 2026)."""
import os, sys
os.environ["ML_MODE"] = "wf"
import phases_backtest as P
data = sys.argv[1]
dd = os.path.join(P.HERE, "data_days")
rd = lambda f: {x.strip() for x in open(os.path.join(dd, f)) if x.strip()}
cal = dict(cpi=rd("cpi_dates.txt"), nfp=rd("nfp_dates_checked.txt"))
book = {"NQ": {"VOLATILE": "AK", "TRENDING": "", "CHOPPY": ""}, "ES": {}}
base = dict(P.RISK)
for m in (1.5, 2.0):
    P.RISK.update({k: v * m for k, v in base.items()})
    P.run.last_book = {}
    T, Dd, acc = P.run("NQ", book, "EVAL", data, cal)
    P.report(f"Core A+K VOLATILE only, risk x{m} (A ${base['A']*m:.0f}, K ${base['K']*m:.0f})", T, Dd, acc, "NQ")
