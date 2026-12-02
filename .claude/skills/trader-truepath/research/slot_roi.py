"""Business ROI of running Tradeify Select 50K 'slots' with the MNQ ORB (Dec 2 2026).
A slot = one account kept running: buy an evaluation ($80 all-in, user's figure), trade it; on a fail
buy a new one the next day; on a pass trade the funded account (Flex: 5 winning days >= $150,
payout 50% of profit, cap $2,500, min $250) until it breaches, then buy a new evaluation.
5 slots are staggered 10 trading days apart (copy-traded, same signals). Results per calendar year.
Usage: python slot_roi.py <data_dir>"""
import statistics, sys
import orb15 as O

FEE = 80.0
import os
FIRM = os.environ.get("FIRM", "tradeify")
P = {"tradeify": dict(target=3000, dd=2000, cons=0.40, cap=2500, win_day=150, split=1.0),
     "lucid": dict(target=3000, dd=2000, cons=0.50, cap=2000, win_day=150, split=0.9)}[FIRM]

def daily_pnl(tr, days, risk):
    tm = {t["date"]: t for t in tr}
    out = []
    for d in days:
        t = tm.get(d)
        q = min(O.size(t, risk), 40) if t else 0
        out.append((d, q * t["pnl1"] if t else 0.0))
    return out

def run_slot(daily, s):
    """Yields (date, cash) events: -FEE on each purchase, +payout on each payout."""
    ev, i, n = [], s, len(daily)
    while i < n:
        ev.append((daily[i][0], -FEE))
        bal = peak = best = 0.0; floor = -P["dd"]; nd = 0; ok = None
        while i < n:
            pnl = daily[i][1]; i += 1
            if bal + min(pnl, 0) <= floor and pnl < 0 and bal + pnl <= floor: ok = False; break
            bal += pnl; best = max(best, pnl); nd += pnl != 0
            peak = max(peak, bal); floor = min(peak - P["dd"], 0.0)
            if bal >= P["target"] and best <= P["cons"] * bal and nd >= 3: ok = True; break
        if not ok: continue
        bal = peak = 0.0; floor = -P["dd"]; wins = 0
        while i < n:
            d, pnl = daily[i]; i += 1
            if bal + pnl <= floor: break
            bal += pnl; wins += pnl >= P["win_day"]; peak = max(peak, bal); floor = min(peak - P["dd"], 0.0)
            if wins >= 5 and bal > 0 and min(0.5 * bal, P["cap"]) >= 250:
                amt = min(0.5 * bal, P["cap"]); bal -= amt; wins = 0; peak = max(peak - amt, bal); ev.append((d, amt * P["split"]))
    return ev

tr, days = O.trades(O.load(sys.argv[1]))
for start_year in (2018, 2022):
    dd = [d for d in days if d.year >= start_year]
    print(f"\n{FIRM} · 5 staggered slots from {start_year} · fee ${FEE:.0f} per evaluation")
    for risk in (300, 400, 500):
        daily = daily_pnl(tr, dd, risk)
        evs = [e for k in range(5) for e in run_slot(daily, 10 * k)]
        yrs = sorted({d.year for d in dd})
        line = []
        tot_fee = tot_pay = 0.0; npay = nbuy = 0
        for y in yrs:
            fee = -sum(v for d, v in evs if d.year == y and v < 0); pay = sum(v for d, v in evs if d.year == y and v > 0)
            tot_fee += fee; tot_pay += pay
            nbuy += sum(1 for d, v in evs if d.year == y and v < 0); npay += sum(1 for d, v in evs if d.year == y and v > 0)
            line.append(f"{y}: {pay - fee:+7,.0f}")
        print(f"  risk ${risk}: fees ${tot_fee:,.0f} ({nbuy} evals) · payouts ${tot_pay:,.0f} ({npay}) · net ${tot_pay - tot_fee:+,.0f} · ROI {100 * (tot_pay - tot_fee) / tot_fee:+.0f}%")
        print("     by year: " + " · ".join(line))
