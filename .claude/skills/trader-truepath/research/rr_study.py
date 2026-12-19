"""Reward-to-risk study (Dec 19 2026), pre-registered. Walk-forward phase book (account rules off), NQ 2012-26.
Part 1: each setup's planned target and REALISED payoff (average win / average loss, in R = dollars at risk), win rate,
        expectancy, break-even win rate, and share of trades that made >= 2R.
Part 2: setups below 2:1 get a 2R and a 3R target (E: 1.5R -> 2R / 3R; D, K, W: time exit -> 2R / 3R; G: take the
        gap fade only when the gap target is >= 1R / >= 2R). Choose per setup on 2018-21 by its own expectancy in R;
        ADOPT only if the chosen variant also beats the current rule on 2022-26 (setup expectancy AND book Sharpe).
"""
import importlib, os, sys
import numpy as np, pandas as pd
data = sys.argv[1]
os.environ["ML_MODE"] = "wf"
PER = (("2012-17", 2012, 2017), ("2018-21", 2018, 2021), ("2022-26", 2022, 2026))
BOOK = {"NQ": {"VOLATILE": "ABNDKW", "TRENDING": "DE", "CHOPPY": "BEG"}, "ES": {}}


def run(env):
    for k in ("E_R", "D_R", "K_R", "W_R", "G_MINR"):
        os.environ.pop(k, None)
    os.environ.update(env)
    import phases_backtest as P
    importlib.reload(P)
    dd = os.path.join(P.HERE, "data_days")
    rd = lambda f: {x.strip() for x in open(os.path.join(dd, f)) if x.strip()}
    cal = dict(cpi=rd("cpi_dates.txt"), nfp=rd("nfp_dates_checked.txt"))
    P.run.last_book = {}
    T, D, acc = P.run("NQ", BOOK, "OFF", data, cal)
    T["yr"] = [d.year for d in T.day]
    T["R"] = T.pnl / T.risk
    D.index = pd.to_datetime(D.index)
    return T, D


def setup_stats(t):
    if len(t) == 0:
        return None
    w, l = t.R[t.R > 0], t.R[t.R <= 0]
    payoff = w.mean() / -l.mean() if len(l) and len(w) else np.nan
    return dict(n=len(t), win=(t.R > 0).mean(), avgw=w.mean(), avgl=l.mean(), payoff=payoff, exp=t.R.mean(),
                be=1 / (1 + payoff) if payoff == payoff else np.nan, ge2=(t.R >= 2).mean(),
                pf=t.pnl[t.pnl > 0].sum() / -t.pnl[t.pnl < 0].sum())


def sharpe(D, a, b):
    d = D[(D.index.year >= a) & (D.index.year <= b)]
    return d.mean() / d.std() * np.sqrt(252)


T0, D0 = run({})
print("PART 1 - current book, per setup (R = P&L / dollars at risk at entry). Planned target: A 3R (1.5R on capped wide days),")
print("B 2R, N 3R, E 1.5R, G = yesterday's close (variable), D / K / W = no target (exit 15:55).")
for k in sorted(T0.k.unique()):
    parts = []
    for lab, a, b in PER:
        s = setup_stats(T0[(T0.k == k) & (T0.yr >= a) & (T0.yr <= b)])
        parts.append(f"{lab}: n {s['n']:4d} win {100*s['win']:2.0f}% avg win {s['avgw']:+.2f}R avg loss {s['avgl']:+.2f}R payoff {s['payoff']:.2f}:1 "
                     f"exp {s['exp']:+.3f}R (breakeven win {100*s['be']:.0f}%) >=2R {100*s['ge2']:.0f}%")
    print(f"  {k}:\n    " + "\n    ".join(parts))

print("\nPART 2 - target variants (setup expectancy in R and book Sharpe, 2012-17 / 2018-21 / 2022-26)")
grid = {"E": [("E_R", "1.5"), ("E_R", "2"), ("E_R", "3")],
        "D": [("D_R", "none"), ("D_R", "2"), ("D_R", "3")],
        "K": [("K_R", "none"), ("K_R", "2"), ("K_R", "3")],
        "W": [("W_R", "none"), ("W_R", "2"), ("W_R", "3")],
        "G": [("G_MINR", "0"), ("G_MINR", "1"), ("G_MINR", "2")]}
for k, opts in grid.items():
    res = {}
    for var, val in opts:
        T, D = (T0, D0) if (var, val) == opts[0] else run({var: val})
        st = [setup_stats(T[(T.k == k) & (T.yr >= a) & (T.yr <= b)]) for _, a, b in PER]
        sh = [sharpe(D, a, b) for _, a, b in PER]
        res[val] = (st, sh)
        print(f"  {k} {var}={val:<4}: " + " | ".join(
            f"{lab} exp {s['exp']:+.3f}R payoff {s['payoff']:.2f} PF {s['pf']:.2f} n {s['n']} book Sharpe {h:.2f}" if s else f"{lab} no trades"
            for (lab, _, _), s, h in zip(PER, st, sh)), flush=True)
    base = opts[0][1]
    pick = max(res, key=lambda v: res[v][0][1]["exp"] if res[v][0][1] else -9)
    ok = pick != base and res[pick][0][2]["exp"] > res[base][0][2]["exp"] and res[pick][1][2] > res[base][1][2]
    print(f"  -> {k}: chosen on 2018-21 = {pick}; {'ADOPT' if ok else 'KEEP current (' + base + ')'}")
