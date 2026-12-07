"""Pre-registered tests H1 and H4 from reports/Insider and institutional trading research.md (Dec 7 2026).

Base: the bot's locked MNQ ORB (orb15.trades: 09:00-10:00 range, candle side, first break, stop other edge, 3R, flat 15:55),
per 1 contract. orb15's pnl1 uses $6.10 round trip (2 ticks a side) = the STRESS cost; BASE cost (1 tick a side, $4.10)
adds $2.00 back per trade.

Protocol (fixed before running): in-sample 2010-2018, out-of-sample 2019-2026; sub-periods 2010-13, 2014-18, 2019-22, 2023-26.
One cell per hypothesis is chosen on in-sample only (highest in-sample PF at base cost), then out-of-sample is read once.
The ORB itself loses before 2018, so for these FILTERS the criteria are read relative to the unfiltered ORB (decided before running):
  F1 out-of-sample PF (base cost) >= unfiltered + 0.10, and out-of-sample max drawdown no worse than unfiltered
  F2 filtered minus unfiltered net P&L >= 0 in every sub-period
  F3 plateau: >= 2/3 of in-sample cells beat the unfiltered in-sample PF
  F4 >= 100 out-of-sample trades (else "underpowered")
  The report's absolute bars are also printed (OOS PF >= 1.25 base / >= 1.10 stress; in-sample t >= 2.6).

H1  VIX term-structure regime filter. Signal = prior-session VIX close / VIX3M close (known before 09:00).
    Grid: threshold 0.85 / 0.90 / 0.95 / 1.00 x mode {skip below, half size below} = 8 cells.
    Also: ORB expectancy by ratio quintile (breakpoints from in-sample).
H4  Turn of the month. Day positions: -1 = last trading day of the month, +1.. = first trading days of the next.
    Step 1 diagnostic (stop if it fails): in-sample cash-session (09:30 open -> 16:00 close) return on turn-of-month days
    (-1..+3) minus other days must be > 0 on ES and on NQ. Overnight part reported alongside.
    Step 2 grid: window {-1..+3, -1..+2, +1..+3} x rule {A: skip ORB shorts in the window; B: trade ONLY in the window, longs only} = 6.
    Mirror arm (dash for cash): skip ORB longs on days -5..-3 before month end.
Usage: python h1h4_lab.py <data_dir>"""
import math
import os
import statistics
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import orb15  # noqa: E402

SUBS = ((2010, 2013), (2014, 2018), (2019, 2022), (2023, 2026))
IS_END = 2018


def stats(rows, extra=0.0):
    """rows: list of (date, pnl) per contract; extra added per trade (cost adjustment, applied before weighting)."""
    p = [x for _, x in rows]
    n = len(p)
    if n < 2:
        return dict(n=n, pf=float("nan"), net=sum(p), avg=float("nan"), t=float("nan"), dd=0.0)
    g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
    eq = pk = dd = 0.0
    for x in p:
        eq += x
        pk = max(pk, eq)
        dd = min(dd, eq - pk)
    sd = statistics.stdev(p)
    return dict(n=n, pf=g / lo if lo else float("inf"), net=sum(p), avg=statistics.mean(p),
                t=statistics.mean(p) / (sd / math.sqrt(n)) if sd else 0.0, dd=dd)


def apply(tr, weight, base_cost=True):
    """weight(trade) -> 0, 0.5 or 1. Returns [(date, pnl)] for traded rows."""
    out = []
    for t in tr:
        w = weight(t)
        if w <= 0:
            continue
        pnl = t["pnl1"] + (2.0 if base_cost else 0.0)
        out.append((t["date"], w * pnl))
    return out


def sel(rows, a, b):
    return [r for r in rows if a <= r[0].year <= b]


def fmt(s):
    return f"n {s['n']:4d} · PF {s['pf']:.2f} · ${s['avg']:+6.2f}/trade · net ${s['net']:+8,.0f} · t {s['t']:+.2f} · maxDD ${s['dd']:,.0f}"


