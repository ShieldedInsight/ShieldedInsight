"""ML predictability audit (Dec 4 2026): what is predictable at 10:00 ET on NQ (as MNQ) and ES (as MES)?
15-year 5-minute data. One row per trading day, features known at 10:00 only. Walk-forward: for each year Y the
model is trained on all earlier years (5-day embargo) and predicts Y. DESIGN = predictions for 2012-2021,
CHECK = 2022-2026. Two models fixed in advance: logistic / linear regression (standardised) and a small
gradient-boosted tree model (depth 3, 200 iterations, learning rate 0.05).

Targets:
  T1 direction    rest-of-day move 10:00 open -> 15:55 close up?                       (AUC; trade test below)
  T2 trend day    |10:00->15:55 move| >= 0.6 x the 10:00-15:55 high-low range?         (AUC)
  T3 range        log(10:00-15:55 high-low / 14-day ATR)                               (out-of-sample R²)
  T4 ORB wins     does the bot's trade (v1.8 rules, $400) make money? MNQ only, days with a trade   (AUC; filter test)
Economic tests (rules fixed in advance):
  T1  long at 10:00 if p >= 0.55, short if p <= 0.45, exit 15:55, 1 contract, $1.55 + 1 tick per side
  T4  take the ORB trade only if p >= the training years' win rate (above-average days); compare with all trades
Features at 10:00: opening range / ATR, range / 20-day median range, opening-candle body / range, close position in
the range, 09:30-10:00 move / ATR, gap (09:30 open - prior 16:00 close) / ATR, overnight move and range / ATR,
overnight candle flow (5-minute up / down volume, normalised), prior day move and range / ATR, 5-day move / ATR,
close vs 20-day average / ATR, ATR / its 60-day median, prior VIX, VIX / VIX3M, VIX 5-day change, day of week,
month-end / month-start flag.
Usage: python -I ml_audit.py <data_dir>"""
import csv
import math
import os
import statistics
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import r2_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wide_lab as W            # noqa: E402

PV = {"nq": 2.0, "es": 5.0}
COST = {s: 2 * (1.55 + 0.25 * PV[s]) for s in PV}


def vix(data):
    def rd(f):
        with open(os.path.join(data, f)) as fh:
            return {r["date"]: float(r["close"]) for r in csv.DictReader(fh)}
    return rd("VIX.csv"), rd("VIX3M.csv")


