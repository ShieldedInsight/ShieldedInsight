"""Prop fitment, round 3: fixed risk R, halved when the cushion (balance - floor) falls below a threshold; never below $200.
Near-miss candidates only; same requirements and stress tests as prop_fit.py. Usage: python prop_fit3.py <data15_dir>"""
import os, random, statistics, sys
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "smc_day"))
import prop_fit as P, tourney2 as T2  # noqa: E402

def mc(base400, acct, R, thr, runs=4000, seed=7, horizon=150, block=5):
    rnd = random.Random(seed); n = len(base400)
    res = dict(p=0, f=0, o=0, dtp=[], paid=0, dpay=[], usd=0.0)
    for _ in range(runs):
        seq = []
        while len(seq) < 2 * horizon:
            j = rnd.randrange(0, n - block); seq += base400[j:j + block]
        def step(bal, floor, x400):
            risk = R if (bal - floor) >= thr else max(200.0, R / 2)
            return x400 * risk / 400.0
        bal = peak = 0.0; floor, ok, traded = -acct["dd"], None, 0
        for k in range(horizon):
            x = step(bal, floor, seq[k]); bal += x; traded += x != 0; peak = max(peak, bal)
            if bal <= floor: ok = False; break
            floor = min(peak - acct["dd"], 0.0)
            if bal >= acct["target"] and traded >= 3: ok = True; break
        if ok is None: res["o"] += 1; continue
        if not ok: res["f"] += 1; continue
        res["p"] += 1; res["dtp"].append(k + 1)
        bal = peak = 0.0; floor, wins = -acct["dd"], 0
        for k2 in range(k + 1, 2 * horizon):
            x = step(bal, floor, seq[k2]); bal += x
            if bal <= floor: break
            wins += x >= acct["win"]; peak = max(peak, bal); floor = min(peak - acct["dd"], 0.0)
            if wins >= 5 and bal > 0 and 0.5 * bal >= 250:
                res["paid"] += 1; res["dpay"].append(k2 + 1); res["usd"] += min(0.5 * bal, 5000); break
    r = runs
    return dict(pass_=res["p"] / r, fail=res["f"] / r, open=res["o"] / r, med=statistics.median(res["dtp"]) if res["dtp"] else float("inf"),
                paid=res["paid"] / r, medpay=statistics.median(res["dpay"]) if res["dpay"] else float("inf"), ev=res["usd"] / r - 80.0)

data = sys.argv[1]
B, days, ctx, sp = T2.build(data, "NQ")
nr4 = [r for D in days if D.full for r in [P.OLD["NR4 + 30-min ORB (2R)"](B, D, sp, ctx)] if r]
orb = pd.read_csv(os.path.join(HERE, "orb_variants_daily.csv"), parse_dates=["day"]).set_index("day")["C"]; orb.index = [d.date() for d in orb.index]
cal = [d for d in orb.index if d.year >= 2018]
pools = {"base": [d for d in cal if d.year >= 2022], "a": [d for d in cal if d.year <= 2021]}
def ser(lab, cal_, slip=0):
    v = [orb[d] - (3.0 if slip and orb[d] != 0 else 0.0) for d in cal_]
    if lab == "v2.0 + NR4 ORB":
        v = [a + b for a, b in zip(v, P.daily_at(nr4, sp, 400, 150, cal_, slip))]
    return v
fits, rows = [], []
for an, acct in P.ACCTS.items():
    print(f"\n---- Tradeify {an} ----")
    for lab in ("ORB v2.0", "v2.0 + NR4 ORB"):
        for R in ((500, 600, 700, 800, 900, 1000) if an == "50K" else (1000, 1200, 1500, 1800, 2000, 2500)):
            for thr in ((800, 1000, 1200, 1500) if an == "50K" else (1800, 2250, 2700, 3200)):
                m = mc(ser(lab, pools["base"]), acct, R, thr)
                rows.append((an, lab, R, thr, m))
                okb = (m["med"] <= 30 or m["medpay"] <= 30) and m["pass_"] >= 0.60 and m["fail"] <= 0.40 and m["ev"] > 0
                if not okb: continue
                sa = mc(ser(lab, pools["a"]), acct, R, thr, seed=11); sb = mc(ser(lab, pools["base"], 1), acct, R, thr, seed=13)
                ok = sa["pass_"] >= 0.5 and sa["med"] <= 40 and sb["pass_"] >= 0.5 and sb["med"] <= 40
                print(f"  {lab:<16} ${R} (halve below ${thr} cushion) base {P.fmt(m)}\n  {'':<16} 2018-21 {P.fmt(sa)}\n  {'':<16} +1 tick {P.fmt(sb)} -> {'FIT' if ok else 'fails stress'}")
                if ok: fits.append((an, lab, R, thr, m, sa, sb))
        near = sorted([r for r in rows if r[0] == an and r[1] == lab], key=lambda r: (r[4]["med"] > 30, -(r[4]["pass_"] - r[4]["fail"])))[:4]
        print(f"  {lab:<16} closest: " + " | ".join(f"${r[2]}/thr ${r[3]}: {100*r[4]['pass_']:.0f}%/{100*r[4]['fail']:.0f}%/{r[4]['med']:.0f}d EV ${r[4]['ev']:+,.0f}" for r in near))
print("\nRESULT:"); print("  none" if not fits else "")
for f in sorted(fits, key=lambda x: (x[4]["med"], -x[4]["pass_"])):
    print(f"  {f[0]} {f[1]} ${f[2]} halve below ${f[3]} · base {P.fmt(f[4])}\n     2018-21 {P.fmt(f[5])} · +1 tick {P.fmt(f[6])}")
