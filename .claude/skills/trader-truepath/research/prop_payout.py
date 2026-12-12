"""Prop-firm payout simulation for every qualified strategy (Dec 12 2026).
Accounts (no consistency, EOD trailing drawdown that locks at the start balance; rules from third-party summaries):
  Tradeify 50K  $3K target / $2K DD · payout after 5 winning days >= $150 · 50% of profit, cap $1,250 · 90% split
  Tradeify 150K $9K / $4.5K · 5 days >= $250 · 50%, cap $3,000 (assumed) · 90%
  Lucid 50K     $3K / $2K · 5 days >= $150 · 50%, cap $2,000 · 90%
  Lucid 150K    $9K / $4.5K · 5 days >= $250 · 50%, cap $3,000 · 90%
Per evaluation (5-day block bootstrap of 2022-26 days; stress = 2018-21 days): pass / fail / median days to pass, then the
funded account trades for up to 250 days or until blown, withdrawing every payout. Expected payout = average trader take-home
over all evaluations (failures count as $0). Rules: FAST = highest pass % with median days to pass <= 30; ROBUST = highest
(pass - fail) with pass > 50%. Only configurations with pass > 50% are listed.
Usage: python prop_payout.py"""
import json
import os
import random
import statistics

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ACCTS = {
    "Tradeify 50K": dict(target=3000, dd=2000, win=150, cap=1250, split=0.9),
    "Tradeify 150K": dict(target=9000, dd=4500, win=250, cap=3000, split=0.9),
    "Lucid 50K": dict(target=3000, dd=2000, win=150, cap=2000, split=0.9),
    "Lucid 150K": dict(target=9000, dd=4500, win=250, cap=3000, split=0.9),
}
RISK = {"50K": (200, 300, 400, 500, 600, 700, 800, 1000, 1200, 1500),
        "150K": (400, 600, 800, 1000, 1200, 1500, 1800, 2200, 2600, 3000)}


def sim(daily400, acct, R, halve, runs=3000, seed=7, horizon=150, funded=250, block=5):
    rnd = random.Random(seed)
    n = len(daily400)
    tot = dict(p=0, f=0, dtp=[], paid_any=0, usd=0.0, npay=[], blown=0)
    thr = acct["dd"] / 2 if halve else -1e18
    for _ in range(runs):
        seq = []
        while len(seq) < horizon + funded + 10:
            j = rnd.randrange(0, n - block)
            seq += daily400[j:j + block]

        def pnl(bal, floor, x):
            r = R if (bal - floor) >= thr else max(200.0, R / 2)
            return x * r / 400.0
        bal = peak = 0.0
        floor, ok, traded, k = -acct["dd"], None, 0, 0
        for k in range(horizon):
            x = pnl(bal, floor, seq[k])
            bal += x
            traded += x != 0
            peak = max(peak, bal)
            if bal <= floor:
                ok = False
                break
            floor = min(peak - acct["dd"], 0.0)
            if bal >= acct["target"] and traded >= 3:
                ok = True
                break
        if ok is None:
            continue
        if not ok:
            tot["f"] += 1
            continue
        tot["p"] += 1
        tot["dtp"].append(k + 1)
        # funded: fresh account, floor trails EOD peak and locks at the start balance
        bal = peak = 0.0
        floor, wins, take, npay, blown = -acct["dd"], 0, 0.0, 0, False
        for t in range(k + 1, k + 1 + funded):
            x = pnl(bal, floor, seq[t])
            bal += x
            if bal <= floor:
                blown = True
                break
            wins += x >= acct["win"]
            peak = max(peak, bal)
            floor = min(peak - acct["dd"], 0.0)
            if wins >= 5 and bal > 0:
                amt = min(0.5 * bal, acct["cap"])
                if amt >= 250:
                    take += amt * acct["split"]
                    npay += 1
                    bal -= amt
                    wins = 0
        tot["usd"] += take
        tot["npay"].append(npay)
        tot["paid_any"] += npay > 0
        tot["blown"] += blown
    r = runs
    return dict(pass_=tot["p"] / r, fail=tot["f"] / r, med=statistics.median(tot["dtp"]) if tot["dtp"] else float("inf"),
                paid=tot["paid_any"] / r, ev=tot["usd"] / r, npay=statistics.mean(tot["npay"]) if tot["npay"] else 0.0,
                blown=(tot["blown"] / tot["p"]) if tot["p"] else 0.0)


