"""Order-flow lab (Dec 2 2026): does aggressive buy / sell volume (delta) make ORB-style trades win more often?
Data: NQ research dataset of TamaraKGreen/nq-futures-stats-research (1-minute bars with aggressor buy / sell
volume and delta, 2020-01-02 -> 2026-11-24), read as data only. Treated as MNQ ($2/pt, $1.55 + 1 tick per side).
DESIGN on the repo's own dev split (to 2025-07-09); CHECK once on its out-of-time split (2025-07-10 ->).
Note: from 2026-04-30 delta is up-tick / down-tick volume (0.97 correlated with aggressor delta).

Grid fixed before running (34 configs). Range = 09:00-10:00; entries 10:00-15:00; flat 15:55; one trade a day.
  F1 ORB + range delta    the bot's ORB (candle side, first break on the side, stop order at the edge),
                          filter: none | 09:00-10:00 net delta agrees with the side | agrees and |delta| above
                          its 20-day median; stop {other edge, mid}; target {1, 1.5, 3}R
  F2 Break-bar delta      first 5-minute bar to close beyond either edge, with that bar's delta in the break
                          direction >= k x the mean |delta| of the 09:00-10:00 bars (k 1 | 2); market entry at
                          the next bar's open; stop {other edge, mid}; target {1, 1.5, 3}R
  F3 Absorption fade      first 5-minute bar to TRADE beyond an edge whose delta is AGAINST the break
                          (|delta| >= k x mean, k 0 | 1); fade at the next open; stop one tick beyond that bar's
                          extreme; target {1, 1.5}R
Usage: python -I orderflow_lab.py <repo_dir>"""
import itertools
import math
import os
import statistics
import sys

import pandas as pd

PV, TICK = 2.0, 0.25
COST = 2 * (1.55 + TICK * PV) / PV          # points per round trip
CUT = pd.Timestamp("2025-07-10").date()


def load(repo):
    d = pd.concat(pd.read_parquet(os.path.join(repo, "research", "data", f"nq_1min_2020_2026_{s}.parquet"),
                                  columns=["ts", "open", "high", "low", "close", "volume", "delta", "partial_sess"])
                  for s in ("dev", "oot"))
    d = d[~d.partial_sess].set_index("ts").sort_index()
    m = d.index.hour * 60 + d.index.minute
    d = d[(m >= 9 * 60) & (m < 16 * 60) & (d.index.day_of_week < 5)]
    b = d.resample("5min", label="left", closed="left").agg({"open": "first", "high": "max", "low": "min",
                                                             "close": "last", "volume": "sum", "delta": "sum"}).dropna(subset=["open"])
    days = {}
    for t, o, h, l_, c, dl in zip(b.index, b.open, b.high, b.low, b.close, b.delta):
        days.setdefault(t.date(), []).append((t.hour * 60 + t.minute, o, h, l_, c, dl))
    return {k: v for k, v in sorted(days.items()) if len(v) >= 80}


def finish(after, j0, d, e, s, k, entry_bar_stop_only):
    risk = d * (e - s)
    if risk <= TICK:
        return None
    t = e + d * k * risk
    for j in range(j0, len(after)):
        x = after[j]
        if (x[3] <= s) if d == 1 else (x[2] >= s):
            return (d, d * ((s if (j == j0 or d * (x[1] - s) > 0) else x[1]) - e) - COST, risk)
        if not (entry_bar_stop_only and j == j0) and ((x[2] >= t) if d == 1 else (x[3] <= t)):
            return (d, d * (t - e) - COST, risk)
    return (d, d * (after[-1][4] - e) - COST, risk)


def trade(bars, fam, a, stopm, k, med_abs):
    orb = [x for x in bars if x[0] < 10 * 60]
    after = [x for x in bars if 10 * 60 <= x[0] < 15 * 60 + 55]
    if len(orb) < 10 or not after:
        return None
    hi, lo = max(x[2] for x in orb), min(x[3] for x in orb)
    mid = (hi + lo) / 2
    rdelta = sum(x[5] for x in orb)
    mabs = statistics.mean(abs(x[5]) for x in orb) or 1.0
    stop_for = lambda d: (lo if d == 1 else hi) if stopm == "edge" else mid
    if fam == "F1":
        side = 1 if orb[-1][4] > orb[0][1] else -1 if orb[-1][4] < orb[0][1] else 0
        if not side:
            return None
        if a in ("agree", "agree+big") and rdelta * side <= 0:
            return None
        if a == "agree+big" and (med_abs is None or abs(rdelta) <= med_abs):
            return None
        edge = hi if side == 1 else lo
        for j, x in enumerate(after):
            if x[0] >= 15 * 60:
                return None
            up, dn = x[2] >= hi, x[3] <= lo
            if up or dn:
                if (up and dn) or (1 if up else -1) != side:
                    return None
                e = max(edge, x[1]) if side == 1 else min(edge, x[1])
                return finish(after, j, side, e, stop_for(side), k, True)
        return None
    if fam == "F2":
        for j, x in enumerate(after[:-1]):
            if x[0] >= 15 * 60:
                return None
            d = 1 if x[4] > hi else -1 if x[4] < lo else 0
            if d:
                if x[5] * d < a * mabs:
                    return None                     # first close-break is not confirmed: no trade today
                nx = after[j + 1]
                return finish(after, j + 1, d, nx[1], stop_for(d), k, False)
        return None
    # F3 absorption fade
    for j, x in enumerate(after[:-1]):
        if x[0] >= 15 * 60:
            return None
        up, dn = x[2] >= hi, x[3] <= lo
        if up and dn:
            return None
        if up or dn:
            brk = 1 if up else -1
            if x[5] * brk < 0 and abs(x[5]) >= a * mabs:
                d = -brk
                s = (x[2] + TICK) if d == -1 else (x[3] - TICK)
                return finish(after, j + 1, d, after[j + 1][1], s, k, False)
            return None
    return None


