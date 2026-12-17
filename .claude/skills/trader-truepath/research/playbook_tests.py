"""Playbook tests, pre-registered Dec 17 2026 (rules written before any result was seen).

A) FIRST-HOUR CHOP DETECTION (NQ, ES; RTH 09:30-16:00 ET)
   Known at 10:30: fhER = |C-O| / sum|dC| of 5-min closes 09:30-10:30; VWAP crosses 09:30-10:30;
   fh range / ATR14 (mean of the 14 prior RTH ranges); failed ORB = both sides of the 09:30-10:00 range traded by 10:30.
   Target: rest-of-day ER (10:30-16:00). CHOPPY = bottom third, threshold fixed on 2012-17.
   Model: logistic regression on the four features, fit on 2012-17 only; AUC reported on 2018-21 and 2022-26.
   PREDICTIVE if AUC >= 0.60 in both later periods, or the flagged third's choppy rate is >= base + 8 points in both.

B) RANGE FADE (runs whether or not A passes; its verdict depends on A)
   Flag = model probability in its top third (cut fixed on 2012-17). From 10:30 to 15:00, the first touch of the
   first-hour high -> short at that high; first touch of the first-hour low -> long at that low (one trade a day;
   a limit fills only if price trades 1 tick through). Stop 0.5 x ATR14 beyond entry; target = session VWAP at entry
   (skipped if less than 0.25 R away); flat 15:55; stop wins a same-bar tie. $400 risk; MNQ $4.10, MES $5.60 a round turn.
   PASS: on flagged days PF >= 1.15 with >= 40 trades in each of 2012-17, 2018-21 and 2022-26, and better than all days.

C) PHASE SIZE TILT (MNQ legs: ORB v2.0 tilt, NR4 ORB, overnight 1 MNQ)
   Inputs, all from the prior session: ADX14, VIX, ATR14/ATR100, ER20, prior-day ER. Thresholds fixed on 2012-21.
   VOLATILE = VIX >= p70 or ATRr >= p70.  Else TRENDING = ADX14 >= p50 or ER20 >= p50, but CHOPPY when the prior
   day's ER is in its top third (chop follows trend days, Dec 16 study).  Else CHOPPY.
   Size per leg and phase, learned on 2018-21: x1.5 where the leg's PF there >= 1.3, x0.5 where < 1.0, else x1; then
   rescaled so the average size over 2018-21 days is 1 (same exposure as always-on). Tested once on 2022-26.
   PASS: higher Sharpe than always-on on 2022-26 and max drawdown no worse.

D) OVERNIGHT LONG AT A FIXED 1 MNQ (18:00 open -> 09:30, stop 0.5 x 20-session range, no dollar cap) and the
   Growth 150K sim (open_sizing.sim) with the overnight leg kept at 1 contract while the ORB legs are sized.

Usage: python playbook_tests.py <data15_dir>"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SPEC = {"NQ": dict(f="nq_5m.parquet", pv=2.0, cost=4.10, mk="MNQ"), "ES": dict(f="es_5m.parquet", pv=5.0, cost=5.60, mk="MES")}
PER = (("2012-17", 2012, 2017), ("2018-21", 2018, 2021), ("2022-26", 2022, 2026))


def auc(y, p):
    y = np.asarray(y, bool); r = pd.Series(p).rank().values
    n1, n0 = y.sum(), (~y).sum()
    return (r[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) if n1 and n0 else np.nan


def logit_fit(X, y, it=200):
    mu, sd = X.mean(0), X.std(0) + 1e-12
    Z = np.c_[np.ones(len(X)), (X - mu) / sd]
    w = np.zeros(Z.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-Z @ w))
        W = p * (1 - p)
        H = Z.T @ (Z * W[:, None]) + 1e-6 * np.eye(len(w))
        w += np.linalg.solve(H, Z.T @ (y - p))
    return lambda Xn: 1 / (1 + np.exp(-np.c_[np.ones(len(Xn)), (Xn - mu) / sd] @ w))


def day_table(sp, data):
    d = pd.read_parquet(os.path.join(data, sp["f"]))
    ts = pd.to_datetime(d.ts)
    m = (ts.dt.hour * 60 + ts.dt.minute).values
    keep = (m >= 570) & (m < 960)
    d = d[keep].assign(m=m[keep], day=pd.to_datetime(ts[keep].dt.date).values)
    rows, rngs = [], []
    for day, g in d.groupby("day", sort=True):
        if len(g) < 70:
            continue
        M, O, H, L, C, V = g.m.values, g.open.values, g.high.values, g.low.values, g.close.values, g.volume.values.astype(float)
        tp = (H + L + C) / 3
        vw = np.cumsum(tp * V) / np.maximum(np.cumsum(V), 1e-9)
        atr = np.mean(rngs[-14:]) if len(rngs) >= 14 else np.nan
        rngs.append(H.max() - L.min())
        fh = M < 630
        rest = M >= 630
        if fh.sum() < 10 or rest.sum() < 50 or np.isnan(atr):
            continue
        cf = np.r_[O[0], C[fh]]
        fher = abs(cf[-1] - cf[0]) / max(np.abs(np.diff(cf)).sum(), 1e-9)
        side = np.sign(C[fh] - vw[fh]); side = side[side != 0]
        crosses = int((np.diff(side) != 0).sum())
        fhh, fhl = H[fh].max(), L[fh].min()
        o30 = M < 600
        oh, ol = H[o30].max(), L[o30].min()
        after = fh & ~o30
        failed = int((H[after] > oh).any() and (L[after] < ol).any())
        cr = np.r_[C[fh][-1], C[rest]]
        rer = abs(cr[-1] - cr[0]) / max(np.abs(np.diff(cr)).sum(), 1e-9)
        rows.append(dict(day=day, fher=fher, cross=crosses, fhr=(fhh - fhl) / atr, failed=failed, rer=rer,
                         fade=fade_trade(sp, M, O, H, L, C, vw, fhh, fhl, atr)))
    return pd.DataFrame(rows).set_index("day")


def fade_trade(sp, M, O, H, L, C, vw, fhh, fhl, atr):
    tick = 0.25
    idx = np.where((M >= 630) & (M < 900))[0]
    for i in idx:
        side = -1 if H[i] >= fhh + tick else (1 if L[i] <= fhl - tick else 0)
        if side == 0:
            continue
        if H[i] >= fhh + tick and L[i] <= fhl - tick:
            return np.nan                                   # both sides in one bar: ambiguous, no trade
        e = fhh if side < 0 else fhl
        stop = e - side * 0.5 * atr
        tgt = vw[i - 1] if i > 0 else vw[i]
        rp = abs(e - stop)
        if side * (tgt - e) < 0.25 * rp:
            return np.nan
        q = int(400 // (rp * sp["pv"] + sp["cost"]))
        if q < 1:
            return np.nan
        x = None
        if (side > 0 and L[i] <= stop) or (side < 0 and H[i] >= stop):
            x = stop
        for j in range(i + 1, len(M)):
            if x is not None:
                break
            if M[j] >= 955:
                x = O[j]; break
            if (side > 0 and L[j] <= stop) or (side < 0 and H[j] >= stop):
                x = stop; break
            if (side > 0 and H[j] >= tgt) or (side < 0 and L[j] <= tgt):
                x = tgt; break
        if x is None:
            x = C[-1]
        return q * (side * (x - e) * sp["pv"] - sp["cost"])
    return np.nan


def pf_stats(x):
    x = x.dropna(); x = x[x != 0]
    if len(x) == 0:
        return dict(n=0, pf=np.nan, net=0.0, avg=np.nan)
    g, l = x[x > 0].sum(), -x[x < 0].sum()
    return dict(n=len(x), pf=g / l if l else np.nan, net=x.sum(), avg=x.mean())


def part_ab(data):
    print("=" * 100 + "\nA) FIRST-HOUR CHOP DETECTION  +  B) RANGE FADE ON FLAGGED DAYS\n" + "=" * 100)
    out = {}
    for name, sp in SPEC.items():
        T = day_table(sp, data)
        yr = T.index.year
        cal = T[(yr >= 2012) & (yr <= 2017)]
        thr = cal.rer.quantile(1 / 3)
        T["chop"] = T.rer <= thr
        feats = ["fher", "cross", "fhr", "failed"]
        f = logit_fit(cal[feats].values, (cal.rer <= thr).values.astype(float))
        T["p"] = f(T[feats].values)
        cut = T.p[(yr >= 2012) & (yr <= 2017)].quantile(2 / 3)
        T["flag"] = T.p >= cut
        print(f"\n### {name} ({len(T)} sessions). CHOPPY = rest-of-day ER <= {thr:.3f} (2012-17 bottom third)")
        print("  Choppy rate by feature third (thirds fixed on 2012-17)   low / mid / high")
        for c in feats:
            q1, q2 = cal[c].quantile([1 / 3, 2 / 3])
            line = []
            for lab, a, b in PER:
                s = T[(yr >= a) & (yr <= b)]
                if c == "failed":
                    r = [s.chop[s[c] == 0].mean(), np.nan, s.chop[s[c] == 1].mean()]
                else:
                    r = [s.chop[s[c] <= q1].mean(), s.chop[(s[c] > q1) & (s[c] <= q2)].mean(), s.chop[s[c] > q2].mean()]
                line.append(f"{lab}: " + " / ".join("  - " if np.isnan(v) else f"{100*v:3.0f}%" for v in r))
            print(f"    {c:<7} " + " | ".join(line))
        verdict = []
        for lab, a, b in PER:
            s = T[(yr >= a) & (yr <= b)]
            base, fl = s.chop.mean(), s.chop[s.flag].mean()
            A = auc(s.chop.values, s.p.values)
            verdict.append((lab, A, fl - base))
            print(f"  Model {lab}: AUC {A:.3f} | choppy rate all days {100*base:.0f}% vs flagged {100*fl:.0f}% ({s.flag.mean()*100:.0f}% of days flagged)")
        oos = verdict[1:]
        pred = all(v[1] >= 0.60 for v in oos) or all(v[2] >= 0.08 for v in oos)
        print(f"  A verdict: {'PREDICTIVE' if pred else 'NOT PREDICTIVE'} (needs AUC >= 0.60 or +8 points in BOTH 2018-21 and 2022-26)")
        ok = True
        print(f"  B) {sp['mk']} range fade at the first-hour extreme, $400 risk, after costs:")
        for lab, a, b in PER:
            s = T[(yr >= a) & (yr <= b)]
            fa, al = pf_stats(s.fade[s.flag]), pf_stats(s.fade)
            print(f"    {lab}: flagged n {fa['n']:4d} PF {fa['pf']:.2f} net ${fa['net']:+9,.0f} avg ${fa['avg']:+6.1f} | "
                  f"all days n {al['n']:4d} PF {al['pf']:.2f} net ${al['net']:+9,.0f}")
            ok &= fa["n"] >= 40 and fa["pf"] >= 1.15 and fa["pf"] > al["pf"]
        print(f"  B verdict: {'PASS' if ok and pred else 'FAIL'}")
        out[name] = T
    return out


def overnight_1lot(data):
    sp = SPEC["NQ"]
    df = pd.read_parquet(os.path.join(data, sp["f"]))
    ts = pd.to_datetime(df.ts)
    m = (ts.dt.hour * 60 + ts.dt.minute).values
    sd = (ts + pd.to_timedelta((ts.dt.hour >= 18).astype(int), unit="D")).dt.date.values
    df = df.assign(m=m, sd=sd)
    rng, rows = [], {}
    for d, g in df.groupby("sd", sort=True):
        M, O, H, L, C = g.m.values, g.open.values, g.high.values, g.low.values, g.close.values
        atr = np.mean(rng[-20:]) if len(rng) >= 20 else None
        idx = np.where((M >= 1080) | (M < 570))[0]
        if atr and len(idx) >= 6:
            e = O[idx[0]]
            stop = np.floor((e - 0.5 * atr) * 4) / 4
            x = None
            for j in idx:
                if L[j] <= stop:
                    x = min(stop, O[j]); break
            if x is None:
                x = C[idx[-1]]
            rows[pd.Timestamp(d)] = ((x - e) * sp["pv"] - sp["cost"], (e - stop) * sp["pv"] + sp["cost"])
        rng.append(H.max() - L.min())
    s = pd.DataFrame(rows, index=["pnl", "risk"]).T
    print("\n" + "=" * 100 + "\nD) OVERNIGHT LONG, FIXED 1 MNQ (no dollar cap), after costs\n" + "=" * 100)
    for lab, a, b in PER:
        x = s[(s.index.year >= a) & (s.index.year <= b)]
        st = pf_stats(x.pnl)
        eq = x.pnl.cumsum()
        print(f"  {lab}: n {st['n']} PF {st['pf']:.2f} net ${st['net']:+,.0f} avg ${st['avg']:+.1f} | max DD ${(eq - eq.cummax()).min():,.0f} | "
              f"worst night ${x.pnl.min():,.0f} | stop risk median ${x.risk.median():,.0f}, 90th pct ${x.risk.quantile(.9):,.0f}, "
              f"nights over $650: {100*(x.risk > 650).mean():.0f}%")
    return s.pnl


def phases(data):
    from chop_predictors import sessions, feats
    vix = pd.read_csv(os.path.join(data, "VIX.csv"), parse_dates=["date"]).set_index("date").close
    D = sessions(os.path.join(data, "nq_5m.parquet"))
    F, _, _ = feats(D, vix)
    cal = F[(F.index.year >= 2012) & (F.index.year <= 2021)]
    q = dict(vix=cal.VIX.quantile(.7), atr=cal["ATR14/100"].quantile(.7), adx=cal.ADX14.median(), er=cal.ER20.median(),
             pder=cal["prior dayER"].quantile(2 / 3))
    vol = (F.VIX >= q["vix"]) | (F["ATR14/100"] >= q["atr"])
    trend = ((F.ADX14 >= q["adx"]) | (F.ER20 >= q["er"])) & (F["prior dayER"] < q["pder"])
    ph = pd.Series(np.where(vol, "VOLATILE", np.where(trend, "TRENDING", "CHOPPY")), index=F.index)
    return ph, {k: round(float(v), 3) for k, v in q.items()}


def part_c(data, on1):
    from open_sizing import legs
    print("\n" + "=" * 100 + "\nC) PHASE SIZE TILT vs ALWAYS-ON (MNQ book), multipliers learned on 2018-21, tested on 2022-26\n" + "=" * 100)
    ph, q = phases(data)
    print(f"  thresholds (2012-21): {q}")
    L = legs()[["v2t", "nr4"]].copy()
    L["on1"] = on1.reindex(L.index).fillna(0.0)
    P = ph.reindex(L.index).fillna("CHOPPY")
    for lab, a, b in PER[1:]:
        print(f"  share of days {lab}: " + str(P[(P.index.year >= a) & (P.index.year <= b)].value_counts(normalize=True).round(2).to_dict()))
    tr = L.index.year <= 2021
    mult = {}
    print("  PF by phase, 2018-21 -> 2022-26:")
    for c in L:
        mult[c] = {}
        for p in ("VOLATILE", "TRENDING", "CHOPPY"):
            a, b = pf_stats(L[c][tr & (P == p)]), pf_stats(L[c][~tr & (P == p)])
            mult[c][p] = 1.5 if a["pf"] >= 1.3 else (0.5 if a["pf"] < 1.0 else 1.0)
            print(f"    {c:<4} {p:<9} PF {a['pf']:.2f} (n {a['n']}) -> {b['pf']:.2f} (n {b['n']})   size x{mult[c][p]}")
        k = P[tr].map(mult[c]).mean()
        mult[c] = {p: v / k for p, v in mult[c].items()}
    W = pd.DataFrame({c: P.map(mult[c]) for c in L}, index=L.index)
    base, tilt = L.sum(axis=1), (L * W).sum(axis=1)

    def rep(x):
        eq = x.cumsum()
        return x.mean() / x.std() * np.sqrt(252), x.sum(), (eq - eq.cummax()).min()
    res = {}
    for lab, sel in (("2018-21 (learned)", tr), ("2022-26 (test)", ~tr)):
        for nm, x in (("always-on", base[sel]), ("phase tilt", tilt[sel])):
            s, n, dd = rep(x)
            res[(lab, nm)] = (s, dd)
            print(f"  {lab:<18} {nm:<10} Sharpe {s:4.2f} net ${n:+10,.0f} max DD ${dd:,.0f}")
    t, b0 = res[("2022-26 (test)", "phase tilt")], res[("2022-26 (test)", "always-on")]
    print(f"  C verdict: {'PASS' if t[0] > b0[0] and t[1] >= b0[1] else 'FAIL'} (needs higher Sharpe AND no worse max DD on 2022-26)")
    return L


def part_d_sim(L):
    from open_sizing import PLANS, boot_index, sim
    plan = PLANS["Growth 150K (DLL $3,750, no consistency)"]
    print("\n  Growth 150K sim ($9K target, $5K EOD DD, $3,750 DLL), ORB legs sized at R, overnight fixed:")
    for lab, sel in (("2022-26", L.index.year >= 2022), ("2018-21", L.index.year <= 2021)):
        X = L[sel]
        I = boot_index(len(X), 4000, 200, 99 if lab == "2022-26" else 11)
        for R, hk, wo in ((900, 0.5, 0), (900, 0.5, 1), (1200, 0.5, 1), (1500, 0.5, 1), (900, None, 1)):
            orb = (X.v2t + 0.5 * X.nr4).values[I]
            fx = (wo * X.on1).values[I]
            # sim scales the whole input by its sizing factor; feed the fixed leg pre-divided so it stays 1 contract
            p, f, md = sim_fixed(orb, fx, plan, R, hk, sim)
            print(f"    {lab}: ORB risk ${R} halve {hk or 'off'} overnight {'1 MNQ' if wo else 'off':<6} -> pass {100*p:.0f}% fail {100*f:.0f}% median {md:.0f} days")


def sim_fixed(orb, fx, plan, R, hk, _sim):
    runs, H = orb.shape
    bal = np.zeros(runs); peak = np.zeros(runs); floor = np.full(runs, -plan["dd"])
    state = np.zeros(runs, dtype=int); day = np.full(runs, -1)
    thr = hk * plan["dd"] if hk else -1e18
    for t in range(H):
        a = state == 0
        if not a.any():
            break
        r = np.where(bal - floor < thr, max(200.0, R / 2), R) / 400.0
        x = orb[:, t] * r + fx[:, t]
        if plan["dll"]:
            state[a & (x <= -plan["dll"])] = -1
            a = state == 0
        bal = np.where(a, bal + x, bal)
        peak = np.where(a, np.maximum(peak, bal), peak)
        state[a & (bal <= floor)] = -1
        a = state == 0
        floor = np.where(a, np.minimum(peak - plan["dd"], 0.0), floor)
        ok = a & (bal >= plan["target"])
        state[ok] = 1; day[ok] = t + 1
    p, f = (state == 1).mean(), (state == -1).mean()
    return p, f, float(np.median(day[state == 1])) if (state == 1).any() else 999.0


def main():
    data = sys.argv[1]
    part_ab(data)
    on1 = overnight_1lot(data)
    L = part_c(data, on1)
    part_d_sim(L)


if __name__ == "__main__":
    main()
