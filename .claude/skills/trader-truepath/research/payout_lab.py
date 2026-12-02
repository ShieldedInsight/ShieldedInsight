"""Payout lab (Dec 2 2026): strategies built for FREQUENT prop payouts, scored on account economics.
15-year 5-minute NQ (as MNQ) and ES (as MES) bars from load15y.py. One trade a day per config.
Choose on evaluations started 2011-2021, check once on starts 2022-2026. Rules fixed before running.

Families (RTH, entries 10:00-15:00 unless stated, flat 15:55, conservative fills: a stop order's
entry bar can only stop out; a bar touching stop and target = stop):
  1 ORB (bot entry)   09:00-10:00 range, candle side, first break on that side; stop {other edge, mid};
                      target {0.5, 0.75, 1, 1.5, 3}R
  2 IB breakout       09:30-10:30 range, first break either way from 10:30; stop {other side, mid};
                      target {0.5, 0.75, 1, 1.5}R
  3 30-min momentum   market at 10:00 in the direction of 09:30-10:00; stop the 09:30-10:00 opposite
                      extreme; target {0.5, 0.75, 1, 1.5}R or end of day
  4 Prior-day H/L     stop entry at yesterday's RTH high / low from 09:35; stop k x daily ATR
                      (k 0.25 | 0.5); target {0.5, 1, 1.5}R
  5 Gap               |09:30 open - prior close| > g x daily ATR (g 0.1 | 0.3); market at 09:35;
                      fade or go with it; stop 0.5 daily ATR; target gap fill (fade) / 1R
  6 NR7 breakout      only after an NR7 day: 09:30-10:00 range, first break either way; stop other
                      side; target {0.5, 1, 1.5, 3}R
  7 Turn of month     last trading day + first 3 of the month: long at 09:30; stop {0.5, 1} daily
                      ATR; exit {15:55, 1R}
Account: Tradeify Select 50K (target $3,000, $2,000 EOD trailing locking at start, 40% consistency,
3+ days), Flex funded (5 winning days, 50% of profit, cap $2,500, min $250). Risk $300 / $400 / $500,
contracts = risk / (stop distance x point value + costs), skip at 0.
Usage: python payout_lab.py <data_dir> [nq es]"""
import itertools
import math
import os
import statistics
import sys

import pandas as pd

PV = {"nq": 2.0, "es": 5.0}
NAME = {"nq": "MNQ", "es": "MES"}
SPLIT = 2022


def hm(t):
    return t.hour * 60 + t.minute


def load_days(data, sym):
    d = pd.read_parquet(os.path.join(data, f"{sym}_5m.parquet"))
    days = {}
    for t, o, h, l_, c in zip(d.ts, d.open, d.high, d.low, d.close):
        t = t.to_pydatetime()
        m = hm(t)
        if 9 * 60 <= m < 16 * 60 and t.weekday() < 5:
            days.setdefault(t.date(), []).append((m, o, h, l_, c))
    out = []
    for dte in sorted(days):
        b = days[dte]
        rth = [x for x in b if 9 * 60 + 30 <= x[0] < 16 * 60]
        if len(rth) < 75 or rth[-1][0] < 15 * 60 + 50:            # skip early closes / gaps
            continue
        out.append({"date": dte, "bars": b, "rth": rth, "o": rth[0][1], "h": max(x[2] for x in rth),
                    "l": min(x[3] for x in rth), "c": rth[-1][4]})
    for i, dd in enumerate(out):                                    # prior-day context, no look-ahead
        if i >= 15:
            p = out[i - 1]
            dd["pc"], dd["ph"], dd["pl"] = p["c"], p["h"], p["l"]
            dd["datr"] = statistics.mean(x["h"] - x["l"] for x in out[i - 14:i])
            dd["nr7"] = (p["h"] - p["l"]) <= min(x["h"] - x["l"] for x in out[i - 7:i])
        nxt = out[i + 1]["date"] if i + 1 < len(out) else None
        k = 0
        while i - k >= 0 and out[i - k]["date"].month == dd["date"].month and out[i - k]["date"].year == dd["date"].year:
            k += 1
        dd["tom"] = (nxt is not None and nxt.month != dd["date"].month) or k <= 3
    return out