def st(p, R):
    n = len(p)
    if n < 5:
        return f"{n} trades"
    m, s = statistics.mean(p), statistics.stdev(p)
    g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
    return (f"{n:4d} tr · win {100 * sum(x > 0 for x in p) / n:3.0f}% · avg {statistics.mean(R):+.3f}R · "
            f"{m * PV:+7.2f} $/ct · PF {g / lo if lo else 0:4.2f} · t {m / (s / math.sqrt(n)) if s else 0:+5.2f}")


def main():
    days = load(sys.argv[1])
    dl = list(days)
    rd = {d: sum(x[5] for x in days[d] if x[0] < 10 * 60) for d in dl}
    med = {d: (statistics.median(abs(rd[x]) for x in dl[i - 20:i]) if i >= 20 else None) for i, d in enumerate(dl)}
    grid = [("F1", a, s, k) for a, s, k in itertools.product(("none", "agree", "agree+big"), ("edge", "mid"), (1.0, 1.5, 3.0))]
    grid += [("F2", a, s, k) for a, s, k in itertools.product((1.0, 2.0), ("edge", "mid"), (1.0, 1.5, 3.0))]
    grid += [("F3", a, "bar", k) for a, k in itertools.product((0.0, 1.0), (1.0, 1.5))]
    rows = []
    for fam, a, s, k in grid:
        tr = {d: trade(days[d], fam, a, s, k, med[d]) for d in dl}
        tr = {d: t for d, t in tr.items() if t}
        dev = [t for d, t in tr.items() if d < CUT]
        oot = [t for d, t in tr.items() if d >= CUT]
        yrs = sorted({d.year for d in tr if d < CUT})
        ypos = sum(1 for y in yrs if sum(t[1] for d, t in tr.items() if d.year == y and d < CUT) > 0)
        p = [t[1] for t in dev]
        m, sd = (statistics.mean(p), statistics.stdev(p)) if len(p) > 4 else (0, 1)
        g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
        rows.append(dict(name=f"{fam} · {a} · stop {s} · {k}R", dev=dev, oot=oot, ypos=ypos, ny=len(yrs),
                         t=m / (sd / math.sqrt(len(p))) if len(p) > 4 and sd else 0, pf=g / lo if lo else 0))
    rows.sort(key=lambda r: -r["t"])
    print(f"MNQ order-flow lab · NQ 1-minute with delta · DESIGN {dl[0]} – 2025-07-09 · CHECK 2025-07-10 – {dl[-1]} · {len(rows)} configs")
    print("\nDESIGN period, all configs ranked by t:")
    for r in rows:
        print(f"  {r['name']:<34} {st([t[1] for t in r['dev']], [t[1] / t[2] for t in r['dev']])} · years + {r['ypos']}/{r['ny']}")
    short = [r for r in rows if r["pf"] > 1 and r["ypos"] >= 4][:3]
    print("\nSHORTLIST (top 3 by design t with PF > 1 and 4+ of 6 years positive) → CHECK period, looked at once:")
    if not short:
        print("  none qualifies")
    for r in short:
        print(f"  {r['name']:<34} design: {st([t[1] for t in r['dev']], [t[1] / t[2] for t in r['dev']])}")
        print(f"  {'':<34} check:  {st([t[1] for t in r['oot']], [t[1] / t[2] for t in r['oot']])}")
    base = next(r for r in rows if r["name"] == "F1 · none · stop edge · 3.0R")
    print(f"\nReference, the bot as is (F1 · none · edge · 3R): design {st([t[1] for t in base['dev']], [t[1] / t[2] for t in base['dev']])}")
    print(f"{'':<54}check  {st([t[1] for t in base['oot']], [t[1] / t[2] for t in base['oot']])}")


if __name__ == "__main__":
    main()
