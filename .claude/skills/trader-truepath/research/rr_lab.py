"""1:1 - 1:1.5 reward-to-risk lab (Dec 2 2026): up to 3 trades a day, higher win rate, positive expectancy.
15-year 5-minute NQ (as MNQ) and ES (as MES), VIX / VIX3M daily closes (prior day only, no look-ahead).
DESIGN on 2010-2021, CHECK once on 2022-2026. Grid fixed before running (72 configs per market):

Entries (range = 09:00-10:00 high / low; side = the 09:00-10:00 candle):
  A  ORB           stop order at the side's edge, first break must be on the side, 1 trade
  B  ORB confirmed a 5-minute CLOSE beyond the side's edge, then a limit order back at the edge
                   (retest); cancelled if the stop level trades first; 1 trade
  C  ORB 3-shot    both edges; first break either way; after a stop-out, the other edge's break is
                   the next trade (stop and reverse), up to 3 trades a day
Stops   : the other edge | the range midpoint
Targets : 1R | 1.25R | 1.5R  (else flat 15:55; entries 10:00-15:00)
Filters (prior day's close): none | VIX >= 18 | VIX >= its 20-day median | VIX / VIX3M >= 0.90
Costs $1.55 + 1 tick per side (MNQ, MES); conservative intrabar order (stop before target; a stop
order's entry bar can only stop out).
Usage: python rr_lab.py <data_dir> [nq es]"""
import csv
import itertools
import math
import os
import statistics
import sys

from payout_lab import load_days, econ

PV = {"nq": 2.0, "es": 5.0}
NAME = {"nq": "MNQ", "es": "MES"}
SPLIT = 2022


def vix_map(data):
    def rd(f):
        with open(os.path.join(data, f)) as fh:
            return {r["date"]: float(r["close"]) for r in csv.DictReader(fh)}
    vix, v3 = rd("VIX.csv"), rd("VIX3M.csv")
    dates = sorted(vix)
    out = {}
    for i, d in enumerate(dates):
        if i < 20:
            continue
        med = statistics.median(vix[x] for x in dates[i - 19:i + 1])
        out[d] = (vix[d], med, vix[d] / v3[d] if d in v3 else None)
    return out, dates


def prior(vm, vdates, day):
    import bisect
    k = bisect.bisect_left(vdates, day.isoformat()) - 1
    return vm.get(vdates[k]) if k >= 0 else None


def day_trades(dd, entry, stopm, k, tick, cost_pts):
    bars = dd["bars"]
    orb = [x for x in bars if 9 * 60 <= x[0] < 10 * 60]
    if len(orb) < 10:
        return []
    hi, lo = max(x[2] for x in orb), min(x[3] for x in orb)
    if hi - lo <= 4 * tick:
        return []
    side = 1 if orb[-1][4] > orb[0][1] else -1 if orb[-1][4] < orb[0][1] else 0
    mid = (hi + lo) / 2
    after = [x for x in bars if 10 * 60 <= x[0] < 15 * 60 + 55]
    out = []

    def stop_for(d):
        return (lo if d == 1 else hi) if stopm == "edge" else mid

    def run_from(j0, d, e, entry_bar_stop_only):
        s = stop_for(d)
        risk = d * (e - s)
        if risk <= tick:
            return None, j0
        t = e + d * k * risk
        for j in range(j0, len(after)):
            x = after[j]
            if (x[3] <= s) if d == 1 else (x[2] >= s):
                px = s if (j == j0 or d * (x[1] - s) > 0) else x[1]
                return (d, d * (px - e) - cost_pts, risk), j
            if not (entry_bar_stop_only and j == j0) and ((x[2] >= t) if d == 1 else (x[3] <= t)):
                return (d, d * (t - e) - cost_pts, risk), j
        return (d, d * (after[-1][4] - e) - cost_pts, risk), len(after) - 1

    if entry == "A":
        if not side:
            return []
        edge = hi if side == 1 else lo
        for j, x in enumerate(after):
            if x[0] >= 15 * 60:
                return []
            up, dn = x[2] >= hi, x[3] <= lo
            if up or dn:
                if (up and dn) or (1 if up else -1) != side:
                    return []
                e = max(edge, x[1]) if side == 1 else min(edge, x[1])
                r, _ = run_from(j, side, e, True)
                return [r] if r else []
        return []
    if entry == "B":
        if not side:
            return []
        edge = hi if side == 1 else lo
        s = stop_for(side)
        conf = None
        for j, x in enumerate(after):
            if x[0] >= 15 * 60:
                return []
            if (x[3] <= s) if side == 1 else (x[2] >= s):
                return []
            if side * (x[4] - edge) > 0:
                conf = j
                break
        if conf is None:
            return []
        for j in range(conf + 1, len(after)):
            x = after[j]
            if x[0] >= 15 * 60:
                return []
            if (x[3] <= s) if side == 1 else (x[2] >= s):
                if (x[3] <= edge) if side == 1 else (x[2] >= edge):
                    r, _ = run_from(j, side, edge, True)      # filled and stopped in the same bar
                    return [r] if r else []
                return []
            if (x[3] <= edge) if side == 1 else (x[2] >= edge):
                e = min(edge, x[1]) if side == 1 else max(edge, x[1])
                r, _ = run_from(j, side, e, True)
                return [r] if r else []
        return []
    # C: 3-shot stop-and-reverse on the range edges
    j, n_tr = 0, 0
    while j < len(after) and n_tr < 3:
        x = after[j]
        if x[0] >= 15 * 60:
            break
        up, dn = x[2] >= hi, x[3] <= lo
        if up and dn:
            break
        if up or dn:
            d = 1 if up else -1
            edge = hi if d == 1 else lo
            e = max(edge, x[1]) if d == 1 else min(edge, x[1])
            r, jx = run_from(j, d, e, True)
            if not r:
                break
            out.append(r)
            n_tr += 1
            if r[1] > 0:                   # a winner (target or green close) ends the day
                break
            j = jx + 1
            continue
        j += 1
    return out