def evaluate(name, cells, tr):
    """cells: dict label -> weight fn. Prints grid, picks best in-sample cell, reads OOS once, applies F1-F4."""
    base = apply(tr, lambda t: 1)
    base_st = apply(tr, lambda t: 1, base_cost=False)
    b_is, b_oos = stats(sel(base, 2010, IS_END)), stats(sel(base, IS_END + 1, 2026))
    print(f"\n=== {name} ===")
    print(f"  unfiltered ORB  IS {fmt(b_is)}")
    print(f"  unfiltered ORB OOS {fmt(b_oos)} · stress PF {stats(sel(base_st, IS_END + 1, 2026))['pf']:.2f}")
    print("  in-sample grid (base cost):")
    res = {}
    for lab, fn in cells.items():
        r = apply(tr, fn)
        s = stats(sel(r, 2010, IS_END))
        res[lab] = (r, s)
        print(f"    {lab:<34} {fmt(s)}  ΔPF {s['pf'] - b_is['pf']:+.2f}")
    plateau = sum(s["pf"] > b_is["pf"] for _, s in res.values()) / len(res)
    best = max(res, key=lambda k: res[k][1]["pf"])
    r = res[best][0]
    rs = apply(tr, cells[best], base_cost=False)
    o, os_ = stats(sel(r, IS_END + 1, 2026)), stats(sel(rs, IS_END + 1, 2026))
    print(f"  CHOSEN on in-sample: {best}")
    print(f"  OUT-OF-SAMPLE (read once) base {fmt(o)} · stress PF {os_['pf']:.2f}")
    subd = []
    for a, b in SUBS:
        d = stats(sel(r, a, b))["net"] - stats(sel(base, a, b))["net"]
        subd.append(d)
    print("  filtered − unfiltered net by sub-period: " + " · ".join(f"{a}-{b % 100:02d} ${d:+,.0f}" for (a, b), d in zip(SUBS, subd)))
    f1 = o["pf"] >= b_oos["pf"] + 0.10 and o["dd"] >= b_oos["dd"]
    f2 = all(d >= 0 for d in subd)
    f3 = plateau >= 2 / 3
    f4 = o["n"] >= 100
    print(f"  F1 OOS PF +0.10 & DD no worse: {'PASS' if f1 else 'FAIL'} (ΔPF {o['pf'] - b_oos['pf']:+.2f}, DD ${o['dd']:,.0f} vs ${b_oos['dd']:,.0f})")
    print(f"  F2 every sub-period >= unfiltered: {'PASS' if f2 else 'FAIL'}")
    print(f"  F3 plateau: {100 * plateau:.0f}% of in-sample cells beat unfiltered → {'PASS' if f3 else 'FAIL'}")
    print(f"  F4 OOS trades {o['n']} → {'PASS' if f4 else 'UNDERPOWERED'}")
    ab = o["pf"] >= 1.25 and os_["pf"] >= 1.10
    print(f"  absolute bars (report): OOS PF {o['pf']:.2f} base / {os_['pf']:.2f} stress → {'PASS' if ab else 'FAIL'}; "
          f"in-sample t {res[best][1]['t']:+.2f} (bar 2.6) → {'PASS' if res[best][1]['t'] >= 2.6 else 'FAIL'}")
    verdict = "PASS" if (f1 and f2 and f3 and f4) else "FAIL"
    print(f"  VERDICT {name}: {verdict}")
    return verdict


def vix_ratio(data):
    v = pd.read_csv(os.path.join(data, "VIX.csv"), parse_dates=["date"]).set_index("date")["close"]
    v3 = pd.read_csv(os.path.join(data, "VIX3M.csv"), parse_dates=["date"]).set_index("date")["close"]
    r = (v / v3).dropna()
    return {d.date(): x for d, x in r.items()}


def prior(rmap, keys, d):
    import bisect
    i = bisect.bisect_left(keys, d) - 1
    return rmap[keys[i]] if i >= 0 else None


def daily_returns(path):
    d = pd.read_parquet(path)
    d["t"] = d.ts.dt.tz_localize(None) if d.ts.dt.tz is not None else d.ts
    d["day"] = d.t.dt.date
    d["m"] = d.t.dt.hour * 60 + d.t.dt.minute
    cash = d[(d.m >= 570) & (d.m < 960)]
    g = cash.groupby("day")
    o, c = g.open.first(), g.close.last()
    first_m, last_m = g.m.first(), g.m.last()
    ok = (first_m == 570) & (last_m == 955)                  # full regular sessions only
    df = pd.DataFrame({"o": o, "c": c})[ok]
    df = df[[x.weekday() < 5 for x in df.index]]
    df["cash"] = df.c / df.o - 1
    df["on"] = df.o / df.c.shift(1) - 1
    return df.dropna()


def tom_positions(days):
    """days sorted; returns {day: pos} with -1 = last trading day of month, -2, ... and +1, +2, ... first days."""
    pos = {}
    bym = {}
    for d in days:
        bym.setdefault((d.year, d.month), []).append(d)
    for ds in bym.values():
        for i, d in enumerate(ds):
            pos[d] = (i + 1, -(len(ds) - i))               # (from start, from end)
    return pos


