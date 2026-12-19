"""Robust-core check (Dec 19 2026). Setups A (ORB v2.0, walk-forward ML) and K (Keltner) were the only ones with PF > 1
in all three periods in the walk-forward phase book. Two variants vs the phase defaults, account rules off and Select
150K evaluations. NOTE: the A/K choice used all three periods, so this is a robustness screen, not an out-of-sample test."""
import os, sys
os.environ["ML_MODE"] = "wf"
import phases_backtest as P
data = sys.argv[1]
dd = os.path.join(P.HERE, "data_days")
rd = lambda f: {x.strip() for x in open(os.path.join(dd, f)) if x.strip()}
cal = dict(cpi=rd("cpi_dates.txt"), nfp=rd("nfp_dates_checked.txt"))
books = {"Core A+K every day": {"NQ": {"VOLATILE": "AK", "TRENDING": "AK", "CHOPPY": "AK"}, "ES": {}},
         "Core A+K on VOLATILE days only": {"NQ": {"VOLATILE": "AK", "TRENDING": "", "CHOPPY": ""}, "ES": {}},
         "Phases + core (A,K added to every phase)": {"NQ": {"VOLATILE": "ABNDKW", "TRENDING": "DEAK", "CHOPPY": "BEGAK"}, "ES": {}}}
for name, b in books.items():
    for mode in ("OFF", "EVAL"):
        P.run.last_book = {}
        T, Dd, acc = P.run("NQ", b, mode, data, cal)
        P.report(name + " [walk-forward ML]", T, Dd, acc, "NQ")
