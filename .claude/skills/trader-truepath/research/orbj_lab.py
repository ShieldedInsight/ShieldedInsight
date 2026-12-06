"""15-year test of the ORB-J Replica core rules on MES (ES 5-minute data, Dec 2011 - Jul 2026), Dec 6 2026.
Rules (from TruePath_ORBJ_Replica v1.2): opening range; LONG signal = a 5-minute close crossing above the range high
(SHORT: below the low); entry at the next bar's open; stop = other edge -/+ factor x range; partial exits: each target
step (tPer x range beyond the edge) closes 20% of the remaining contracts (min 1); the rest exits at 15:55 (prop-safe;
Tradeify closes by 16:45). One position a day, entries 08:00-11:00 ET. Sizing: 0.75% of $50K = $375 risk,
contracts = floor($375 / (stop distance x $5 + costs)), skip at 0. Costs $1.55 per contract per side + 2 ticks slippage
per side (the export's settings). Runners off (not modelled).
Grid fixed before running (16 configs):
  range        cash open 09:30-09:45 | overnight 18:00-18:30 (what the export actually used)
  targets      50% steps, CLOSE beyond the target -> exit next open (ORB-J default) | 100% steps, limit on touch (export)
  stop factor  0.5 (export) | 1.0 (default)
  free trade   off | on (stop to entry once the trade is +1 x range)
Choose on 2012-2021, check 2022-2026; then per $80 Tradeify 50K purchase for the shortlist.
Usage: python orbj_lab.py <data_dir>"""
import itertools
import math
import os
import random
import statistics
import sys

import pandas as pd

import eval_levers as EL

PV, TICK = 5.0, 0.25
SIDE_COST = 1.55 + 2 * TICK * PV          # $ per contract per side
RISK = 375.0


def sessions(data):
    d = pd.read_parquet(os.path.join(data, "es_5m.parquet"))
    d["m"] = d.ts.dt.hour * 60 + d.ts.dt.minute
    d["sess"] = (d.ts + pd.Timedelta(hours=6)).dt.date
    out = {}
    for s, g in d.groupby("sess", sort=True):
        if pd.Timestamp(s).weekday() >= 5:
            continue
        bars = list(zip(g.m, g.open, g.high, g.low, g.close))
        rth = [b for b in bars if 570 <= b[0] < 960]
        if len(rth) >= 75 and rth[-1][0] >= 950:
            out[s] = bars
    return out