def build(data, sym):
    d = pd.read_parquet(os.path.join(data, f"{sym}_5m.parquet"))
    d["m"] = d.ts.dt.hour * 60 + d.ts.dt.minute
    d["sess"] = (d.ts + pd.Timedelta(hours=6)).dt.date          # CME session (18:00 start)
    vx, v3 = vix(data)
    vdates = sorted(vx)
    rows = []
    prev = []
    closes = []
    for sess, g in d.groupby("sess", sort=True):
        if pd.Timestamp(sess).weekday() >= 5:
            continue
        rth = g[(g.m >= 9 * 60 + 30) & (g.m < 16 * 60)]
        orb = g[(g.m >= 9 * 60) & (g.m < 10 * 60)]
        on = g[(g.m >= 18 * 60) | (g.m < 9 * 60)]
        aft = g[(g.m >= 10 * 60) & (g.m < 15 * 60 + 55)]
        if len(rth) < 75 or len(orb) < 10 or len(aft) < 60 or len(on) < 100 or rth.m.iloc[-1] < 15 * 60 + 50:
            continue
        day = {"date": sess, "o": rth.open.iloc[0], "h": rth.high.max(), "l": rth.low.min(), "c": rth.close.iloc[-1]}
        if len(prev) >= 60:
            atr = statistics.mean(p["h"] - p["l"] for p in prev[-14:])
            atr60 = statistics.median(statistics.mean(q["h"] - q["l"] for q in prev[i - 14:i]) for i in range(len(prev) - 46, len(prev) + 1))
            pc = prev[-1]["c"]
            hi, lo = orb.high.max(), orb.low.min()
            w = hi - lo
            oo, oc = orb.open.iloc[0], orb.close.iloc[-1]
            r30 = rth[rth.m < 10 * 60]
            flow = float(((np.sign(on.close - on.open)) * on.volume).sum() / max(on.volume.mean(), 1) / len(on))
            medw = statistics.median(p["w"] for p in prev[-20:] if p.get("w"))
            k = bisect_left(vdates, pd.Timestamp(sess).strftime("%Y-%m-%d")) - 1
            v0 = vx[vdates[k]] if k >= 5 else np.nan
            v5 = vx[vdates[k - 5]] if k >= 5 else np.nan
            v3m = v3.get(vdates[k], np.nan) if k >= 0 else np.nan
            dt_ = pd.Timestamp(sess)
            f = {
                "or_atr": w / atr, "or_med": w / medw if medw else 1.0, "body": (oc - oo) / w if w else 0,
                "pos": (oc - lo) / w if w else 0.5, "m30": (r30.close.iloc[-1] - r30.open.iloc[0]) / atr,
                "gap": (rth.open.iloc[0] - pc) / atr, "on_mv": (on.close.iloc[-1] - on.open.iloc[0]) / atr,
                "on_rng": (on.high.max() - on.low.min()) / atr, "flow": flow,
                "pd_mv": (prev[-1]["c"] - prev[-1]["o"]) / atr, "pd_rng": (prev[-1]["h"] - prev[-1]["l"]) / atr,
                "d5": (pc - prev[-6]["c"]) / atr, "sma20": (pc - statistics.mean(p["c"] for p in prev[-20:])) / atr,
                "atr_reg": atr / atr60, "vix": v0, "vix_ts": v0 / v3m if v3m else np.nan, "vix_ch": v0 / v5 - 1 if v5 else np.nan,
                "dow": dt_.weekday(), "tom": float(dt_.day <= 3 or dt_.day >= 27),
            }
            o10, c55 = aft.open.iloc[0], aft.close.iloc[-1]
            rng = aft.high.max() - aft.low.min()
            y = {"dir": int(c55 > o10), "mv": c55 - o10, "trend": int(abs(c55 - o10) >= 0.6 * rng) if rng > 0 else 0,
                 "range": math.log(max(rng, 1e-9) / atr)}
            rows.append({"date": sess, **f, **y, "atr": atr, "w": w})
        day["w"] = orb.high.max() - orb.low.min()
        prev.append(day)
    return pd.DataFrame(rows).set_index("date")


from bisect import bisect_left  # noqa: E402


def orb_outcomes(data, df):
    from payout_lab import load_days
    D = load_days(data, "nq")
    closes = [dd["c"] for dd in D]
    out = {}
    for i, dd in enumerate(D):
        mom = 0
        if i >= 6:
            r5 = closes[i - 1] - closes[i - 6]
            mom = 1 if r5 > 0 else -1 if r5 < 0 else 0
        r = W.day_result(dd, mom, "D")
        if r and r["taken"]:
            out[dd["date"]] = r["pnl"]
    return pd.Series(out).reindex(df.index)


def walk(df, feats, target, kind, years):
    preds = {"lin": pd.Series(np.nan, index=df.index), "gbm": pd.Series(np.nan, index=df.index)}
    for y in years:
        test = df.index.map(lambda d: d.year == y)
        cutoff = df.index[test][0] if test.any() else None
        if cutoff is None:
            continue
        train_idx = [i for i, d in enumerate(df.index) if d < cutoff][:-5]          # 5-day embargo
        tr = df.iloc[train_idx].dropna(subset=feats + [target])
        te = df[test].dropna(subset=feats + [target])
        if len(tr) < 300 or len(te) == 0:
            continue
        X, Y, Xt = tr[feats].values, tr[target].values, te[feats].values
        if kind == "clf":
            m1 = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=0.5)).fit(X, Y)
            m2 = HistGradientBoostingClassifier(max_depth=3, max_iter=200, learning_rate=0.05, random_state=0).fit(X, Y)
            preds["lin"].loc[te.index] = m1.predict_proba(Xt)[:, 1]
            preds["gbm"].loc[te.index] = m2.predict_proba(Xt)[:, 1]
        else:
            m1 = make_pipeline(StandardScaler(), LinearRegression()).fit(X, Y)
            m2 = HistGradientBoostingRegressor(max_depth=3, max_iter=200, learning_rate=0.05, random_state=0).fit(X, Y)
            preds["lin"].loc[te.index] = m1.predict(Xt)
            preds["gbm"].loc[te.index] = m2.predict(Xt)
    return preds


