"""Pass Engine: a sizing policy built around the evaluation rules instead of a fixed $ risk.
Why the fixed-risk setups stalled: with a Sharpe ~1.5 edge, a fixed risk that is big enough to reach $3K in 30 days
puts ~45% of runs through the $2K trailing floor. But the floor stops trailing once the EOD peak reaches +DD (it locks
at the start balance), and the last stretch to the target only needs one or two winners. So risk should depend on the
account state:
  phase 1 (floor still trailing): risk = min(R0, f1 x cushion)          cushion = balance - floor
  phase 2 (floor locked at start): risk = min(R0 x m2, f2 x cushion)
  finish: when (target - balance) <= 3R, size so ONE 3R winner finishes (capped by f2 x cushion)
Search on 2022-26 day blocks; confirm on fresh seeds and on 2018-21 (stress) and +1 tick costs.
Usage: python pass_engine.py"""
import itertools
import json
import os
import random
import statistics

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ACCTS = {
    "50K (Tradeify/Lucid)": dict(target=3000, dd=2000, win=150, cap=1250, split=0.9),
    "150K (Tradeify/Lucid)": dict(target=9000, dd=4500, win=250, cap=3000, split=0.9),
}


def run(daily, acct, pol, runs=2000, seed=7, horizon=150, block=5, funded=250, cost_tick=0.0, trades=None):
    R0, f1, m2, f2, fin = pol
    rnd = random.Random(seed)
    n = len(daily)
    P = F = 0
    dtp, paid, ev = [], 0, 0.0
    for _ in range(runs):
        seq = []
        while len(seq) < horizon + funded + 10:
            j = rnd.randrange(0, n - block)
            seq += daily[j:j + block]
        bal = peak = 0.0
        floor = -acct["dd"]
        ok = None
        k = 0
        for k in range(horizon):
            x, nt = seq[k]
            if x == 0 and nt == 0:
                continue
            cush = bal - floor
            locked = floor >= 0
            r = min(R0 * (m2 if locked else 1.0), (f2 if locked else f1) * cush)
            if fin:
                need = acct["target"] - bal
                if need <= 3 * r:
                    r = min(max(need / 3.0 + 50, 200.0), f2 * cush)
            r = max(r, 150.0)                                  # never below ~1 micro; the floor decides failure
            bal += x * r / 400.0 - nt * cost_tick * (r / 400.0)
            peak = max(peak, bal)
            if bal <= floor:
                ok = False
                break
            floor = min(peak - acct["dd"], 0.0)
            if bal >= acct["target"]:
                ok = True
                break
        if ok is None:
            continue
        if not ok:
            F += 1
            continue
        P += 1
        dtp.append(k + 1)
        # funded: robust fixed policy (half of R0, halve near floor) to estimate payout value
        bal = peak = 0.0
        floor, wins, take = -acct["dd"], 0, 0.0
        for t in range(k + 1, k + 1 + funded):
            x, nt = seq[t]
            r = R0 / 2 if (bal - floor) >= acct["dd"] / 2 else max(150.0, R0 / 4)
            bal += x * r / 400.0
            if bal <= floor:
                break
            wins += x * r / 400.0 >= acct["win"]
            peak = max(peak, bal)
            floor = min(peak - acct["dd"], 0.0)
            if wins >= 5 and bal > 0:
                amt = min(0.5 * bal, acct["cap"])
                if amt >= 250:
                    take += amt * acct["split"]
                    bal -= amt
                    wins = 0
        ev += take
        paid += take > 0
    return dict(pass_=P / runs, fail=F / runs, med=statistics.median(dtp) if dtp else 999, paid=paid / runs, ev=ev / runs)