def in_win(pos, d, a, b):
    p = pos.get(d)
    if not p:
        return False
    s, e = p
    ok = False
    if a <= -1 <= b and e >= a and e <= -1 and e >= a:      # end-of-month part
        ok = ok or (a <= e <= -1)
    if b >= 1:
        ok = ok or (max(a, 1) <= s <= b)
    return ok


def main():
    data = sys.argv[1]
    tr, days = orb15.trades(orb15.load(data))
    print(f"MNQ ORB base trades: {len(tr)} ({tr[0]['date']} – {tr[-1]['date']}), per 1 contract")

    # ---------------- H1 ----------------
    rmap = vix_ratio(data)
    keys = sorted(rmap)
    for t in tr:
        t["vr"] = prior(rmap, keys, t["date"])
    tr = [t for t in tr if t["vr"] is not None]
    cells = {}
    for th in (0.85, 0.90, 0.95, 1.00):
        cells[f"skip if ratio < {th:.2f}"] = (lambda th: lambda t: 1 if t["vr"] >= th else 0)(th)
        cells[f"half if ratio < {th:.2f}"] = (lambda th: lambda t: 1 if t["vr"] >= th else 0.5)(th)
    v1 = evaluate("H1 VIX/VIX3M regime filter on MNQ ORB", cells, tr)
    is_r = sorted(t["vr"] for t in tr if t["date"].year <= IS_END)
    qs = [is_r[int(len(is_r) * k / 5)] for k in (1, 2, 3, 4)]
    print(f"  quintile breakpoints (in-sample): {', '.join(f'{q:.3f}' for q in qs)}")
    base = apply(tr, lambda t: 1)
    for lab, a, b in (("in-sample 2010-18", 2010, IS_END), ("out-of-sample 2019-26", IS_END + 1, 2026)):
        row = []
        for k in range(5):
            lo = qs[k - 1] if k else -1
            hi = qs[k] if k < 4 else 99
            rr = [(t["date"], t["pnl1"] + 2.0) for t in tr if a <= t["date"].year <= b and lo <= t["vr"] < hi]
            s = stats(rr)
            row.append(f"Q{k + 1} ${s['avg']:+.1f} PF {s['pf']:.2f} n{s['n']}")
        print(f"  by ratio quintile, {lab}: " + " | ".join(row))

    # ---------------- H4 ----------------
    print("\n=== H4 step 1: turn-of-month diagnostic (in-sample 2010-2018; out-of-sample shown for information) ===")
    diag_ok = True
    for sym in ("es", "nq"):
        df = daily_returns(os.path.join(data, f"{sym}_5m.parquet"))
        pos = tom_positions(list(df.index))
        df["tom"] = [in_win(pos, d, -1, 3) for d in df.index]
        for lab, a, b in (("IS", 2010, IS_END), ("OOS", IS_END + 1, 2026)):
            x = df[[a <= d.year <= b for d in df.index]]
            out = []
            for col in ("cash", "on"):
                t_, o_ = x[x.tom][col], x[~x.tom][col]
                diff = t_.mean() - o_.mean()
                se = math.sqrt(t_.var() / len(t_) + o_.var() / len(o_))
                out.append(f"{'cash 09:30-16:00' if col == 'cash' else 'overnight'}: TOM {1e4 * t_.mean():+.1f}bp vs other {1e4 * o_.mean():+.1f}bp "
                           f"(diff {1e4 * diff:+.1f}bp, t {diff / se:+.2f}, n {len(t_)})")
                if lab == "IS" and col == "cash" and diff <= 0:
                    diag_ok = False
            print(f"  {sym.upper()} {lab}: " + " · ".join(out))
    print(f"  diagnostic: {'PASS (cash-session premium > 0 on both) → run step 2' if diag_ok else 'FAIL → H4 dropped as pre-registered'}")

    nq_days = sorted({t["date"] for t in tr} | set(days))
    pos = tom_positions(nq_days)
    if diag_ok:
        cells = {}
        for a, b, wl in ((-1, 3, "-1..+3"), (-1, 2, "-1..+2"), (1, 3, "+1..+3")):
            cells[f"A skip shorts in {wl}"] = (lambda a, b: lambda t: 0 if (in_win(pos, t["date"], a, b) and t["side"] < 0) else 1)(a, b)
            cells[f"B only {wl}, longs only"] = (lambda a, b: lambda t: 1 if (in_win(pos, t["date"], a, b) and t["side"] > 0) else 0)(a, b)
        evaluate("H4 turn-of-month ORB filter", cells, tr)
    mirror = {"skip longs on days -5..-3": lambda t: 0 if (pos.get(t["date"]) and -5 <= pos[t["date"]][1] <= -3 and t["side"] > 0) else 1}
    evaluate("H4 mirror arm (dash for cash)", mirror, tr)


if __name__ == "__main__":
    main()