def pf(p):
    g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
    return g / lo if lo else 0.0


def stats(p, R):
    n = len(p)
    if n < 3:
        return dict(n=n, win=0, pf=0, R=0, t=0)
    m, s = statistics.mean(p), statistics.stdev(p)
    return dict(n=n, win=100 * sum(x > 0 for x in p) / n, pf=pf(p), R=statistics.mean(R), t=m / (s / math.sqrt(n)) if s else 0)


def main():
    data = sys.argv[1]
    vm, vdates = vix_map(data)
    FILT = {"none": lambda v: True, "VIX>=18": lambda v: v and v[0] >= 18,
            "VIX>=median": lambda v: v and v[0] >= v[1], "VIX/VIX3M>=0.9": lambda v: v and v[2] and v[2] >= 0.90}
    for sym in (sys.argv[2:] or ["nq", "es"]):
        pv, tick = PV[sym], 0.25
        cost_usd = 2 * (1.55 + tick * pv)
        D = load_days(data, sym)
        vx = {dd["date"]: prior(vm, vdates, dd["date"]) for dd in D}
        rows = []
        for entry, stopm, k, fl in itertools.product("ABC", ("edge", "mid"), (1.0, 1.25, 1.5), FILT):
            by_day = {}
            for dd in D:
                if not FILT[fl](vx[dd["date"]]):
                    continue
                t = day_trades(dd, entry, stopm, k, tick, cost_usd / pv)
                if t:
                    by_day[dd["date"]] = t
            flat = [(d, r) for d, ts in by_day.items() for r in ts]
            si = stats([r[1] for d, r in flat if d.year < SPLIT], [r[1] / r[2] for d, r in flat if d.year < SPLIT])
            so = stats([r[1] for d, r in flat if d.year >= SPLIT], [r[1] / r[2] for d, r in flat if d.year >= SPLIT])
            yrs_pos = sum(1 for y in range(2011, SPLIT) if sum(r[1] for d, r in flat if d.year == y) > 0)
            rows.append((f"{entry} · stop {stopm} · {k}R · {fl}", si, so, yrs_pos, by_day))
        rows.sort(key=lambda r: -r[1]["t"])
        print(f"\n===== {NAME[sym]} · ranked by IN-SAMPLE t (2010-2021) · {len(rows)} configs =====")
        print(f"  {'config':<42}{'IS trades':>10}{'win%':>6}{'avgR':>7}{'PF':>6}{'t':>7}{'yrs+':>6}")
        for name, si, so, yp, _ in rows[:20]:
            print(f"  {name:<42}{si['n']:>10}{si['win']:6.0f}{si['R']:+7.3f}{si['pf']:6.2f}{si['t']:+7.2f}{yp:>4}/11")
        pos = [r for r in rows if r[1]["pf"] > 1]
        print(f"  … {len(pos)} of {len(rows)} configs have IS PF > 1; median IS PF {statistics.median(r[1]['pf'] for r in rows):.2f}")
        print(f"\n  SHORTLIST (top 3 by in-sample t, PF > 1, 8+ of 11 years positive) → OUT-OF-SAMPLE 2022-2026:")
        short = [r for r in rows if r[1]["pf"] > 1 and r[3] >= 8][:3]
        if not short:
            print("   none qualifies")
        for name, si, so, yp, by_day in short:
            tr = {d: max(ts, key=lambda r: abs(r[1])) for d, ts in by_day.items()}   # econ() takes one trade a day: use the largest
            e = econ(D, {d: (ts[0][0], sum(r[1] for r in ts), max(r[2] for r in ts)) for d, ts in by_day.items()}, 400, pv, cost_usd, 2022, 2026)
            print(f"   {name:<42} IS win {si['win']:.0f}% avgR {si['R']:+.3f} PF {si['pf']:.2f} → OOS {so['n']} trades, win {so['win']:.0f}%, "
                  f"avgR {so['R']:+.3f}, PF {so['pf']:.2f}, t {so['t']:+.2f} · 50K $400: pass {e['pas']:.0f}% fail {e['fail']:.0f}%, ${e['usd']:,.0f}/start")


if __name__ == "__main__":
    main()
