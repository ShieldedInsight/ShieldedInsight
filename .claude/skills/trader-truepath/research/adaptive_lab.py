"""Adaptive day-type strategy (Dec 5 2026): scalp the range on compressed days, ride the trend on displacement days.
MNQ, 15-year NQ 5-minute data, $400 risk a trade, $1.55 + 1 tick per side, flat 15:55. Day types decided at 10:00 with
WALK-FORWARD thresholds (expanding quantiles of earlier days only):
  displacement day  |09:00-10:00 body| / 14-day ATR in the top third
  compressed day    09:00-10:00 range / ATR in the bottom third AND ATR below its 60-day median (atr_reg < 1)
  other days        middle
Legs fixed before running:
  CONT-a  displacement days: v1.9 ORB entry (candle side, first break), normal 3R / wide capped 1.5x
  CONT-b  displacement days: same entry, no target, stop only, hold to 15:55 ("stay in the trend")
  CONT-c  displacement days: same entry, after +1R trail the stop 1R behind the best price
  SCALP-a compressed days: fade the range edges 10:00-14:00 (limit sell at the high / buy at the low), stop 0.5 x range
          beyond the edge, target the range midpoint (1:1), up to 3 trades a day
  SCALP-b as SCALP-a, stop 0.25 x range, target 0.25 x range inside the edge (1:1, quicker)
  BREAK   compressed days: plain v1.9 ORB (for comparison: are compressed days better as breakouts?)
Adaptive books: CONT-x on displacement days + SCALP-x on compressed days (+ v1.9 ML on the rest, or nothing).
Scored 2012-21 (choose) / 2022-26 (check), and per $80 Tradeify 50K purchase.
Usage: python adaptive_lab.py <data_dir>"""
import math
import random
import statistics
import sys

import pandas as pd

import exit_lab as E
import eval_levers as EL
import ml_audit as A
import ml_orb as MO
import wide_lab as W
from payout_lab import load_days

PV, TICK, RISK = 2.0, 0.25, 400.0
COST = 2 * (1.55 + TICK * PV)


