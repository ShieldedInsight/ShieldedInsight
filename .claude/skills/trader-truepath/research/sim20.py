"""20-account ROI simulation for the go-live plan (Dec 2 2026), MNQ ORB, $400 risk, $80 per evaluation.
  5 Tradeify Select 50K (bot) · 5 Lucid Flex 50K (bot) · 5 Apex 50K (manual) · 5 Take Profit Trader 50K (manual)
Each account is a "slot": buy an evaluation; on a fail or timeout buy a new one the next day; on a pass
trade the funded account until it breaches (or hits its payout limit), then buy a new evaluation.
Slots in a firm start 10 trading days apart; firms offset by 0 / 5 / 2 / 7 days. Every account takes
the same trade (copy-traded / same alert). Manual accounts pay 1 extra tick of slippage per side.

Firm rules (third-party 2026 summaries; modelled, not verified):
  Tradeify  eval $3,000 target, $2,000 EOD trail, 40% consistency · funded: 5 days >= $150, 50% of profit, cap $2,500, 100%
  Lucid     eval $3,000, $2,000 EOD, 50% consistency · funded: 5 days >= $150, 50% of profit, cap $2,000, 90% split
  Apex      eval $3,000, $2,000 trail, $1,000 daily loss, 30 days (21 trading days) · funded: 5 days >= $200,
            best day <= 50% of the cycle's profit, 50% of profit, cap $2,000, 100%, closes after 6 payouts
  TPT       eval $3,000, $2,000 EOD, 50% consistency, no time limit · PRO: 5 days >= $150, 50% of profit, cap $2,000, 80% split
Two views: (1) history 2018-2026 and 2022-2026 replayed day by day; (2) Monte Carlo: 2,000 one-year
futures built from 20-day blocks of 2018-2026 history.
Usage: python sim20.py <data_dir>"""
import random
import statistics
import sys

import orb15 as O

FEE, RISK = 80.0, 400.0
FIRMS = {
    "Tradeify": dict(dd=2000, dll=None, cons=0.40, limit=None, win=150, pcons=None, cap=2500, split=1.0, maxpay=None, slip=0, offset=0),
    "Lucid":    dict(dd=2000, dll=None, cons=0.50, limit=None, win=150, pcons=None, cap=2000, split=0.9, maxpay=None, slip=0, offset=5),
    "Apex":     dict(dd=2000, dll=1000, cons=None, limit=21, win=200, pcons=0.50, cap=2000, split=1.0, maxpay=6, slip=1, offset=2),
    "TPT":      dict(dd=2000, dll=None, cons=0.50, limit=None, win=150, pcons=None, cap=2000, split=0.8, maxpay=None, slip=1, offset=7),
}


def day_pnls(trades_by_day, seq, slip_ticks):
    out = []
    for t in seq:
        if t is None:
            out.append(0.0)
            continue
        q = min(O.size(t, RISK), 40)
        out.append(q * (t["pnl1"] - slip_ticks * 2 * 0.25 * O.PV))
    return out


def slot(pnl, s, F):
    """Cash events (day index, amount) for one slot starting at day s."""
    ev, i, n = [], s, len(pnl)
    while i < n:
        ev.append((i, -FEE))
        bal = peak = best = 0.0
        floor, ok, nd, start = -F["dd"], None, 0, i
        while i < n:
            if F["limit"] and i - start >= F["limit"]:
                ok = False
                break
            p = pnl[i]
            if F["dll"]:
                p = max(p, -F["dll"])
            i += 1
            if bal + p <= floor:
                ok = False
                break
            bal += p
            best = max(best, p)
            nd += p != 0
            peak = max(peak, bal)
            floor = min(peak - F["dd"], 0.0)
            if bal >= 3000 and (not F["cons"] or best <= F["cons"] * bal) and nd >= 3:
                ok = True
                break
        if not ok:
            continue
        bal = peak = cyc_best = cyc_start = 0.0
        floor, wins, npay = -F["dd"], 0, 0
        while i < n:
            p = pnl[i]
            if F["dll"]:
                p = max(p, -F["dll"])
            i += 1
            if bal + p <= floor:
                break
            bal += p
            wins += p >= F["win"]
            cyc_best = max(cyc_best, p)
            peak = max(peak, bal)
            floor = min(peak - F["dd"], 0.0)
            cyc_profit = bal - cyc_start
            cons_ok = not F["pcons"] or (cyc_profit > 0 and cyc_best <= F["pcons"] * cyc_profit)
            if wins >= 5 and bal > 0 and cons_ok and min(0.5 * bal, F["cap"]) >= 250:
                amt = min(0.5 * bal, F["cap"])
                ev.append((i - 1, amt * F["split"]))
                bal -= amt
                peak = max(peak - amt, bal)
                wins, cyc_best, cyc_start = 0, 0.0, bal
                npay += 1
                if F["maxpay"] and npay >= F["maxpay"]:
                    break
    return ev