def score(df, p, target, kind, period):
    yrs = (2012, 2021) if period == "design" else (2022, 2026)
    m = df.index.map(lambda d: yrs[0] <= d.year <= yrs[1]) & p.notna() & df[target].notna()
    if m.sum() < 30:
        return "n/a"
    if kind == "clf":
        return f"AUC {roc_auc_score(df[target][m], p[m]):.3f} (n {m.sum()}, base rate {df[target][m].mean():.0%})"
    # R² vs the training-period mean (strict out-of-sample benchmark)
    bench = df[target].expanding().mean().shift(1)          # strict benchmark: mean of all earlier days
    ss = ((df[target][m] - p[m]) ** 2).sum()
    ss0 = ((df[target][m] - bench[m]) ** 2).sum()
    return f"R² {1 - ss / ss0:+.3f} (n {m.sum()})"


def pf(x):
    g, lo = x[x > 0].sum(), -x[x < 0].sum()
    return g / lo if lo else float("nan")


def main():
    data = sys.argv[1]
    feats = ["or_atr", "or_med", "body", "pos", "m30", "gap", "on_mv", "on_rng", "flow", "pd_mv", "pd_rng", "d5",
             "sma20", "atr_reg", "vix", "vix_ts", "vix_ch", "dow", "tom"]
    years = range(2012, 2027)
    for sym in ("nq", "es"):
        df = build(data, sym)
        print(f"\n===== {'MNQ' if sym == 'nq' else 'MES'} · {len(df)} days {df.index[0]} – {df.index[-1]} =====")
        targets = [("T1 direction", "dir", "clf"), ("T2 trend day", "trend", "clf"), ("T3 range", "range", "reg")]
        if sym == "nq":
            df["orb_pnl"] = orb_outcomes(data, df)
            df["orb_win"] = (df.orb_pnl > 0).astype(float).where(df.orb_pnl.notna())
            targets.append(("T4 ORB wins", "orb_win", "clf"))
        if sym == "nq":                                      # what the ORB filter uses (design years only)
            tr = df[(df.index.map(lambda d: d.year <= 2021))].dropna(subset=feats + ["orb_win"])
            lr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=0.5)).fit(tr[feats].values, tr.orb_win.values)
            co = sorted(zip(feats, lr[-1].coef_[0]), key=lambda x: -abs(x[1]))
            print("  T4 logistic coefficients (standardised, fit on 2010-2021): " + ", ".join(f"{f} {c:+.2f}" for f, c in co[:8]))
        for name, tgt, kind in targets:
            p = walk(df, feats, tgt, kind, years)
            for mdl in ("lin", "gbm"):
                print(f"  {name:<14} {mdl:<4} design {score(df, p[mdl], tgt, kind, 'design'):<38} check {score(df, p[mdl], tgt, kind, 'check')}")
                if tgt == "dir":
                    pos = np.where(p[mdl] >= 0.55, 1, np.where(p[mdl] <= 0.45, -1, 0))
                    pnl = pd.Series(pos * df.mv.values * PV[sym] - (pos != 0) * COST[sym], index=df.index)[p[mdl].notna()]
                    for per, (a, b) in (("design", (2012, 2021)), ("check", (2022, 2026))):
                        s = pnl[pnl.index.map(lambda d: a <= d.year <= b)]
                        s = s[s != 0]
                        print(f"  {'':<14} {'':<4} {per} trade test: {len(s)} trades · win {100 * (s > 0).mean():.0f}% · {s.mean():+.2f} $/trade · PF {pf(s):.2f} · net ${s.sum():+,.0f}")
                if tgt == "orb_win":
                    for per, (a, b) in (("design", (2012, 2021)), ("check", (2022, 2026))):
                        msk = df.index.map(lambda d: a <= d.year <= b) & df.orb_pnl.notna() & p[mdl].notna()
                        sub = df[msk]
                        pp = p[mdl][msk]
                        base = df.orb_win[df.index.map(lambda d: d.year < a)].mean()
                        keep = sub.orb_pnl[pp >= base]
                        skip = sub.orb_pnl[pp < base]
                        print(f"  {'':<14} {'':<4} {per} filter: all {len(sub)} trades PF {pf(sub.orb_pnl):.2f} net ${sub.orb_pnl.sum():+,.0f} → "
                              f"kept {len(keep)} PF {pf(keep):.2f} net ${keep.sum():+,.0f} · skipped {len(skip)} PF {pf(skip):.2f} net ${skip.sum():+,.0f}")


if __name__ == "__main__":
    main()
