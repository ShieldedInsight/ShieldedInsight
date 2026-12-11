"""Random audit sample: 10 long + 10 short trades from the engine (5 NQ 5-min FVG + 5 ES 3-min IFVG per side), seeded.
Usage: python sample_charts.py <bars_dir> <out_dir>"""
import os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import charts as CH  # noqa: E402
import smc_day as D  # noqa: E402
import smc_lab  # noqa: E402

data, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
rnd = random.Random(20261211)
rows = []
for f, tf, entry, mkn, R in (("nq", 5, "FVG", "MNQ", 2.0), ("es", 3, "IFVG", "MES", 3.0)):
    B = D.Bars(os.path.join(data, f"{f}_{tf}m.parquet"))
    ev = D.key_levels(B)
    S = smc_lab.smc(B.O, B.H, B.L, B.C)
    tr = D.simulate(B, D.setups(B, ev, entry, False, S["brk"]), R, D.MKT[mkn])
    CH.MK, CH.MK_NAME, CH.ENTRY = D.MKT[mkn], mkn, entry
    for side, nm in ((1, "long"), (-1, "short")):
        pool = [t for t in tr if t["dir"] == side]
        for k, t in enumerate(sorted(rnd.sample(pool, 5), key=lambda t: t["eb"]), 1):
            s = t["setup"]
            seg = slice(s["t0"], t["eb"])
            err = (B.H[seg].max() >= t["stop"]) if side == -1 else (B.L[seg].min() <= t["stop"])
            how = "target" if abs(t["exit"] - t["tgt"]) < 1e-9 else "stop" if side * (t["exit"] - t["stop"]) <= 1e-9 else "15:55 flat"
            name = f"{nm}_{mkn}_{entry}_{k}.png"
            title = f"{nm.upper()} {k} · {entry} · {'sell' if side == 1 else 'buy'}-side sweep of {s['name']} · {how}"
            CH.chart_trade(B, t, title, CH.steps_for(t, B), os.path.join(out, name), tf)
            pnl = t["qty"] * (t["pts"] * D.MKT[mkn]["pv"] - D.MKT[mkn]["base"])
            rows.append((nm, mkn, entry, f"{B.t.iloc[s['t0']]:%Y-%m-%d %H:%M}", s["name"], how, round(pnl), "STOP-INSIDE-RANGE" if err else "ok", name))
for r in sorted(rows, key=lambda r: (r[0], r[1])):
    print(" | ".join(str(x) for x in r))