def orb_cont(dd, mode):
    bars = dd["bars"]
    orb = [x for x in bars if 9 * 60 <= x[0] < 10 * 60]
    after = [x for x in bars if 10 * 60 <= x[0] < 15 * 60 + 55]
    if len(orb) < 10 or not after:
        return 0.0
    hi, lo = max(x[2] for x in orb), min(x[3] for x in orb)
    side = 1 if orb[-1][4] > orb[0][1] else -1 if orb[-1][4] < orb[0][1] else 0
    if not side:
        return 0.0
    w, edge = hi - lo, (hi if side == 1 else lo)
    for j, x in enumerate(after):
        if x[0] >= 15 * 60:
            return 0.0
        up, dn = x[2] >= hi, x[3] <= lo
        if not (up or dn):
            continue
        if (up and dn) or (1 if up else -1) != side:
            return 0.0
        e = max(edge, x[1]) if side == 1 else min(edge, x[1])
        q, sd, k = int(RISK // (w * PV + COST)), w, 3.0
        if q < 1:
            q, sd, k = 1, math.floor((RISK - COST) / PV / TICK) * TICK, 1.5
        stop = e - side * sd
        tgt = None if mode in ("b", "c") else e + side * k * sd
        best = e
        for jj in range(j, len(after)):
            b = after[jj]
            if (b[3] <= stop) if side == 1 else (b[2] >= stop):
                px = stop if (jj == j or side * (b[1] - stop) > 0) else b[1]
                return q * (side * (px - e) * PV - COST)
            if tgt is not None and jj > j and ((b[2] >= tgt) if side == 1 else (b[3] <= tgt)):
                return q * (side * (tgt - e) * PV - COST)
            best = max(best, b[2]) if side == 1 else min(best, b[3])
            if mode == "c" and side * (best - e) >= sd:
                ns = best - side * sd
                stop = max(stop, ns) if side == 1 else min(stop, ns)
        return q * (side * (after[-1][4] - e) * PV - COST)
    return 0.0


def scalp(dd, mode):
    bars = dd["bars"]
    orb = [x for x in bars if 9 * 60 <= x[0] < 10 * 60]
    after = [x for x in bars if 10 * 60 <= x[0] < 15 * 60 + 55]
    if len(orb) < 10 or not after:
        return 0.0
    hi, lo = max(x[2] for x in orb), min(x[3] for x in orb)
    w = hi - lo
    sdist = (0.5 if mode == "a" else 0.25) * w
    tdist = (0.5 if mode == "a" else 0.25) * w
    if sdist <= 2 * TICK:
        return 0.0
    q = int(RISK // (sdist * PV + COST))
    if q < 1:
        return 0.0
    total, n, j = 0.0, 0, 0
    while j < len(after) and n < 3:
        x = after[j]
        if x[0] >= 14 * 60:
            break
        d = -1 if x[2] >= hi else 1 if x[3] <= lo else 0
        if x[2] >= hi and x[3] <= lo:
            break
        if not d:
            j += 1
            continue
        e = hi if d == -1 else lo
        stop, tgt = e - d * sdist, e + d * tdist
        res, jx = None, j
        for jj in range(j, len(after)):
            b = after[jj]
            if (b[3] <= stop) if d == 1 else (b[2] >= stop):
                res, jx = stop, jj
                break
            if jj > j and ((b[2] >= tgt) if d == 1 else (b[3] <= tgt)):
                res, jx = tgt, jj
                break
        if res is None:
            res, jx = after[-1][4], len(after) - 1
        total += q * (d * (res - e) * PV - COST)
        n += 1
        j = jx + 1
    return total


def pf(x):
    x = x[x != 0]
    g, l_ = x[x > 0].sum(), -x[x < 0].sum()
    return g / l_ if l_ else float("nan")


def main():
    data = sys.argv[1]
    df = A.build(data, "nq")
    D = {dd["date"]: dd for dd in load_days(data, "nq")}
    df = df[df.index.isin(D.keys())]
    disp = (df.body.abs() * df.or_atr)
    t_disp = disp.expanding(min_periods=250).quantile(0.67).shift(1)
    t_comp = df.or_atr.expanding(min_periods=250).quantile(0.33).shift(1)
    is_disp = disp >= t_disp
    is_comp = (df.or_atr <= t_comp) & (df.atr_reg < 1.0) & ~is_disp
    base = pd.Series({d: (lambda r: r["pnl"] if r and r["taken"] else 0.0)(W.day_result(D[d], 0, "D")) for d in df.index})
    win = (base > 0).astype(float).where(base != 0)
    p, thr = MO.walk(MO.side_adjust(df), win, range(2012, 2027), "clf", keep=0.60)
    ml_keep = (p >= thr).fillna(False)
    v19 = pd.Series({d: (E.trade(D[d], "V1") or 0.0) if ml_keep.get(d, False) else 0.0 for d in df.index})
    legs = {}
    for m in "abc":
        legs[f"CONT-{m}"] = pd.Series({d: orb_cont(D[d], m) if is_disp.get(d, False) else 0.0 for d in df.index})
    for m in "ab":
        legs[f"SCALP-{m}"] = pd.Series({d: scalp(D[d], m) if is_comp.get(d, False) else 0.0 for d in df.index})
    legs["BREAK (compressed)"] = pd.Series({d: orb_cont(D[d], "a") if is_comp.get(d, False) else 0.0 for d in df.index})
    other = ~is_disp & ~is_comp
    legs["v1.9 ML (all days)"] = v19
    print("Day types (walk-forward): displacement", int(is_disp.sum()), "· compressed", int(is_comp.sum()), "· other", int(other.sum()), "of", len(df))
    print("\nLEGS on their own days · per trade-day, after costs   (2012-21 choose | 2022-26 check)")
    for name, s in legs.items():
        cols = []
        for a, b in ((2012, 2021), (2022, 2026)):
            x = s[s.index.map(lambda d: a <= d.year <= b)]
            t = x[x != 0]
            cols.append(f"{len(t):4d} days · win {100 * (t > 0).mean():3.0f}% · {t.mean():+6.1f} $/day traded · PF {pf(t):4.2f} · net ${t.sum():+8,.0f}")
        print(f"  {name:<20} {cols[0]}  |  {cols[1]}")
    books = {
        "v1.9 ML (current)": v19,
        "CONT-a + SCALP-a": legs["CONT-a"] + legs["SCALP-a"],
        "CONT-b + SCALP-a": legs["CONT-b"] + legs["SCALP-a"],
        "CONT-a + SCALP-b": legs["CONT-a"] + legs["SCALP-b"],
        "ADAPTIVE: CONT-a + SCALP-a + v1.9 on other days": legs["CONT-a"] + legs["SCALP-a"] + v19.where(other, 0.0),
        "v1.9 on displacement + other, skip compressed": v19.where(~is_comp, 0.0),
    }
    print("\nBOOKS · per $80 Tradeify 50K purchase: pass · days→pass · paid · days→1st payout · $   (2018-26 | 2022-26 | bootstrap)   ·  2022-26 $/day")
    pol = dict(eval=400.0, funded=400.0)
    for name, s in books.items():
        dates, pnl = list(s.index), list(s.values)
        views = [[EL.account({q: pnl for q in EL.RISKS}, i, pol) for i, d in enumerate(dates) if d.year >= lo] for lo in (2018, 2022)]
        i0 = next(i for i, d in enumerate(dates) if d.year >= 2018)
        bs, rng, bo = pnl[i0:], random.Random(4), []
        for _ in range(1500):
            seq = []
            while len(seq) < 504:
                j = rng.randrange(0, len(bs) - 20)
                seq += bs[j:j + 20]
            bo.append(EL.account({q: seq[:504] for q in EL.RISKS}, 0, pol))
        views.append(bo)
        txt = []
        for outs in views:
            n = len(outs)
            ps = [o for o in outs if o[0] == "pass"]
            paid = [o for o in outs if o[2] is not None]
            txt.append(f"{100 * len(ps) / n:3.0f}% {statistics.median([o[1] for o in ps]) if ps else float('nan'):3.0f}d {100 * len(paid) / n:3.0f}% {statistics.median([o[2] for o in paid]) if paid else float('nan'):3.0f}d ${statistics.mean(o[3] for o in outs):5,.0f}")
        x = s[s.index.map(lambda d: d.year >= 2022)]
        print(f"  {name:<46} {' | '.join(txt)}  ·  {x.mean():+5.1f}")


if __name__ == "__main__":
    main()