def simulate(bars, side, entry, stop, tgt, start, end, kind, tick, cost_pts):
    """kind 'stop': resting stop at `entry` (side may be 0 = either edge given as entry=(hi, lo));
    'market': fill at the open of the first bar at/after `start`. Returns (side, pts, stop_dist) or None."""
    after = [x for x in bars if x[0] >= start and x[0] < 15 * 60 + 55]
    fill_i = None
    if kind == "market":
        if not after:
            return None
        fill_i, e = 0, after[0][1]
    else:
        for i, x in enumerate(after):
            if x[0] >= end:
                return None
            if side == 0:
                hi, lo = entry
                up, dn = x[2] >= hi, x[3] <= lo
                if up and dn:
                    return None
                if up or dn:
                    side = 1 if up else -1
                    e = max(hi, x[1]) if up else min(lo, x[1])
                    stop, tgt = stop[side], tgt[side]
                    fill_i = i
                    break
            else:
                if (x[2] >= entry) if side == 1 else (x[3] <= entry):
                    e = max(entry, x[1]) if side == 1 else min(entry, x[1])
                    fill_i = i
                    break
        if fill_i is None:
            return None
    if callable(stop):
        stop = stop(e)
    if callable(tgt):
        tgt = tgt(e, stop)
    sd = side * (e - stop)
    if sd <= tick or (tgt is not None and side * (tgt - e) <= 0):
        return None
    x_px = None
    for j in range(fill_i, len(after)):
        x = after[j]
        if (x[3] <= stop) if side == 1 else (x[2] >= stop):
            x_px = stop if j == fill_i or side * (x[1] - stop) > 0 else x[1]
            break
        if tgt is not None and (j > fill_i or kind == "market") and ((x[2] >= tgt) if side == 1 else (x[3] <= tgt)):
            x_px = tgt
            break
    if x_px is None:
        x_px = after[-1][4]
    return side, side * (x_px - e) - cost_pts, sd


def R(k):
    return lambda e, s: e + (1 if e > s else -1) * k * abs(e - s)