def main():
    M = pd.read_csv(os.path.join(HERE, "sharpe_books_daily.csv"), index_col=0, parse_dates=True)
    S = {
        "ORB v2.0 (ML filter, MNQ)": M["MNQ ORB v2.0"],
        "NR4 + 30-min ORB (MNQ)": M["MNQ NR4 ORB"],
        "Williams volatility breakout (MNQ)": M["MNQ Williams"],
        "Keltner breakout (MNQ)": M["MNQ Keltner"],
        "Opening drive (MNQ)": M["MNQ opening drive"],
        "Wide first 15-min bar (MNQ)": M["MNQ wide first bar"],
        "Inside day + NR4 ORB (MNQ)": M["MNQ inside day + NR4"],
        "COMBO ORB v2.0 + NR4 ORB (MNQ)": M["MNQ ORB v2.0"] + M["MNQ NR4 ORB"],
        "COMBO 8-edge book (equal weight)": M["book equal weight"] / 8,
    }
    out = []
    for an, acct in ACCTS.items():
        size = "150K" if "150K" in an else "50K"
        print(f"\n==================== {an}: ${acct['target']:,} target · ${acct['dd']:,} EOD DD · payout cap ${acct['cap']:,} ====================")
        print(f"  {'strategy':<36} {'rule':<7} {'risk':>6} {'halve':>6} {'pass':>5} {'fail':>5} {'med d':>6} {'paid':>5} "
              f"{'E[payout]':>10} {'payouts':>8} {'blown/yr':>8} | {'2018-21 stress: pass/fail/E[payout]'}")
        for lab, s in S.items():
            b = list(s[s.index.year >= 2022])
            a = list(s[s.index.year <= 2021])
            grid = []
            for R in RISK[size]:
                for hv in (False, True):
                    grid.append((R, hv, sim(b, acct, R, hv)))
            fast = [g for g in grid if g[2]["med"] <= 30 and g[2]["pass_"] > 0.5]
            fast = max(fast, key=lambda g: (g[2]["pass_"], g[2]["ev"])) if fast else None
            rob = [g for g in grid if g[2]["pass_"] > 0.5]
            rob = max(rob, key=lambda g: (g[2]["pass_"] - g[2]["fail"], g[2]["ev"])) if rob else None
            for rule, g in (("FAST", fast), ("ROBUST", rob)):
                if g is None:
                    continue
                R, hv, m = g
                st = sim(a, acct, R, hv, seed=11)
                print(f"  {lab:<36} {rule:<7} ${R:>5} {'yes' if hv else 'no':>6} {100 * m['pass_']:4.0f}% {100 * m['fail']:4.0f}% {m['med']:6.0f} "
                      f"{100 * m['paid']:4.0f}% ${m['ev']:>9,.0f} {m['npay']:8.1f} {100 * m['blown']:7.0f}% | "
                      f"{100 * st['pass_']:.0f}% / {100 * st['fail']:.0f}% / ${st['ev']:,.0f}")
                out.append(dict(account=an, strategy=lab, rule=rule, risk=R, halve=hv, **{k: round(v, 3) for k, v in m.items()},
                                stress_pass=round(st["pass_"], 3), stress_fail=round(st["fail"], 3), stress_ev=round(st["ev"], 0)))
    with open(os.path.join(HERE, "prop_payout_results.json"), "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
