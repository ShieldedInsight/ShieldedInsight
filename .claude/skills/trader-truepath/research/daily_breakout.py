"""Intraday volatility breakout tested on DAILY bars for markets without intraday data (Dec 12 2026).
Williams volatility breakout (pre-registered, k = 0.4 for every market, no per-market tuning):
  long stop  = session open + k x previous session range; short stop = open - k x range; protective stop = the opposite
  entry level (a stop at the open cannot be resolved on daily bars: the low is always at or below the open);
  exit at the session close (flat inside one 18:00 -> 17:00 session).
Daily bars hide the order of prices, so every ambiguous day is booked as a LOSS (conservative):
  both entries touched -> one full loss; entry touched and price also traded back through the open -> full loss.
Step 1 validates that conservative booking against the exact 5-minute path on NQ and ES.
Step 2 runs it on 16 Yahoo futures (2005-2026). Risk $400 per trade (fractional size), micro costs.
Usage: python daily_breakout.py <data15_dir> <yahoo_daily_dir>"""
import json
import os
import sys

import numpy as np
import pandas as pd

import overnight as O

HERE = os.path.dirname(os.path.abspath(__file__))
K = 0.4
# point value and round-trip cost per contract (micro where one exists)
MK = {"NQ": (2, 4.10, "MNQ"), "ES": (5, 5.60, "MES"), "YM": (0.5, 4.10, "MYM"), "RTY": (5, 4.10, "M2K"),
      "GC": (10, 5.10, "MGC"), "SI": (1000, 13.1, "SIL"), "HG": (2500, 5.85, "MHG"), "CL": (100, 5.10, "MCL"),
      "NG": (1000, 13.1, "MNG"), "ZN": (1000, 34.4, "ZN"), "ZB": (1000, 34.4, "ZB"), "ZF": (1000, 18.6, "ZF"),
      "6E": (12500, 5.60, "M6E"), "6J": (1250000, 5.60, "MJY"), "6B": (6250, 5.35, "M6B"), "6A": (10000, 5.10, "M6A")}


def book_daily(o, h, l, c, R, conservative=True):
    """Points per trade and risk in points. Stop = the opposite entry level (risk 2kR)."""
    if not (R > 0):
        return None
    lo_t, sh_t = o + K * R, o - K * R
    up, dn = h >= lo_t, l <= sh_t
    if up and dn:
        return (-2 * K * R, 2 * K * R)       # long stopped at the short level (or vice versa): one full loss
    if up:
        return (c - lo_t, 2 * K * R)
    if dn:
        return (sh_t - c, 2 * K * R)
    return None


def exact_5m(g, R):
    o = g.open.values[0]
    lo_t, sh_t = o + K * R, o - K * R
    pos, e = 0, None
    for oo, hh, ll, cc in zip(g.open.values, g.high.values, g.low.values, g.close.values):
        if pos == 0:
            if hh >= lo_t and ll <= sh_t:
                return (-2 * K * R, 2 * K * R)
            if hh >= lo_t:
                pos, e = 1, max(lo_t, oo)
            elif ll <= sh_t:
                pos, e = -1, min(sh_t, oo)
        else:
            if pos == 1 and ll <= sh_t:
                return (min(sh_t, oo) - e, 2 * K * R)
            if pos == -1 and hh >= lo_t:
                return (e - max(lo_t, oo), 2 * K * R)
    if pos == 0:
        return None
    return ((g.close.values[-1] - e) * pos, 2 * K * R)


def stats(x):
    x = np.asarray(x)
    if len(x) < 30:
        return None
    g, ls = x[x > 0].sum(), -x[x < 0].sum()
    eq = np.cumsum(x)
    return dict(n=len(x), pf=g / ls if ls else np.nan, net=x.sum(), dd=(eq - np.maximum.accumulate(eq)).min(),
                t=x.mean() / x.std() * np.sqrt(len(x)))


def dollars(pts, rpts, pv, cost):
    return 400.0 * pts / rpts - 400.0 * cost / (rpts * pv)


def validate(data):
    print("STEP 1 · conservative daily booking vs exact 5-minute path (same sessions, 2012-2026)")
    for name, sp in O.SPEC.items():
        df = pd.read_parquet(os.path.join(data, sp["f"]))
        S = O.sessions(df)
        pv, cost, _ = MK[name]
        prevR, ex, dl = None, [], []
        for d, g in S:
            if len(g) < 200:
                prevR = None
                continue
            o, h, l, c = g.open.values[0], g.high.max(), g.low.min(), g.close.values[-1]
            if prevR:
                a = exact_5m(g, prevR)
                b = book_daily(o, h, l, c, prevR)
                if a:
                    ex.append((d, dollars(a[0], a[1], pv, cost)))
                if b:
                    dl.append((d, dollars(b[0], b[1], pv, cost)))
            prevR = h - l
        for lab, A, B in (("2012-21", 2012, 2021), ("2022-26", 2022, 2026)):
            se = stats([v for d, v in ex if A <= d.year <= B])
            sd = stats([v for d, v in dl if A <= d.year <= B])
            print(f"  {name} {lab}: exact 5-min PF {se['pf']:.2f} (n {se['n']}) | daily-bar conservative PF {sd['pf']:.2f} (n {sd['n']})")


def load_yahoo(path):
    d = json.load(open(path))["chart"]["result"][0]
    q = d["indicators"]["quote"][0]
    df = pd.DataFrame({"t": pd.to_datetime(d["timestamp"], unit="s"), "o": q["open"], "h": q["high"], "l": q["low"], "c": q["close"]}).dropna()
    df = df[(df.h >= df.l) & (df.h > 0)]
    return df.reset_index(drop=True)


def main():
    data, ydir = sys.argv[1], sys.argv[2]
    validate(data)
    print("\nSTEP 2 · Williams breakout k=0.4 on daily bars, conservative booking, $400 risk, micro costs")
    daily = {}
    for name, (pv, cost, micro) in MK.items():
        f = os.path.join(ydir, f"{name}.json")
        if not os.path.exists(f):
            continue
        df = load_yahoo(f)
        rows = []
        for i in range(1, len(df)):
            R = df.h[i - 1] - df.l[i - 1]
            b = book_daily(df.o[i], df.h[i], df.l[i], df.c[i], R)
            if b:
                rows.append((df.t[i], dollars(b[0], b[1], pv, cost)))
        line, flag = [], True
        for lab, A, B in (("2005-11", 2005, 2011), ("2012-21", 2012, 2021), ("2022-26", 2022, 2026)):
            s = stats([v for d, v in rows if A <= d.year <= B])
            if s:
                line.append(f"{lab}: n {s['n']:4d} PF {s['pf']:.2f} net ${s['net']:+9,.0f} t {s['t']:+.1f}")
                if lab != "2005-11" and s["pf"] < 1.1:
                    flag = False
            else:
                line.append(f"{lab}: n/a")
                if lab != "2005-11":
                    flag = False
        print(f"  {name:<4}({micro:<4}) " + " | ".join(line) + ("   <- PASSES both" if flag else ""))
        daily[micro] = pd.Series({pd.Timestamp(d.date()): v for d, v in rows})
    pd.DataFrame(daily).fillna(0.0).sort_index().to_csv(os.path.join(HERE, "daily_breakout_daily.csv"))


if __name__ == "__main__":
    main()