def day(bars, rng, tmode, slf, free):
    if rng == "cash":
        orb = [b for b in bars if 570 <= b[0] < 585]
        start = 585
    else:
        orb = [b for b in bars if 1080 <= b[0] < 1110]
        start = 1110
    if len(orb) < 2:
        return None
    hi, lo = max(b[2] for b in orb), min(b[3] for b in orb)
    w = hi - lo
    if w <= 0:
        return None
    # bars in time order after the range, through 15:55 (overnight bars first for the overnight range)
    seq = [b for b in bars if (b[0] >= start or b[0] < 18 * 60) and not (1080 <= b[0] < start)]
    seq = [b for b in bars if b[0] >= start] + [b for b in bars if b[0] < 1080] if rng == "overnight" else [b for b in bars if b[0] >= start]
    seq = [b for b in seq if not (960 <= b[0] < 1080) or rng == "overnight"]
    tper, close_mode = (0.5, True) if tmode == "close50" else (1.0, False)
    step = tper * w
    for i in range(1, len(seq) - 1):
        m = seq[i][0]
        if not (8 * 60 <= m < 11 * 60):
            continue
        pc, c = seq[i - 1][4], seq[i][4]
        d = 1 if (pc <= hi < c) else -1 if (pc >= lo > c) else 0
        if not d:
            continue
        e = seq[i + 1][1]
        stop = (lo - slf * w) if d == 1 else (hi + slf * w)
        sd = d * (e - stop)
        if sd <= TICK:
            return None
        q = int(RISK // (sd * PV + 2 * SIDE_COST))
        if q < 1:
            return 0.0
        rem, pnl, k = q, -q * SIDE_COST, 1
        edge = hi if d == 1 else lo
        while d * (edge + d * k * step - e) <= 0:          # skip targets behind the entry (the v1.2 fix)
            k += 1
        freed = False
        pending = 0
        for j in range(i + 1, len(seq)):
            b = seq[j]
            if b[0] >= 15 * 60 + 55 and b[0] < 18 * 60:
                break
            if pending:                                    # close-mode partial fills at this bar's open
                pnl += pending * (d * (b[1] - e) * PV - SIDE_COST)
                rem -= pending
                pending = 0
            if (b[3] <= stop) if d == 1 else (b[2] >= stop):
                px = stop if (j == i + 1 or d * (b[1] - stop) > 0) else b[1]
                return pnl + rem * (d * (px - e) * PV - SIDE_COST)
            tgt = edge + d * k * step
            if rem > 0:
                if close_mode and ((b[4] >= tgt) if d == 1 else (b[4] <= tgt)) and j + 1 < len(seq):
                    pending = min(rem, max(1, round(rem * 0.2)))
                    k += 1
                elif not close_mode and j > i + 1 and ((b[2] >= tgt) if d == 1 else (b[3] <= tgt)):
                    x = min(rem, max(1, round(rem * 0.2)))
                    pnl += x * (d * (tgt - e) * PV - SIDE_COST)
                    rem -= x
                    k += 1
            if rem == 0:
                return pnl
            fav = (b[2] - e) if d == 1 else (e - b[3])
            if free and not freed and fav >= w:
                stop = e
                freed = True
        last = seq[j - 1] if j > i + 1 else seq[i + 1]
        return pnl + rem * (d * (last[4] - e) * PV - SIDE_COST)
    return None


def pf(x):
    g, l_ = sum(v for v in x if v > 0), -sum(v for v in x if v < 0)
    return g / l_ if l_ else float("nan")


def main():
    S = sessions(sys.argv[1])
    days = sorted(S)
    rows = []
    for rng, tm, slf, fr in itertools.product(("cash", "overnight"), ("close50", "touch100"), (0.5, 1.0), (False, True)):
        res = {d: day(S[d], rng, tm, slf, fr) for d in days}
        s = pd.Series({d: (v or 0.0) for d, v in res.items()})
        cols = []
        for a, b in ((2012, 2021), (2022, 2026)):
            t = [v for d, v in res.items() if v and a <= d.year <= b]
            x = s[s.index.map(lambda d: a <= d.year <= b)]
            eq = x.cumsum()
            sd_ = statistics.stdev(t) if len(t) > 2 else 1
            cols.append((len(t), 100 * sum(v > 0 for v in t) / max(1, len(t)), pf(t), sum(t), (eq - eq.cummax()).min(),
                         statistics.mean(t) / (sd_ / math.sqrt(len(t))) if len(t) > 2 else 0))
        rows.append((f"{rng:<9} {tm:<8} stop {slf} free {'on ' if fr else 'off'}", cols, s))
    rows.sort(key=lambda r: -r[1][0][5])
    print("ORB-J core rules on MES · 15 years · $375 risk (0.75% of $50K) · after costs · ranked by 2012-21 t")
    for name, c, _ in rows:
        a, b = c
        print(f"  {name}  2012-21: {a[0]:4d} tr win {a[1]:3.0f}% PF {a[2]:4.2f} net ${a[3]:+8,.0f} DD ${a[4]:+7,.0f} t {a[5]:+5.2f}  |  "
              f"2022-26: {b[0]:4d} tr win {b[1]:3.0f}% PF {b[2]:4.2f} net ${b[3]:+8,.0f} DD ${b[4]:+7,.0f} t {b[5]:+5.2f}")
    short = [r for r in rows if r[1][0][2] > 1][:3]
    print("\nSHORTLIST (top 3 by 2012-21 t with PF > 1) · per $80 Tradeify 50K purchase (pass · days→pass · paid · days→1st payout · $)  2018-26 | 2022-26 | bootstrap")
    if not short:
        print("  none: no configuration made money in 2012-2021")
    pol = dict(eval=400.0, funded=400.0)
    for name, c, s in short:
        dates, pnl = list(s.index), list(s.values)
        views = [[EL.account({q: pnl for q in EL.RISKS}, i, pol) for i, d in enumerate(dates) if d.year >= lo] for lo in (2018, 2022)]
        i0 = next(i for i, d in enumerate(dates) if d.year >= 2018)
        bs, rg, bo = pnl[i0:], random.Random(4), []
        for _ in range(1500):
            q = []
            while len(q) < 504:
                j = rg.randrange(0, len(bs) - 20)
                q += bs[j:j + 20]
            bo.append(EL.account({k: q[:504] for k in EL.RISKS}, 0, pol))
        views.append(bo)
        txt = []
        for outs in views:
            n = len(outs)
            ps = [o for o in outs if o[0] == "pass"]
            paid = [o for o in outs if o[2] is not None]
            txt.append(f"{100 * len(ps) / n:3.0f}% {statistics.median([o[1] for o in ps]) if ps else float('nan'):3.0f}d {100 * len(paid) / n:3.0f}% {statistics.median([o[2] for o in paid]) if paid else float('nan'):3.0f}d ${statistics.mean(o[3] for o in outs):5,.0f}")
        print(f"  {name}  {' | '.join(txt)}")


if __name__ == "__main__":
    main()
