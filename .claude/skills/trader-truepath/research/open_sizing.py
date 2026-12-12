"""Open sizing / leg-weight search on Tradeify's official 150K (and 300K) evaluation rules (tradeify.co pricing table,
Dec 12 2026; see prop_pack/FIRM_RULES_OFFICIAL.md). Nothing is preset: risk, halving and the weight of every leg are
searched. Legs ($400 base risk, daily P&L, after costs): MNQ Key-Level ORB v2.0 tilt (always on), MNQ NR4 ORB, MNQ
overnight long, MES NY ORB (09:00-10:00 range, candle side, first break, 3R).
Search on 2022-26 day blocks (common random numbers), confirm on fresh seeds and on 2018-21 days.
Daily-loss-limit breach = failed evaluation (conservative: the official page does not say how a breach is treated).
Usage: python open_sizing.py"""
import itertools
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
PLANS = {
    "Select 150K, consistency 50%": dict(target=9000, dd=4500, dll=None, cons=0.50, price=258),
    "Select 150K, consistency 40%": dict(target=9000, dd=4500, dll=None, cons=0.40, price=258),
    "Select 150K, consistency 30%": dict(target=9000, dd=4500, dll=None, cons=0.30, price=258),
    "Growth 150K (DLL $3,750, no consistency)": dict(target=9000, dd=5000, dll=3750, cons=None, price=258),
    "Select 300K (DLL $4,000, consistency 40%)": dict(target=14000, dd=8000, dll=4000, cons=0.40, price=368),
}


def legs():
    M = pd.read_csv(os.path.join(HERE, "sharpe_books_daily.csv"), index_col=0, parse_dates=True)
    ON = pd.read_csv(os.path.join(HERE, "overnight_daily.csv"), index_col=0, parse_dates=True)
    SO = pd.read_csv(os.path.join(HERE, "session_orb_daily.csv"), index_col=0, parse_dates=True)
    Fl = pd.read_csv(os.path.join(HERE, "level_orb_flags_mnq.csv"), index_col=0, parse_dates=True)
    idx = M.index.union(ON.index).union(SO.index)
    idx = idx[(idx.year >= 2018) & (idx.dayofweek < 5)]
    M, ON, SO = M.reindex(idx).fillna(0.0), ON.reindex(idx).fillna(0.0), SO.reindex(idx).fillna(0.0)
    room = Fl["room"].reindex(idx).fillna(False).astype(bool)
    return pd.DataFrame({"v2t": M["MNQ ORB v2.0"] * room.map({True: 1.25, False: 0.75}),
                         "nr4": M["MNQ NR4 ORB"], "on": ON["MNQ ON-A"], "mes": SO["MES NY"]}, index=idx)


