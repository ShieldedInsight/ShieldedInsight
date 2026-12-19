"""Re-run the phase-playbook and always-on backtests with walk-forward ML decisions for setup A (Dec 19 2026)."""
import os, sys
os.environ["ML_MODE"] = "wf"
import phases_backtest as P
data = sys.argv[1]
dd = os.path.join(P.HERE, "data_days")
rd = lambda f: {x.strip() for x in open(os.path.join(dd, f)) if x.strip()}
cal = dict(cpi=rd("cpi_dates.txt"), nfp=rd("nfp_dates_checked.txt"))
books = {"Phases v2.0 defaults": P.PLAYBOOKS["Phases v2.0 (as built)"],
         "Phases chosen on 2018-21 only": {"NQ": {"VOLATILE": "ABNDKW", "TRENDING": "DE", "CHOPPY": "BEWG"}, "ES": {}},
         "Always-on A + B + C": P.PLAYBOOKS["Always-on book (A + B + C every day)"]}
for name, b in books.items():
    for mode in ("OFF", "EVAL"):
        P.run.last_book = {}
        T, Dd, acc = P.run("NQ", b, mode, data, cal)
        P.report(name + " [walk-forward ML]", T, Dd, acc, "NQ")
        if mode == "OFF":
            Dd.to_csv(os.path.join(P.HERE, f"wf_daily_{name.split()[0].lower()}_{'honest' if '2018-21' in name else 'default'}.csv"))
