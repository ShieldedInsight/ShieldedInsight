"""Risk scaling for the MNQ ORB on prop accounts (Dec 2 2026): raise risk per trade as the account grows.
Same slot model as sim20.py (5 staggered Tradeify Select 50K slots, $80 per evaluation, Flex payouts), but the
risk of each trade depends on the account at that moment. Policies fixed before running:
  P0 fixed      $400 always (the plan)
  P1 step       $400 + $100 per $1,000 of profit above the account's start, cap $1,000
  P2 room 20%   20% of the distance to the trailing floor (= $400 at the start), min $200, cap $1,000
  P3 room 25%   25% of the distance to the trailing floor (= $500 at the start), min $200, cap $1,000
  P4 funded     $400 in the evaluation; funded: $400 + $100 per $1,000 above the funded start, cap $1,000
  P5 step-down  P1, but back to $400 (and half after 2 losing days in a row) when below the start
Views: history 2018-2026 and 2022-2026; Monte Carlo 2 years from 20-day blocks of 2018-2026.
Usage: python scale_sim.py <data_dir>"""
import random
import sys

import orb15 as O

FEE = 80.0
P = dict(dd=2000, cons=0.40, win=150, cap=2500)


def risk_for(policy, phase, bal, floor, streak):
    room = bal - floor
    if policy == "P0":
        return 400.0
    if policy == "P1" or policy == "P5":
        r = min(1000.0, 400.0 + 100.0 * max(0.0, bal) // 1000)
        if policy == "P5" and bal < 0:
            r = 400.0 * (0.5 if streak >= 2 else 1.0)
        return r
    if policy in ("P2", "P3"):
        return max(200.0, min(1000.0, (0.20 if policy == "P2" else 0.25) * room))
    if policy == "P4":
        return 400.0 if phase == "eval" else min(1000.0, 400.0 + 100.0 * max(0.0, bal) // 1000)


def slot(seq, s, policy):
    ev, i, n = [], s, len(seq)
    while i < n:
        ev.append((i, -FEE))
        bal = peak = best = 0.0
        floor, ok, nd, streak = -P["dd"], None, 0, 0
        while i < n:
            t = seq[i]
            i += 1
            pnl = min(O.size(t, risk_for(policy, "eval", bal, floor, streak)), 40) * t["pnl1"] if t else 0.0
            if bal + pnl <= floor:
                ok = False
                break
            bal += pnl
            best = max(best, pnl)
            nd += pnl != 0
            streak = streak + 1 if pnl < 0 else (0 if pnl > 0 else streak)
            peak = max(peak, bal)
            floor = min(peak - P["dd"], 0.0)
            if bal >= 3000 and best <= P["cons"] * bal and nd >= 3:
                ok = True
                break
        if not ok:
            continue
        bal = peak = 0.0
        floor, wins, streak = -P["dd"], 0, 0
        while i < n:
            t = seq[i]
            i += 1
            pnl = min(O.size(t, risk_for(policy, "funded", bal, floor, streak)), 40) * t["pnl1"] if t else 0.0
            if bal + pnl <= floor:
                break
            bal += pnl
            wins += pnl >= P["win"]
            streak = streak + 1 if pnl < 0 else (0 if pnl > 0 else streak)
            peak = max(peak, bal)
            floor = min(peak - P["dd"], 0.0)
            if wins >= 5 and bal > 0 and min(0.5 * bal, P["cap"]) >= 250:
                amt = min(0.5 * bal, P["cap"])
                ev.append((i - 1, amt))
                bal -= amt
                peak = max(peak - amt, bal)
                wins = 0
    return ev


def five(seq, policy):
    return [e for k in range(5) for e in slot(seq, 10 * k, policy)]


def main():
    tr, days = O.trades(O.load(sys.argv[1]))
    tm = {t["date"]: t for t in tr}
    pols = ["P0", "P1", "P2", "P3", "P4", "P5"]
    names = {"P0": "fixed $400", "P1": "step +$100/$1K", "P2": "room 20%", "P3": "room 25%", "P4": "funded-only step", "P5": "step + step-down"}
    for lo in (2018, 2022):
        dd = [d for d in days if d.year >= lo]
        seq = [tm.get(d) for d in dd]
        print(f"\nHISTORY · 5 Tradeify slots from {dd[0]} · net of $80 fees")
        for p in pols:
            ev = five(seq, p)
            fee = -sum(v for _, v in ev if v < 0)
            pay = sum(v for _, v in ev if v > 0)
            yrs = sorted({d.year for d in dd})
            by = " ".join(f"{y % 100}:{sum(v for i, v in ev if dd[i].year == y):+7,.0f}" for y in yrs)
            print(f"  {p} {names[p]:<18} evals {sum(1 for _, v in ev if v < 0):3d} · payouts {sum(1 for _, v in ev if v > 0):3d} · net {pay - fee:+9,.0f}   {by}")
    base = [tm.get(d) for d in days if d.year >= 2018]
    q = lambda v, x: sorted(v)[int(x * (len(v) - 1))]
    print("\nMONTE CARLO · 2-year futures (1,000, 20-day blocks of 2018-2026) · 5 Tradeify slots")
    for p in pols:
        rng = random.Random(3)
        nets = []
        for _ in range(1000):
            seq = []
            while len(seq) < 504:
                j = rng.randrange(0, len(base) - 20)
                seq += base[j:j + 20]
            nets.append(sum(v for _, v in five(seq[:504], p)))
        print(f"  {p} {names[p]:<18} worst 10% {q(nets, .1):+8,.0f} · median {q(nets, .5):+8,.0f} · best 10% {q(nets, .9):+8,.0f} · losing {100 * sum(n < 0 for n in nets) / len(nets):3.0f}%")


if __name__ == "__main__":
    main()
