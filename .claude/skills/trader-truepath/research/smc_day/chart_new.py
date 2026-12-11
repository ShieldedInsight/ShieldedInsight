"""Charts of the new entries (continuation, FVG / IFVG break & reclaim) on ES 5-min, straight from smc_v2.
Usage: python chart_new.py <bars_dir> <out_dir>"""
import os, sys, random
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import smc_v2 as V  # noqa: E402
import charts as CH  # noqa: E402

data, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
B = V.Bars(pd.read_parquet(os.path.join(data, "es_5m.parquet")), V.MKTS["ES"]); sp = V.MKTS["ES"]
B.atr = B.atr  # charts.py expects these fields
ev = V.key_levels(B)
CH.MK, CH.MK_NAME = sp, "MES"
CH.MK = dict(pv=sp["pv"], base=sp["base"])
rnd = random.Random(7)
desc = {"CONT": "Continuation: gap never retested, close above / below the high / low since the gap -> market entry; stop beyond the gap",
        "FVG_RECLAIM": "FVG break & reclaim: close through the gap's far edge, then a close back beyond its near edge -> market entry; stop beyond the break",
        "IFVG_RECLAIM": "IFVG break & reclaim: the inverted gap fails, then is reclaimed -> market entry; stop beyond the break"}
for entry in ("CONT", "FVG_RECLAIM", "IFVG_RECLAIM"):
    tr = V.simulate(B, V.setups(B, ev, entry), "T1", 2.0, sp)
    pick = sorted(rnd.sample(tr, 2), key=lambda t: t["eb"])
    for k, t in enumerate(pick, 1):
        s = t["setup"] = next(x for x in V.setups(B, [e for e in ev if e["t0"] <= t["eb"] and e["tr"] >= t["eb"] - 40], entry)
                              if x["arm"] < t["eb"] <= x["arm"] + 1 and x["dir"] == t["dir"])
        t["name"], t["qty"], t["R"] = s["name"], V.qty(t, sp, 900), 2.0
        CH.ENTRY = entry
        g = "A" if t["crit"]["level"] and t["atr_reg"] >= 1.5 else "B/C"
        how = "target" if abs(t["exit"] - t["tgt"]) < 1e-9 else "stop" if t["dir"] * (t["exit"] - t["stop"]) <= 1e-9 else "15:55 flat"
        steps = [f"1  Sweep: {B.t.iloc[s['t0']]:%H:%M} {'below' if t['dir'] == 1 else 'above'} {s['name']} {s['level']:.2f} "
                 f"(extreme {s['ext']:.2f}); reclaimed {B.t.iloc[s['tr']]:%H:%M}. Session {t['sess']} · grade {g}.",
                 f"2  {desc[entry]}.",
                 f"   Gap {min(s['gap']):.2f}-{max(s['gap']):.2f} (formed {B.t.iloc[s['gbar']]:%H:%M}); signal bar {B.t.iloc[s['arm']]:%H:%M}.",
                 f"3  Entry {B.t.iloc[t['eb']]:%H:%M} at {t['entry']:.2f} · stop {t['stop']:.2f} · target 2R {t['tgt']:.2f} · risk {t['risk']:.2f} pts.",
                 f"4  Exit {B.t.iloc[t['xb']]:%H:%M} at {t['exit']:.2f} ({how})."]
        CH.chart_trade(B, t, f"{entry} {k} · {'LONG' if t['dir'] == 1 else 'SHORT'} · {how}", steps, os.path.join(out, f"{entry.lower()}_{k}.png"), 5)
        print(entry, k, B.t.iloc[s["t0"]], s["name"], how, round(t["pts"], 2))