def series():
    M = pd.read_csv(os.path.join(HERE, "sharpe_books_daily.csv"), index_col=0, parse_dates=True)
    Fl = pd.read_csv(os.path.join(HERE, "level_orb_flags_mnq.csv"), index_col=0, parse_dates=True)
    room = Fl["room"].reindex(M.index).fillna(False).astype(bool)
    v2t = M["MNQ ORB v2.0"] * room.map({True: 1.25, False: 0.75})
    comps = [c for c in M.columns if not c.startswith("book")]
    S = {
        "KL-ORB v2.0 tilt + NR4": (v2t + M["MNQ NR4 ORB"], (v2t != 0).astype(int) + (M["MNQ NR4 ORB"] != 0).astype(int)),
        "8-edge book (equal weight)": (M["book equal weight"] / 8 * 2, sum((M[c] != 0).astype(int) for c in comps)),
    }
    return S


def to_list(s, nt, a, b):
    m = (s.index.year >= a) & (s.index.year <= b)
    return list(zip(s[m].tolist(), nt[m].tolist()))


def main():
    S = series()
    out = []
    for an, acct in ACCTS.items():
        big = "150K" in an
        R0s = (1200, 1600, 2000, 2400, 3000) if big else (400, 550, 700, 850, 1000)
        grid = list(itertools.product(R0s, (0.25, 0.35, 0.5), (1.0, 1.5, 2.0), (0.35, 0.5, 0.7), (False, True)))
        print(f"\n==================== {an}: ${acct['target']:,} target / ${acct['dd']:,} EOD trailing DD ====================")
        for lab, (s, nt) in S.items():
            b = to_list(s, nt, 2022, 2026)
            a = to_list(s, nt, 2018, 2021)
            res = [(p, run(b, acct, p, runs=1200)) for p in grid]
            ok = [r for r in res if r[1]["med"] <= 30]
            best = sorted(ok, key=lambda r: (r[1]["pass_"] - r[1]["fail"], r[1]["pass_"]), reverse=True)[:5]
            fixed = [r for r in res if r[0][1] >= 0.5 and r[0][2] == 1.0 and r[0][3] >= 0.5 and not r[0][4]]
            print(f"  -- {lab}")
            for p, _ in best:
                c = run(b, acct, p, runs=5000, seed=99)          # fresh seed confirmation
                st = run(a, acct, p, runs=3000, seed=11)         # 2018-21 market
                tk = run(b, acct, p, runs=3000, seed=13, cost_tick=1.0)  # +$1 per contract per trade ~ +1 tick on MNQ per side
                R0, f1, m2, f2, fin = p
                print(f"    R0 ${R0:<5} f1 {f1:.2f} lock x{m2:.1f} f2 {f2:.2f} finish {'on ' if fin else 'off'} | "
                      f"pass {100*c['pass_']:3.0f}% fail {100*c['fail']:3.0f}% med {c['med']:3.0f}d paid {100*c['paid']:3.0f}% E ${c['ev']:,.0f}"
                      f" | 2018-21 {100*st['pass_']:.0f}%/{100*st['fail']:.0f}% med {st['med']:.0f}d | +costs {100*tk['pass_']:.0f}%/{100*tk['fail']:.0f}% med {tk['med']:.0f}d")
                out.append(dict(account=an, strategy=lab, R0=R0, f1=f1, lock_mult=m2, f2=f2, finish=fin,
                                pass_=c["pass_"], fail=c["fail"], med=c["med"], paid=c["paid"], ev=c["ev"],
                                stress_pass=st["pass_"], stress_fail=st["fail"], stress_med=st["med"],
                                cost_pass=tk["pass_"], cost_fail=tk["fail"]))
            fx = max((r for r in res if r[0][1] == 0.5 and r[0][2] == 1.0 and r[0][3] == 0.5 and not r[0][4] and r[1]["med"] <= 30),
                     key=lambda r: r[1]["pass_"], default=None)
            if fx:
                print(f"    (reference: plain fixed risk ${fx[0][0]} with ≤30d median: pass {100*fx[1]['pass_']:.0f}% fail {100*fx[1]['fail']:.0f}%)")
    with open(os.path.join(HERE, "pass_engine_results.json"), "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
