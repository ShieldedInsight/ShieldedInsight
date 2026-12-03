"""Wide-range days on the MNQ ORB (Dec 2 2026): skip them (current) or trade 1 contract with a capped stop?
At $400 risk (half against the 5-day trend), a day is "wide" when 1 contract with the stop at the other edge would
risk more than that. Variants fixed before running (all use the bot's entry: 09:00-10:00 range, candle side, first
break on the side, stop order at the edge; flat 15:55; costs $1.55 + 1 tick per side):
  A skip        current rule: no trade on wide days
  B cap · 3x    wide days: 1 contract, stop = the most the risk allows (risk - costs) / $2 pts; target 3 x that stop
  C cap · orig  wide days: same capped stop; target = the normal 3R of the full range
  D cap · 1.5x  wide days: capped stop; target 1.5 x the capped stop
  E mid → cap   wide days: stop at the range midpoint if 1 contract fits, else the capped stop; target 3 x stop
Narrow days are traded exactly as now in every variant. Results with real sizing, 15-year NQ data;
choose on 2018-2021, check 2022-2026; plus 5 Tradeify slots ($80 evaluations) and a 2-year Monte Carlo.
Usage: python wide_lab.py <data_dir>"""
import random
import statistics
import sys

from payout_lab import load_days

PV, TICK, RISK = 2.0, 0.25, 400.0
NORMAL_K = 3.0          # target on normal (not wide) days, in multiples of the range
COST_USD = 2 * (1.55 + TICK * PV)


def sim(after, j0, d, e, s, t):
    for j in range(j0, len(after)):
        x = after[j]
        if (x[3] <= s) if d == 1 else (x[2] >= s):
            return (s if (j == j0 or d * (x[1] - s) > 0) else x[1]), "stop"
        if j > j0 and ((x[2] >= t) if d == 1 else (x[3] <= t)):
            return t, "target"
    return after[-1][4], "eod"


