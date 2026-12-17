"""What does price do on economic-data days? Pre-registered Dec 17 2026, before looking at any result.

Calendars (data_days/):
  cpi_dates.txt   CPI release days 2012-2026 from first-publication vintages (ALFRED via Tauric), 08:30 ET.
  nfp_dates.txt   Employment Situation days from the BLS rule (third Friday after the week containing the 12th).
                  Checked here against the 08:30 volume spike: if the rule date shows no spike but the Friday a week
                  later does, the later Friday is used (the BLS moves some releases around holidays).
  FOMC            2022-2026 statement days (list in the bot's Pine inputs, unverified) checked for a 14:00 volume spike.
                  FOMC days before 2022 are NOT covered (no verified calendar available here).
Markets: NQ -> 1 MNQ ($2/pt, $4.10 round turn), ES -> 1 MES ($5/pt, $5.60). Periods 2012-17 / 2018-21 / 2022-26.

Questions and fixed tests (1 contract, after costs):
  Q1 Volatility: RTH range / ATR14 and the 08:30-10:00 range on event days vs other days.
  Q2 Does the 08:30 reaction continue? Direction = close 09:55 - close 08:25. Trade at the 10:00 open in that direction,
     exit at the 15:55 open. Compared with the same trade on non-event days (the normal morning-momentum base rate).
  Q3 FOMC: direction of 14:00-14:30; trade 14:30 -> 15:55 in that direction (continuation) and the reverse.
     Pre-FOMC drift (Lucca & Moench, J. Finance 2015): long from the 18:00 open the evening before to 13:55; vs the same
     window on other days.
  Q4 Our ORB (09:00-10:00 range, candle side, first break on that side, stop at the other edge, 3R, flat 15:55, 1 contract)
     and the overnight long (18:00 -> 09:25, which holds THROUGH an 08:30 release) on event days vs other days.
An EDGE needs: same sign and PF >= 1.15 in all three periods, t >= 2 overall. Small samples are labelled as such.
Usage: python data_day_study.py <data15_dir>"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = {"NQ": dict(f="nq_5m.parquet", pv=2.0, cost=4.10, mk="MNQ"), "ES": dict(f="es_5m.parquet", pv=5.0, cost=5.60, mk="MES")}
PER = (("2012-17", 2012, 2017), ("2018-21", 2018, 2021), ("2022-26", 2022, 2026))
FOMC = ["2022-01-26", "2022-03-16", "2022-05-04", "2022-06-15", "2022-07-27", "2022-09-21", "2022-11-02", "2022-12-14",
        "2023-02-01", "2023-03-22", "2023-05-03", "2023-06-14", "2023-07-26", "2023-09-20", "2023-11-01", "2023-12-13",
        "2024-01-31", "2024-03-20", "2024-05-01", "2024-06-12", "2024-07-31", "2024-09-18", "2024-11-07", "2024-12-18",
        "2025-01-29", "2025-03-19", "2025-05-07", "2025-06-18", "2025-07-30", "2025-09-17", "2025-10-29", "2025-12-10",
        "2026-01-28", "2026-03-18", "2026-04-29", "2026-06-17", "2026-07-29", "2026-09-16", "2026-10-28", "2026-12-09"]


def load(sp, data):
    d = pd.read_parquet(os.path.join(data, sp["f"]))
    ts = pd.to_datetime(d.ts)
    d = d.assign(m=(ts.dt.hour * 60 + ts.dt.minute).values, date=ts.dt.date.values)
    return {k: g.reset_index(drop=True) for k, g in d.groupby("date", sort=True)}


def bar(g, minute, col):
    r = g[g.m == minute]
    return float(r[col].iloc[0]) if len(r) else np.nan


def spike(D, days, minute, ref_days):
    """volume of the bar at `minute` vs the median of the same bar on the 20 prior reference days"""
    keys = sorted(D)
    vol = {k: bar(D[k], minute, "volume") for k in keys}
    out = {}
    for d in days:
        prev = [k for k in keys if k < d and k in ref_days][-20:]
        base = np.nanmedian([vol[k] for k in prev]) if prev else np.nan
        out[d] = vol.get(d, np.nan) / base if base and base > 0 else np.nan
    return out


def stats(x):
    x = pd.Series(x, dtype=float).dropna()
    if len(x) < 3:
        return dict(n=len(x), pf=np.nan, avg=np.nan, t=np.nan, win=np.nan)
    g, l = x[x > 0].sum(), -x[x < 0].sum()
    return dict(n=len(x), pf=g / l if l else np.nan, avg=x.mean(), t=x.mean() / x.std() * np.sqrt(len(x)), win=(x > 0).mean())


def fmt(s):
    return f"n {s['n']:4d} PF {s['pf']:5.2f} avg ${s['avg']:+7.1f} win {100*s['win']:3.0f}% t {s['t']:+5.2f}" if s["n"] >= 3 else f"n {s['n']}"


def orb(g, sp):
    """plain TruePath ORB, 1 contract: 09:00-10:00 range, candle side, first break on that side, other edge stop, 3R, flat 15:55"""
    r = g[(g.m >= 540) & (g.m < 600)]
    if len(r) < 10:
        return np.nan
    hi, lo, o, c = r.high.max(), r.low.min(), r.open.iloc[0], r.close.iloc[-1]
    side = 1 if c > o else (-1 if c < o else 0)
    if side == 0 or hi - lo <= 0:
        return np.nan
    e, stop = (hi, lo) if side > 0 else (lo, hi)
    risk = abs(e - stop); tgt = e + side * 3 * risk
    w = g[(g.m >= 600) & (g.m < 955)]
    filled = False
    for _, b in w.iterrows():
        if not filled:
            if b.m >= 900:
                return np.nan
            hit_e = b.high >= e if side > 0 else b.low <= e
            hit_o = b.low <= stop if side > 0 else b.high >= stop
            if hit_o and not hit_e:
                return np.nan                    # first break on the wrong side: cancelled
            if hit_e:
                filled = True
                if hit_o:
                    return (-risk) * sp["pv"] - sp["cost"]
            continue
        if (side > 0 and b.low <= stop) or (side < 0 and b.high >= stop):
            return -risk * sp["pv"] - sp["cost"]
        if (side > 0 and b.high >= tgt) or (side < 0 and b.low <= tgt):
            return 3 * risk * sp["pv"] - sp["cost"]
    if not filled:
        return np.nan
    x = bar(g, 955, "open")
    if np.isnan(x):
        x = w.close.iloc[-1]
    return side * (x - e) * sp["pv"] - sp["cost"]


def run(name, sp, data, cpi, nfp_rule, fomc):
    D = load(sp, data)
    keys = [k for k in sorted(D) if k.weekday() < 5 and (D[k].m == 570).any() and (D[k].m == 955).any()]
    kset = set(keys)
    # calendar checks
    nfp = []
    fri = {k for k in keys if k.weekday() == 4}
    sp_rule = spike(D, [d for d in nfp_rule if d in kset], 510, fri)
    moved = 0
    for d in nfp_rule:
        alt = d + dt.timedelta(days=7)
        a = sp_rule.get(d, np.nan)
        b = spike(D, [alt], 510, fri).get(alt, np.nan) if alt in kset else np.nan
        if (np.isnan(a) or a < 2) and not np.isnan(b) and b >= 2 and b > (a if not np.isnan(a) else 0):
            nfp.append(alt); moved += 1
        elif d in kset:
            nfp.append(d)
    nonev = kset - set(cpi) - set(nfp) - set(fomc)
    s_cpi = spike(D, [d for d in cpi if d in kset], 510, nonev)
    s_nfp = spike(D, nfp, 510, nonev)
    wed = {k for k in nonev if k.weekday() == 2}
    s_fomc = spike(D, [d for d in fomc if d in kset], 840, wed)
    print(f"\n######## {name} -> 1 {sp['mk']} per trade, after costs")
    print(f"  Calendar check (08:30 bar volume vs normal days; FOMC: 14:00 bar vs normal Wednesdays):")
    print(f"    CPI  {len(s_cpi)} days, median spike x{np.nanmedian(list(s_cpi.values())):.1f}, days under x2: {sum(v < 2 for v in s_cpi.values() if not np.isnan(v))}")
    print(f"    NFP  {len(s_nfp)} days ({moved} moved a week later by the volume check), median x{np.nanmedian(list(s_nfp.values())):.1f}, under x2: {sum(v < 2 for v in s_nfp.values() if not np.isnan(v))}")
    low = [str(d) for d, v in s_fomc.items() if v < 2]
    print(f"    FOMC {len(s_fomc)} days (2022-26), median x{np.nanmedian(list(s_fomc.values())):.1f}, under x2: {low or 'none'}")

    rows = []
    prev_rng = []
    prev_close_k = None
    for k in keys:
        g = D[k]
        rth = g[(g.m >= 570) & (g.m < 960)]
        atr = np.mean(prev_rng[-14:]) if len(prev_rng) >= 14 else np.nan
        prev_rng.append(rth.high.max() - rth.low.min())
        c0825, c0955 = bar(g, 505, "close"), bar(g, 595, "close")
        o1000, o1555 = bar(g, 600, "open"), bar(g, 955, "open")
        early = g[(g.m >= 510) & (g.m < 600)]
        rec = dict(day=k, rngatr=prev_rng[-1] / atr if atr else np.nan,
                   erngatr=(early.high.max() - early.low.min()) / atr if atr and len(early) else np.nan)
        dirn = np.sign(c0955 - c0825) if not np.isnan(c0825) and not np.isnan(c0955) else 0
        rec["cont"] = dirn * (o1555 - o1000) * sp["pv"] - sp["cost"] if dirn and not np.isnan(o1000) and not np.isnan(o1555) else np.nan
        c1355, c1425, o1430 = bar(g, 835, "close"), bar(g, 865, "close"), bar(g, 870, "open")
        fd = np.sign(c1425 - c1355) if not np.isnan(c1355) and not np.isnan(c1425) else 0
        rec["fcont"] = fd * (o1555 - o1430) * sp["pv"] - sp["cost"] if fd and not np.isnan(o1430) and not np.isnan(o1555) else np.nan
        rec["orb"] = orb(g, sp)
        # overnight window ending this morning: 18:00 open of the previous trading date -> 09:25 open; and -> 13:55 open
        if prev_close_k is not None:
            pg = D[prev_close_k]
            o18 = bar(pg, 1080, "open")
            rec["on"] = (bar(g, 565, "open") - o18) * sp["pv"] - sp["cost"] if not np.isnan(o18) else np.nan
            rec["prefomc"] = (bar(g, 835, "open") - o18) * sp["pv"] - sp["cost"] if not np.isnan(o18) else np.nan
        prev_close_k = k
        rows.append(rec)
    T = pd.DataFrame(rows).set_index("day")
    T["kind"] = "other"
    T.loc[T.index.isin(cpi), "kind"] = "CPI"
    T.loc[T.index.isin(nfp), "kind"] = "NFP"
    T.loc[T.index.isin(fomc), "kind"] = "FOMC"
    yr = pd.Index([d.year for d in T.index])

    print("  Q1 Volatility (median):            RTH range / ATR14      08:30-10:00 range / ATR14")
    for kd in ("CPI", "NFP", "FOMC", "other"):
        s = T[(T.kind == kd) & (yr >= 2012)]
        print(f"    {kd:<6} n {len(s):4d}                      {s.rngatr.median():5.2f}                 {s.erngatr.median():5.2f}")
    print("  Q2 Follow the 08:30-10:00 direction from 10:00 to 15:55 (continuation); reversal = the mirror:")
    for kd in ("CPI", "NFP", "other"):
        line = " | ".join(f"{lab} {fmt(stats(T.cont[(T.kind == kd) & (yr >= a) & (yr <= b)]))}" for lab, a, b in PER)
        print(f"    {kd:<6} {line}")
    print("  Q3 FOMC (2022-26 only):")
    f = T[T.kind == "FOMC"]; o = T[(T.kind == "other") & (yr >= 2022)]
    print(f"    14:00-14:30 direction, held 14:30->15:55:  FOMC {fmt(stats(f.fcont))} | other days {fmt(stats(o.fcont))}")
    print(f"    Pre-FOMC drift, long 18:00 prior evening -> 13:55:  FOMC {fmt(stats(f.prefomc))} | other days {fmt(stats(o.prefomc))}")
    print("  Q4 Our setups, 1 contract:")
    for col, lab in (("orb", "ORB (candle side, 3R)"), ("on", "Overnight long 18:00->09:25")):
        for kd in ("CPI", "NFP", "FOMC", "other"):
            per = PER if kd != "FOMC" else (("2022-26", 2022, 2026),)
            line = " | ".join(f"{pl} {fmt(stats(T[col][(T.kind == kd) & (yr >= a) & (yr <= b)]))}" for pl, a, b in per)
            print(f"    {lab:<28} {kd:<6} {line}")
    T.to_csv(os.path.join(HERE, f"data_day_table_{name}.csv"))
    return T


def main():
    data = sys.argv[1]
    rd = lambda f: [dt.date.fromisoformat(x.strip()) for x in open(os.path.join(HERE, f)) if x.strip()]
    cpi, nfp = rd("cpi_dates.txt"), rd("nfp_dates.txt")
    fomc = [dt.date.fromisoformat(x) for x in FOMC]
    for name, sp in SPEC.items():
        run(name, sp, data, cpi, nfp, fomc)


if __name__ == "__main__":
    main()