def configs(D, tick):
    C = {}
    for stopm, k in itertools.product(("edge", "mid"), (0.5, 0.75, 1.0, 1.5, 3.0)):
        def f(dd, stopm=stopm, k=k):
            orb = [x for x in dd["bars"] if 9 * 60 <= x[0] < 10 * 60]
            if len(orb) < 10:
                return None
            hi, lo = max(x[2] for x in orb), min(x[3] for x in orb)
            sd = 1 if orb[-1][4] > orb[0][1] else -1 if orb[-1][4] < orb[0][1] else 0
            if not sd:
                return None
            for x in dd["bars"]:                               # first break must be on the side
                if 10 * 60 <= x[0] < 15 * 60:
                    up, dn = x[2] >= hi, x[3] <= lo
                    if up or dn:
                        if (up and dn) or (1 if up else -1) != sd:
                            return None
                        break
            st = (lo if sd == 1 else hi) if stopm == "edge" else (hi + lo) / 2
            return dict(side=sd, entry=hi if sd == 1 else lo, stop=st, tgt=R(k), start=600, end=900, kind="stop")
        C[f"1 ORB · stop {stopm} · {k}R"] = f
    for stopm, k in itertools.product(("other", "mid"), (0.5, 0.75, 1.0, 1.5)):
        def f(dd, stopm=stopm, k=k):
            ib = [x for x in dd["rth"] if x[0] < 10 * 60 + 30]
            hi, lo = max(x[2] for x in ib), min(x[3] for x in ib)
            mid = (hi + lo) / 2
            return dict(side=0, entry=(hi, lo), stop={1: lo if stopm == "other" else mid, -1: hi if stopm == "other" else mid},
                        tgt={1: R(k), -1: R(k)}, start=630, end=900, kind="stop")
        C[f"2 IB break · stop {stopm} · {k}R"] = f
    for k in (0.5, 0.75, 1.0, 1.5, None):
        def f(dd, k=k):
            fh = [x for x in dd["rth"] if x[0] < 10 * 60]
            mv = fh[-1][4] - fh[0][1]
            if mv == 0:
                return None
            sd = 1 if mv > 0 else -1
            st = min(x[3] for x in fh) if sd == 1 else max(x[2] for x in fh)
            return dict(side=sd, entry=None, stop=st - sd * tick, tgt=R(k) if k else None, start=600, end=900, kind="market")
        C[f"3 30m momentum · {k}R" if k else "3 30m momentum · EOD"] = f
    for kk, k in itertools.product((0.25, 0.5), (0.5, 1.0, 1.5)):
        def f(dd, kk=kk, k=k):
            if "ph" not in dd:
                return None
            o = dd["o"]
            if not (dd["pl"] < o < dd["ph"]):
                return None
            a = kk * dd["datr"]
            return dict(side=0, entry=(dd["ph"], dd["pl"]), stop={1: lambda e, a=a: e - a, -1: lambda e, a=a: e + a},
                        tgt={1: R(k), -1: R(k)}, start=575, end=900, kind="stop")
        C[f"4 Prior-day H/L · stop {kk} ATR · {k}R"] = f
    for g, mode, tg in itertools.product((0.1, 0.3), ("fade", "go"), ("fill", "1R")):
        def f(dd, g=g, mode=mode, tg=tg):
            if "pc" not in dd:
                return None
            gap = dd["o"] - dd["pc"]
            if abs(gap) <= g * dd["datr"]:
                return None
            sd = (-1 if gap > 0 else 1) * (1 if mode == "fade" else -1)
            a = 0.5 * dd["datr"]
            t = (lambda e, s, pc=dd["pc"]: pc) if (tg == "fill" and mode == "fade") else R(1.0)
            return dict(side=sd, entry=None, stop=lambda e, a=a, sd=sd: e - sd * a, tgt=t, start=575, end=900, kind="market")
        C[f"5 Gap {mode} > {g} ATR · {tg}"] = f
    for k in (0.5, 1.0, 1.5, 3.0):
        def f(dd, k=k):
            if not dd.get("nr7"):
                return None
            r30 = [x for x in dd["rth"] if x[0] < 10 * 60]
            hi, lo = max(x[2] for x in r30), min(x[3] for x in r30)
            return dict(side=0, entry=(hi, lo), stop={1: lo, -1: hi}, tgt={1: R(k), -1: R(k)}, start=600, end=900, kind="stop")
        C[f"6 NR7 break · {k}R"] = f
    for a_, ex in itertools.product((0.5, 1.0), ("EOD", "1R")):
        def f(dd, a_=a_, ex=ex):
            if "datr" not in dd or not dd.get("tom"):
                return None
            a = a_ * dd["datr"]
            return dict(side=1, entry=None, stop=lambda e, a=a: e - a, tgt=R(1.0) if ex == "1R" else None, start=570, end=900, kind="market")
        C[f"7 Turn of month · {a_} ATR · {ex}"] = f
    return C


def run_cfg(D, f, tick, cost_pts):
    tr = {}
    for dd in D:
        s = f(dd)
        if not s:
            continue
        stop = s["stop"]
        r = simulate(dd["bars"], s["side"], s["entry"], stop, s["tgt"], s["start"], s["end"], s["kind"], tick, cost_pts)
        if r:
            tr[dd["date"]] = r
    return tr