def boot_index(n, runs, horizon, seed, block=5):
    rng = np.random.default_rng(seed)
    nb = horizon // block + 1
    starts = rng.integers(0, n - block, size=(runs, nb))
    return (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(runs, -1)[:, :horizon]


def sim(X, plan, R, hk):
    """X: runs x horizon daily P&L at $400 base risk. Returns pass, fail, median days to pass."""
    runs, H = X.shape
    bal = np.zeros(runs); peak = np.zeros(runs); floor = np.full(runs, -plan["dd"]); best = np.zeros(runs)
    state = np.zeros(runs, dtype=int)       # 0 active, 1 pass, -1 fail
    day = np.full(runs, -1)
    thr = hk * plan["dd"] if hk else -1e18
    for t in range(H):
        a = state == 0
        if not a.any():
            break
        cush = bal - floor
        r = np.where(cush < thr, max(200.0, R / 2), R) / 400.0
        x = X[:, t] * r
        if plan["dll"]:
            hit = a & (x <= -plan["dll"])
            state[hit] = -1
            a = state == 0
        bal = np.where(a, bal + x, bal)
        best = np.where(a, np.maximum(best, x), best)
        peak = np.where(a, np.maximum(peak, bal), peak)
        f = a & (bal <= floor)
        state[f] = -1
        a = state == 0
        floor = np.where(a, np.minimum(peak - plan["dd"], 0.0), floor)
        ok = a & (bal >= plan["target"])
        if plan["cons"]:
            ok &= best <= plan["cons"] * bal
        state[ok] = 1
        day[ok] = t + 1
    p, fl = (state == 1).mean(), (state == -1).mean()
    med = float(np.median(day[state == 1])) if (state == 1).any() else 999.0
    return p, fl, med


def main():
    L = legs()
    b = L[L.index.year >= 2022]
    a = L[L.index.year <= 2021]
    H = 200
    Ib = boot_index(len(b), 800, H, 7)
    Ib2 = boot_index(len(b), 4000, H, 99)
    Ia = boot_index(len(a), 3000, H, 11)
    W = list(itertools.product((0, 0.5, 1.0), (0, 0.5, 1.0), (0, 0.5, 1.0)))
    Rs = (600, 900, 1200, 1500, 1800, 2200, 2600, 3000)
    HKs = (None, 0.3, 0.5, 0.7)
    print("Legs 2022-26 annual Sharpe:", {c: round(L[c][L.index.year >= 2022].mean() / L[c][L.index.year >= 2022].std() * np.sqrt(252), 2) for c in L})
    print("Legs 2018-21 annual Sharpe:", {c: round(L[c][L.index.year <= 2021].mean() / L[c][L.index.year <= 2021].std() * np.sqrt(252), 2) for c in L})
    for pn, plan in PLANS.items():
        res = []
        for (wn, wo, wm) in W:
            sb = (b.v2t + wn * b.nr4 + wo * b.on + wm * b.mes).values
            Xb = sb[Ib]
            for R in Rs if "300K" not in pn else tuple(int(r * 1.6) for r in Rs):
                for hk in HKs:
                    p, f, m = sim(Xb, plan, R, hk)
                    res.append(((wn, wo, wm, R, hk), p, f, m))
        picks = {
            "max pass - fail": max(res, key=lambda r: r[1] - r[2]),
            "max pass, median <= 30d": max([r for r in res if r[3] <= 30] or res, key=lambda r: (r[1], -r[2])),
            "lowest cost per pass": min(res, key=lambda r: plan["price"] / max(r[1], 1e-6) * (1 + r[3] / 250)),
            "pass >= 60% & fail <= 40% & median <= 30d": max([r for r in res if r[1] >= .6 and r[2] <= .4 and r[3] <= 30] or [(None, 0, 1, 999)], key=lambda r: r[1] - r[2]),
        }
        print(f"\n==================== Tradeify {pn}: ${plan['target']:,} target / ${plan['dd']:,} EOD DD ====================")
        for lab, r in picks.items():
            if r[0] is None:
                print(f"  {lab:<44} none found in {len(res)} configurations")
                continue
            (wn, wo, wm, R, hk) = r[0]
            sb2 = (b.v2t + wn * b.nr4 + wo * b.on + wm * b.mes).values
            sa = (a.v2t + wn * a.nr4 + wo * a.on + wm * a.mes).values
            pc, fc, mc = sim(sb2[Ib2], plan, R, hk)
            ps, fs, ms = sim(sa[Ia], plan, R, hk)
            print(f"  {lab:<44} ORB risk ${R:<5} NR4 x{wn} overnight x{wo} MES-ORB x{wm} halve {hk or 'off'} | "
                  f"2022-26 pass {100*pc:.0f}% fail {100*fc:.0f}% med {mc:.0f}d | 2018-21 pass {100*ps:.0f}% fail {100*fs:.0f}% med {ms:.0f}d | "
                  f"eval cost per pass ${plan['price']/max(pc,1e-6):,.0f}")


if __name__ == "__main__":
    main()
