"""Detail for the trend plateau: Supertrend and Double Supertrend, RTH window, MES / MNQ.
Per setting: PF in-sample / out-of-sample, both sides and short-only; and the per-year,
per-side numbers with t-stats for the pooled plateau."""
import itertools, math
import vwap_lab as L
from vwap_robust import COMM, SLIP, add_atr, pf
from trend_robust import states, run

def tstat(p):
    n = len(p)
    if n < 3: return 0
    m = sum(p) / n; sd = math.sqrt(sum((x - m) ** 2 for x in p) / (n - 1))
    return m / (sd / math.sqrt(n)) if sd else 0

for sym, pv in (("MNQ", 2.0), ("MES", 5.0)):
    B = L.annotate(L.T.fetch_bars(L.YAHOO[sym], "60m", "730d")); add_atr(B)
    P = {"tick": 0.25, "bar": 60, "cost": 2 * (COMM[sym] / pv + SLIP[sym] * 0.25)}
    S = states(B)
    for fam in ("Supertrend", "Double ST"):
        print(f"\n{sym} · {fam} · RTH · PF IS / OOS (both sides | short only)")
        print(f"  {'setting':<22}" + "".join(f"{e:>22}" for e in ("2R", "3R", "opp", "trail", "eod")))
        pool = []
        for (lab, st), stop in itertools.product(S[fam].items(), ("atr1", "atr2", "swing5")):
            line = f"  {lab + '/' + stop:<22}"
            for ex in ("2R", "3R", "opp", "trail", "eod"):
                tr = run(B, st, P, "RTH", stop, ex)
                pool += tr
                a = lambda f: pf([p for d, s, p in tr if f(d, s)])
                line += f"  {a(lambda d,s: d.year<2026):4.2f}/{a(lambda d,s: d.year==2026):4.2f}|{a(lambda d,s: d.year<2026 and s==-1):4.2f}/{a(lambda d,s: d.year==2026 and s==-1):4.2f}"
            print(line)
        print("  pooled plateau (all 45 settings, trades counted once per setting) by year and side:")
        for y in (2024, 2025, 2026):
            for side, nm in ((1, "long "), (-1, "short")):
                p = [x for d, s, x in pool if d.year == y and s == side]
                print(f"    {y} {nm} PF {pf(p):4.2f} · {sum(p)/max(len(p),1)*pv:+7.2f} $/trade/contract · t {tstat(p):+5.2f} · n {len(p)//45} per setting")
