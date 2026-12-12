"""Overnight drift on 15 years of ES / NQ 5-minute bars (pre-registered Dec 12 2026).
Boyarchenko, Larsen & Whelan (RFS 2023): index futures returns concentrate around the European open (~01:00-04:00 ET),
larger after a down US day. Earlier TruePath note: after a down cash session, long 18:00 -> 09:30 (hourly, 2.4 yrs).
Variants (long only, one trade per session, flat before 09:30):
  A 18:00->09:30 every session        B A after a down cash day (16:00 close < 09:30 open)   C A after a down close-to-close day
  D 01:00->04:00 every session        E D after a down cash day                              F D after a down close-to-close day
  G 18:00->04:00 after a down cash day
Stop 0.5 x 20-session average range; $400 risk; MNQ $4.10 / MES $5.60 round trip. Chosen on 2012-21 (PF, >= 300 trades),
checked once on 2022-26. Writes overnight_daily.csv (session date -> P&L at $400) for the portfolio step.
Usage: python overnight.py <data15_dir>"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = {"NQ": dict(f="nq_5m.parquet", pv=2.0, cost=4.10, micro="MNQ"), "ES": dict(f="es_5m.parquet", pv=5.0, cost=5.60, micro="MES")}
VARS = {"A": (1080, 570, None), "B": (1080, 570, "cash"), "C": (1080, 570, "c2c"),
        "D": (60, 240, None), "E": (60, 240, "cash"), "F": (60, 240, "c2c"), "G": (1080, 240, "cash")}


def sessions(df):
    ts = pd.to_datetime(df.ts)
    m = ts.dt.hour * 60 + ts.dt.minute
    sd = (ts + pd.to_timedelta((ts.dt.hour >= 18).astype(int), unit="D")).dt.date
    df = df.assign(m=m.values, sd=sd.values)
    out = []
    for d, g in df.groupby("sd", sort=True):
        out.append((d, g))
    return out


def run(sp, data):
    df = pd.read_parquet(os.path.join(data, sp["f"]))
    S = sessions(df)
    rng_hist, prev_cash, prev_close = [], None, None
    rows = {k: [] for k in VARS}
    for d, g in S:
        m, o, h, l, c = g.m.values, g.open.values, g.high.values, g.low.values, g.close.values
        atr = np.mean(rng_hist[-20:]) if len(rng_hist) >= 20 else None
        if atr and prev_cash is not None:
            cash_dn = prev_cash[1] < prev_cash[0]
            c2c_dn = prev_close is not None and prev_cash[1] < prev_close
            for k, (a, b, cond) in VARS.items():
                if cond == "cash" and not cash_dn:
                    continue
                if cond == "c2c" and not c2c_dn:
                    continue
                if a >= 1080:
                    idx = np.where((m >= a) | (m < b))[0]
                else:
                    idx = np.where((m >= a) & (m < b))[0]
                if len(idx) < 6:
                    continue
                e = o[idx[0]]
                stop = e - float(os.environ.get('ON_STOP_K', '0.5')) * atr
                stop = np.floor(stop * 4) / 4
                risk_pts = e - stop
                q = int(400 // (risk_pts * sp["pv"] + sp["cost"]))
                if q < 1:
                    continue
                x = None
                for j in idx:
                    if l[j] <= stop:
                        x = min(stop, o[j])
                        break
                if x is None:
                    x = c[idx[-1]]
                rows[k].append((d, q * ((x - e) * sp["pv"] - sp["cost"]), x - e))
        rth = (m >= 570) & (m < 960)
        if rth.sum() >= 60:
            ci = np.where(rth)[0]
            if prev_cash is not None:
                prev_close = prev_cash[1]
            prev_cash = (o[ci[0]], c[ci[-1]])
        rng_hist.append(h.max() - l.min())
    return rows


def st(rows, a, b, key=1):
    x = np.array([r[key] for r in rows if a <= r[0].year <= b])
    if len(x) < 20:
        return None
    g, ls = x[x > 0].sum(), -x[x < 0].sum()
    eq = np.cumsum(x)
    dd = (eq - np.maximum.accumulate(eq)).min() if key == 1 else 0
    return dict(n=len(x), pf=g / ls if ls else np.nan, net=x.sum(), dd=dd, win=100 * (x > 0).mean(), mean=x.mean(),
                t=x.mean() / x.std() * np.sqrt(len(x)))


def main():
    data = sys.argv[1]
    daily = {}
    for name, sp in SPEC.items():
        rows = run(sp, data)
        print(f"\n######## {name} -> {sp['micro']} · overnight long · $400 risk · after costs")
        for k in VARS:
            line = []
            for lab, a, b in (("2012-17", 2012, 2017), ("2018-21", 2018, 2021), ("2022-26", 2022, 2026)):
                s = st(rows[k], a, b)
                g = st(rows[k], a, b, key=2)
                line.append(f"{lab}: n {s['n']:4d} PF {s['pf']:.2f} net ${s['net']:+8,.0f} DD ${s['dd']:+7,.0f} t {s['t']:+.1f} (gross {g['mean']:+.2f} pts)" if s else f"{lab}: n/a")
            print(f"  {k} " + " | ".join(line))
        sel = {k: st(rows[k], 2012, 2021) for k in VARS}
        sel = {k: v for k, v in sel.items() if v and v["n"] >= 300}
        pick = max(sel, key=lambda k: sel[k]["pf"])
        chk = st(rows[pick], 2022, 2026)
        print(f"  CHOSEN on 2012-21: {pick} (PF {sel[pick]['pf']:.2f}, t {sel[pick]['t']:+.1f}) -> 2022-26 PF {chk['pf']:.2f}, net ${chk['net']:+,.0f}, t {chk['t']:+.1f}"
              f" -> {'HOLDS' if chk['pf'] >= 1.1 else 'FAILS'}")
        for k in VARS:
            daily[f"{sp['micro']} ON-{k}"] = pd.Series({pd.Timestamp(r[0]): r[1] for r in rows[k]})
    pd.DataFrame(daily).fillna(0.0).sort_index().to_csv(os.path.join(HERE, os.environ.get("ON_OUT", "overnight_daily.csv")))


if __name__ == "__main__":
    main()