def econ(D, tr, risk, pv, cost_usd, lo, hi, win_day=250):
    days = [dd["date"] for dd in D]
    daily = []
    for d in days:
        r = tr.get(d)
        if not r:
            daily.append((0.0, 0.0))
            continue
        side, pts, sd = r
        q = int(risk // (sd * pv + cost_usd))
        pnl = q * pts * pv
        daily.append((pnl, min(pnl, 0.0)))
    starts = [i for i, d in enumerate(days) if lo <= d.year <= hi]
    P = dict(target=3000, dd=2000, cons=0.40, cap=2500)
    pas = fail = opn = paid_any = npay = 0
    usd, gaps, dtp = 0.0, [], []
    n = len(daily)
    for s in starts:
        bal = peak = best = 0.0
        floor, ok, i, nd = -P["dd"], None, s, 0
        while i < n:
            pnl, worst = daily[i]
            if bal + worst <= floor:
                ok = False
                break
            bal += pnl
            best = max(best, pnl)
            nd += pnl != 0
            peak = max(peak, bal)
            floor = min(peak - P["dd"], 0.0)
            i += 1
            if bal >= P["target"] and best <= P["cons"] * bal and nd >= 3:
                ok = True
                break
        if ok is None:
            opn += 1
            continue
        if not ok:
            fail += 1
            continue
        pas += 1
        dtp.append(i - s)
        bal = peak = 0.0
        floor, wins, got, last = -P["dd"], 0, 0.0, i
        while i < n:
            pnl, worst = daily[i]
            if bal + worst <= floor:
                break
            bal += pnl
            wins += pnl >= win_day
            peak = max(peak, bal)
            floor = min(peak - P["dd"], 0.0)
            if wins >= 5 and bal > 0 and min(0.5 * bal, P["cap"]) >= 250:
                amt = min(0.5 * bal, P["cap"])
                got += amt
                bal -= amt
                wins = 0
                peak = max(peak - amt, bal)
                npay += 1
                gaps.append(i - last + 1)
                last = i + 1
            i += 1
        usd += got
        paid_any += got > 0
    tot = max(len(starts), 1)
    return dict(pas=100 * pas / tot, fail=100 * fail / tot, paid=100 * paid_any / tot, usd=usd / tot,
                gap=statistics.median(gaps) if gaps else float("nan"), dtp=statistics.median(dtp) if dtp else float("nan"))


def pf(p):
    g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
    return g / lo if lo else 0.0


def main():
    data = sys.argv[1]
    for sym in (sys.argv[2:] or ["nq", "es"]):
        pv = PV[sym]
        tick = 0.25
        cost_usd = 2 * (1.55 + tick * pv)
        cost_pts = cost_usd / pv
        D = load_days(data, sym)
        rows = []
        for name, f in configs(D, tick).items():
            tr = run_cfg(D, f, tick, cost_pts)
            isp = [r[1] for d, r in tr.items() if d.year < SPLIT]
            oop = [r[1] for d, r in tr.items() if d.year >= SPLIT]
            if len(isp) < 100:
                continue
            e_is = {r: econ(D, tr, r, pv, cost_usd, 2011, 2021) for r in (300, 400, 500)}
            best_r = max(e_is, key=lambda r: e_is[r]["usd"])
            rows.append((name, tr, isp, oop, e_is, best_r))
        rows.sort(key=lambda r: -r[4][r[5]]["usd"])
        print(f"\n===== {NAME[sym]} · {D[0]['date']} – {D[-1]['date']} · {len(rows)} configs · ranked by IN-SAMPLE $ withdrawn per 50K evaluation =====")
        print(f"  {'config':<36}{'tr/yr':>6}{'win%':>6}{'PF IS':>7}  {'IS (starts 2011-21) at best risk':<62} {'plateau $300/$400/$500':>24}")
        for name, tr, isp, oop, e_is, br in rows:
            e = e_is[br]
            print(f"  {name:<36}{len(isp) / 11:6.0f}{100 * sum(x > 0 for x in isp) / len(isp):6.0f}{pf(isp):7.2f}  "
                  f"${br}: pass {e['pas']:3.0f}% fail {e['fail']:3.0f}% · ${e['usd']:6,.0f}/start · pay gap {e['gap']:4.0f}d   "
                  f"{e_is[300]['usd']:7,.0f}/{e_is[400]['usd']:6,.0f}/{e_is[500]['usd']:6,.0f}")
        print(f"\n  SHORTLIST (top 3 by in-sample $/start) → OUT-OF-SAMPLE starts 2022-2026, risk fixed from in-sample:")
        for name, tr, isp, oop, e_is, br in rows[:3]:
            e = econ(D, tr, br, pv, cost_usd, 2022, 2026)
            ew = econ(D, tr, br, pv, cost_usd, 2022, 2026, 150)
            print(f"   {name:<36} PF {pf(isp):.2f} → {pf(oop):.2f} · win {100 * sum(x > 0 for x in oop) / max(len(oop), 1):.0f}% · "
                  f"${br}: pass {e['pas']:.0f}% fail {e['fail']:.0f}% · {e['dtp']:.0f} days to pass · ${e['usd']:,.0f}/start · "
                  f"payout every {e['gap']:.0f} trading days ($250 days) / {ew['gap']:.0f} ($150 days)")


if __name__ == "__main__":
    main()