def day_result(dd, mom, variant):
    bars = dd["bars"]
    orb = [x for x in bars if 9 * 60 <= x[0] < 10 * 60]
    after = [x for x in bars if 10 * 60 <= x[0] < 15 * 60 + 55]
    if len(orb) < 10 or not after:
        return None
    hi, lo = max(x[2] for x in orb), min(x[3] for x in orb)
    side = 1 if orb[-1][4] > orb[0][1] else -1 if orb[-1][4] < orb[0][1] else 0
    if not side:
        return None
    w = hi - lo
    edge = hi if side == 1 else lo
    risk = RISK * (0.5 if mom and mom != side else 1.0)
    for j, x in enumerate(after):
        if x[0] >= 15 * 60:
            return None
        up, dn = x[2] >= hi, x[3] <= lo
        if not (up or dn):
            continue
        if (up and dn) or (1 if up else -1) != side:
            return None
        e = max(edge, x[1]) if side == 1 else min(edge, x[1])
        q = int(risk // (w * PV + COST_USD))
        wide = q < 1
        if not wide:
            s, t = (lo if side == 1 else hi), e + side * NORMAL_K * w
        else:
            if variant == "A":
                return dict(wide=True, pnl=0.0, taken=False)
            cap = (risk - COST_USD) / PV
            if cap <= 4 * TICK:
                return dict(wide=True, pnl=0.0, taken=False)
            q = 1
            sd = cap
            if variant == "E" and (w / 2) * PV + COST_USD <= risk:
                sd = w / 2
            s = e - side * sd
            t = e + side * (3 * w if variant == "C" else (1.5 if variant == "D" else 3.0) * sd)
        px, why = sim(after, j, side, e, s, t)
        return dict(wide=wide, pnl=q * (side * (px - e) * PV - COST_USD), taken=True, why=why, q=q)
    return None


def five_slots(pnl, fee=80.0):
    def slot(s):
        ev, i, n = [], s, len(pnl)
        while i < n:
            ev.append(-fee)
            bal = peak = best = 0.0
            floor, ok, nd = -2000.0, None, 0
            while i < n:
                p = pnl[i]
                i += 1
                if bal + p <= floor:
                    ok = False
                    break
                bal += p
                best = max(best, p)
                nd += p != 0
                peak = max(peak, bal)
                floor = min(peak - 2000, 0.0)
                if bal >= 3000 and best <= 0.4 * bal and nd >= 3:
                    ok = True
                    break
            if not ok:
                continue
            bal = peak = 0.0
            floor, wins = -2000.0, 0
            while i < n:
                p = pnl[i]
                i += 1
                if bal + p <= floor:
                    break
                bal += p
                wins += p >= 150
                peak = max(peak, bal)
                floor = min(peak - 2000, 0.0)
                if wins >= 5 and bal > 0 and min(0.5 * bal, 2500) >= 250:
                    a = min(0.5 * bal, 2500)
                    ev.append(a)
                    bal -= a
                    peak = max(peak - a, bal)
                    wins = 0
        return ev
    return sum(sum(slot(10 * k)) for k in range(5))


def main():
    D = load_days(sys.argv[1], "nq")
    closes = [dd["c"] for dd in D]
    moms = {}
    for i, dd in enumerate(D):
        if i >= 6:
            r5 = closes[i - 1] - closes[i - 6]
            moms[dd["date"]] = 1 if r5 > 0 else -1 if r5 < 0 else 0
    q = lambda v, p: sorted(v)[int(p * (len(v) - 1))]
    print("MNQ ORB · wide-range days · $400 risk (half against the 5-day trend) · NQ 5-minute data, real sizing, after costs")
    for v in "ABCDE":
        res = {dd["date"]: day_result(dd, moms.get(dd["date"], 0), v) for dd in D if dd["date"].year >= 2018}
        print(f"\n  {v} {dict(A='skip wide days', B='cap stop · target 3x stop', C='cap stop · original 3R target', D='cap stop · target 1.5x stop', E='mid stop if it fits, else cap · 3x')[v]}")
        for lab, lo_, hi_ in (("choose 2018-2021", 2018, 2021), ("check  2022-2026", 2022, 2026)):
            rr = [r for d, r in res.items() if r and lo_ <= d.year <= hi_ and r["taken"]]
            wide = [r["pnl"] for r in rr if r["wide"]]
            allp = [r["pnl"] for r in rr]
            g, l_ = sum(x for x in allp if x > 0), -sum(x for x in allp if x < 0)
            wg, wl = sum(x for x in wide if x > 0), -sum(x for x in wide if x < 0)
            print(f"    {lab}: {len(allp)} trades · net ${sum(allp):+,.0f} · PF {g / l_ if l_ else 0:.2f} · "
                  f"wide-day trades {len(wide)}: net ${sum(wide):+,.0f}, win {100 * sum(x > 0 for x in wide) / max(len(wide), 1):.0f}%, PF {wg / wl if wl else 0:.2f}")
        for lo_ in (2018, 2022):
            pnl = [res[dd["date"]]["pnl"] if res.get(dd["date"]) else 0.0 for dd in D if dd["date"].year >= lo_]
            print(f"    5 Tradeify slots from {lo_}: net ${five_slots(pnl):+,.0f}")
        base = [res[dd["date"]]["pnl"] if res.get(dd["date"]) else 0.0 for dd in D if dd["date"].year >= 2018]
        rng = random.Random(5)
        nets = []
        for _ in range(600):
            seq = []
            while len(seq) < 504:
                j = rng.randrange(0, len(base) - 20)
                seq += base[j:j + 20]
            nets.append(five_slots(seq[:504]))
        print(f"    2-year Monte Carlo (5 slots): worst 10% {q(nets, .1):+,.0f} · median {q(nets, .5):+,.0f} · best 10% {q(nets, .9):+,.0f} · losing {100 * sum(n < 0 for n in nets) / len(nets):.0f}%")


if __name__ == "__main__":
    main()
