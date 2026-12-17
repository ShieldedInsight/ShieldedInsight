"""Prop sim with the Tradeify drawdown mechanics from the user's Dec 17 2026 screenshots (Google AI summary citing the
Tradeify Help Center; unverified against the help center itself, which blocks this container):
  * Floor = highest END-OF-DAY balance - drawdown; it never moves down.
  * LOCK: funded accounts only (official help article 10495897, pasted by the user Dec 17 2026): EVALUATIONS DO NOT LOCK.
    Set LOCK=1 to see the effect of a lock (funded behaviour).
  * REAL-TIME BREACH: touching the floor intraday fails the account, even if price recovers.
  * Daily loss limit = SOFT pause: trading stops for the day at -DLL (the loss is capped there), the account lives.
We only have daily P&L per leg, so the intraday low is bracketed:
  EOD     floor checked on the close only (the old sim, optimistic)
  WORST   every leg traded that day touches its full stop before it resolves (intraday low = balance - all risk on)
          (pessimistic: open losses rarely all line up)
Legs (as in open_sizing.py): MNQ ORB v2.0 with the key-level tilt, MNQ NR4 ORB, MNQ overnight long; base risk $400.
Usage: python prop_rules_v2.py"""
import itertools
import os

import numpy as np
import pandas as pd

from open_sizing import boot_index

HERE = os.path.dirname(os.path.abspath(__file__))
PLANS = {
    "Growth 150K": dict(target=9000, dd=5000, dll=3750, cons=None),
    "Select 150K, 40% consistency": dict(target=9000, dd=4500, dll=None, cons=0.40),
    "Select 150K, 30% consistency": dict(target=9000, dd=4500, dll=None, cons=0.30),
}


def legs():
    M = pd.read_csv(os.path.join(HERE, "sharpe_books_daily.csv"), index_col=0, parse_dates=True)
    ON = pd.read_csv(os.path.join(HERE, "overnight_daily.csv"), index_col=0, parse_dates=True)
    Fl = pd.read_csv(os.path.join(HERE, "level_orb_flags_mnq.csv"), index_col=0, parse_dates=True)
    idx = M.index.union(ON.index)
    idx = idx[(idx.year >= 2018) & (idx.dayofweek < 5)]
    M, ON = M.reindex(idx).fillna(0.0), ON.reindex(idx).fillna(0.0)
    tilt = Fl["room"].reindex(idx).fillna(False).astype(bool).map({True: 1.25, False: 0.75})
    P = pd.DataFrame({"v2t": M["MNQ ORB v2.0"] * tilt, "nr4": M["MNQ NR4 ORB"], "on": ON["MNQ ON-A"]}, index=idx)
    K = pd.DataFrame({"v2t": (M["MNQ ORB v2.0"] != 0) * 400.0 * tilt, "nr4": (M["MNQ NR4 ORB"] != 0) * 400.0,
                      "on": (ON["MNQ ON-A"] != 0) * 400.0}, index=idx)          # risk at stake per leg, $400 base
    return P, K


def sim(X, Rk, plan, R, hk, mode):
    """X, Rk: runs x horizon day P&L and day risk-at-stake (both at $400 base). Returns pass, fail, median days."""
    runs, H = X.shape
    bal = np.zeros(runs); peak = np.zeros(runs); floor = np.full(runs, -float(plan["dd"])); best = np.zeros(runs)
    state = np.zeros(runs, dtype=int); day = np.full(runs, -1)
    thr = hk * plan["dd"] if hk else -1e18
    lock_at = plan["dd"] + 100.0 if os.environ.get("LOCK") == "1" else 1e18
    lock_floor = 100.0
    for t in range(H):
        a = state == 0
        if not a.any():
            break
        r = np.where(bal - floor < thr, max(200.0, R / 2), R) / 400.0
        x, risk = X[:, t] * r, Rk[:, t] * r
        if plan["dll"]:
            x = np.maximum(x, -plan["dll"])                                   # soft pause: stop for the day
            risk = np.minimum(risk, plan["dll"])
        low = bal - risk if mode == "WORST" else bal + np.minimum(x, 0)
        state[a & (np.minimum(low, bal + x) <= floor)] = -1                   # real-time breach
        a = state == 0
        bal = np.where(a, bal + x, bal)
        best = np.where(a, np.maximum(best, x), best)
        peak = np.where(a, np.maximum(peak, bal), peak)
        floor = np.where(a, np.where(peak >= lock_at, lock_floor, np.maximum(floor, peak - plan["dd"])), floor)
        ok = a & (bal >= plan["target"])
        if plan["cons"]:
            ok &= best <= plan["cons"] * bal
        state[ok] = 1; day[ok] = t + 1
    p, f = (state == 1).mean(), (state == -1).mean()
    return p, f, float(np.median(day[state == 1])) if (state == 1).any() else 999.0


def main():
    P, K = legs()
    H = 250
    print("Tradeify 150K evaluations: EOD high-water floor, real-time breach, soft DLL, lock " + ("ON" if os.environ.get("LOCK") == "1" else "OFF (evaluations never lock)") + ".")
    print("EOD = floor checked on closes only (optimistic) · WORST = every open trade touches its stop first (pessimistic)\n")
    for pn, plan in PLANS.items():
        print(f"==== {pn}: ${plan['target']:,} target, ${plan['dd']:,} drawdown" + (f", ${plan['dll']:,} DLL (soft)" if plan["dll"] else "") +
              (f", {int(plan['cons']*100)}% consistency" if plan["cons"] else "") + " ====")
        rows = []
        for R, wn, wo, hk in itertools.product((600, 900, 1200), (0, 0.5), (0, 0.5), (None, 0.5)):
            line = {}
            for lab, sel, seed in (("2022-26", P.index.year >= 2022, 99), ("2018-21", P.index.year <= 2021, 11)):
                S = (P.v2t + wn * P.nr4 + wo * P.on)[sel].values
                Kk = (K.v2t + wn * K.nr4 + wo * K.on)[sel].values
                I = boot_index(len(S), 3000, H, seed)
                for mode in ("EOD", "WORST"):
                    line[(lab, mode)] = sim(S[I], Kk[I], plan, R, hk, mode)
            rows.append(((R, wn, wo, hk), line))
        rows.sort(key=lambda r: -(r[1][("2022-26", "WORST")][0] - r[1][("2022-26", "WORST")][1] +
                                 r[1][("2018-21", "WORST")][0] - r[1][("2018-21", "WORST")][1]))
        for (R, wn, wo, hk), ln in rows[:8]:
            s = " | ".join(f"{lab} {mode}: {100*ln[(lab, mode)][0]:3.0f}/{100*ln[(lab, mode)][1]:3.0f}% {ln[(lab, mode)][2]:4.0f}d"
                           for lab in ("2022-26", "2018-21") for mode in ("EOD", "WORST"))
            print(f"  ORB ${R:<5} NR4 x{wn} ON x{wo} halve {hk or 'off':<4} -> {s}")
        print()


if __name__ == "__main__":
    main()