def portfolio(seq):
    res = {}
    for name, F in FIRMS.items():
        pnl = day_pnls(None, seq, F["slip"])
        evs = [e for k in range(5) for e in slot(pnl, F["offset"] + 10 * k, F)]
        res[name] = evs
    return res


def summarize(res, dates, label):
    print(f"\n{label}")
    yrs = sorted({d.year for d in dates})
    tot_f = tot_p = 0.0
    print(f"  {'firm':<9}{'evals':>6}{'fees':>9}{'payouts':>8}{'paid $':>10}{'net':>10}   net by year")
    for name, evs in res.items():
        fee = -sum(v for i, v in evs if v < 0)
        pay = sum(v for i, v in evs if v > 0)
        tot_f += fee
        tot_p += pay
        by = " ".join(f"{y % 100}:{sum(v for i, v in evs if dates[i].year == y):+7,.0f}" for y in yrs)
        print(f"  {name:<9}{sum(1 for _, v in evs if v < 0):6d}{fee:9,.0f}{sum(1 for _, v in evs if v > 0):8d}{pay:10,.0f}{pay - fee:+10,.0f}   {by}")
    allev = [e for evs in res.values() for e in evs]
    by = " ".join(f"{y % 100}:{sum(v for i, v in allev if dates[i].year == y):+7,.0f}" for y in yrs)
    print(f"  {'ALL 20':<9}{sum(1 for _, v in allev if v < 0):6d}{tot_f:9,.0f}{sum(1 for _, v in allev if v > 0):8d}{tot_p:10,.0f}{tot_p - tot_f:+10,.0f}   {by}")
    print(f"  ROI on fees: {100 * (tot_p - tot_f) / tot_f:+.0f}% · payouts per month (all 20): {sum(1 for _, v in allev if v > 0) / (len(dates) / 21):.1f}")


def main():
    tr, days = O.trades(O.load(sys.argv[1]))
    tm = {t["date"]: t for t in tr}
    for lo in (2018, 2022):
        dd = [d for d in days if d.year >= lo]
        summarize(portfolio([tm.get(d) for d in dd]), dd, f"HISTORY · 20 accounts from {dd[0]} to {dd[-1]} · $400 risk · $80 per evaluation")
    # Monte Carlo: one-year futures from 20-day blocks of 2018-2026
    base = [tm.get(d) for d in days if d.year >= 2018]
    rng = random.Random(7)
    nets, firm_nets, months_with_pay, payouts = [], {k: [] for k in FIRMS}, [], []
    for _ in range(2000):
        seq = []
        while len(seq) < 252 + 120:                     # 120 warm-up days are discarded (no slot starts there)
            j = rng.randrange(0, len(base) - 20)
            seq += base[j:j + 20]
        seq = seq[:372]
        res = portfolio(seq)
        tot = 0.0
        pm = set()
        npay = 0
        for name, evs in res.items():
            v = sum(a for i, a in evs if i < 252)
            firm_nets[name].append(v)
            tot += v
            for i, a in evs:
                if a > 0 and i < 252:
                    pm.add(i // 21)
                    npay += 1
        nets.append(tot)
        months_with_pay.append(len(pm))
        payouts.append(npay)
    q = lambda v, p: sorted(v)[int(p * (len(v) - 1))]
    print("\nMONTE CARLO · 2,000 one-year futures (20-day blocks of 2018-2026), all 20 accounts, net of $80 fees")
    print(f"  net for the year: worst 10% {q(nets, .1):+,.0f} · median {q(nets, .5):+,.0f} · best 10% {q(nets, .9):+,.0f} · "
          f"chance of a losing year {100 * sum(n < 0 for n in nets) / len(nets):.0f}%")
    print(f"  payouts in the year: median {q(payouts, .5)} · months (of 12) with at least one payout: median {q(months_with_pay, .5)} "
          f"(worst 10%: {q(months_with_pay, .1)})")
    for name, v in firm_nets.items():
        print(f"    {name:<9} median {q(v, .5):+8,.0f} · worst 10% {q(v, .1):+8,.0f} · best 10% {q(v, .9):+8,.0f} · losing year {100 * sum(x < 0 for x in v) / len(v):.0f}%")


if __name__ == "__main__":
    main()
