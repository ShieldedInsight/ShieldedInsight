"""High-confluence trades (Dec 5 2026): fewer, better-scored TruePath ML days, bigger size on the best ones.
v1.9 trade rules (exit_lab V1: normal days 3R, wide days capped 1.5x, no half size). ML score walk-forward (ml_orb.py).
Grid fixed before running:
  keep share    top 20% | 30% | 40% | 60% (v1.9) of days by ML score (threshold = training-quantile)
  sizing        $400 | $800 on kept days; TIERED = $400 on kept days, $800 on the top-20% days
  confluence+   v1.9 days (60%) where the overnight flow ALSO agrees with the side
Scored: win %, $/trade, $/day (all days), PF in 2012-21 and 2022-26; per $80 Tradeify 50K purchase (starts 2018-26 /
2022-26 / bootstrap): pass %, median trading days to pass, paid %, median days to 1st payout, $ per purchase.
Usage: python confluence_lab.py <data_dir>"""
import random, statistics, sys
import pandas as pd
import exit_lab as E, ml_audit as A, ml_orb as MO, wide_lab as W, eval_levers as EL
from payout_lab import load_days


def main():
    data = sys.argv[1]
    df = A.build(data, "nq")
    D = {dd["date"]: dd for dd in load_days(data, "nq")}
    df = df[df.index.isin(D.keys())]
    base = pd.Series({d: (lambda r: r["pnl"] if r and r["taken"] else 0.0)(W.day_result(D[d], 0, "D")) for d in df.index})
    win = (base > 0).astype(float).where(base != 0)
    X = MO.side_adjust(df)
    p, _ = MO.walk(X, win, range(2012, 2027), "clf", keep=0.60)
    thr = {k: MO.walk(X, win, range(2012, 2027), "clf", keep=k)[1] for k in (0.2, 0.3, 0.4, 0.6)}
    tr = {}
    for r in (400.0, 800.0):
        E.RISK = r
        tr[r] = pd.Series({d: (E.trade(D[d], "V1") or 0.0) for d in df.index})
    E.RISK = 400.0
    flow_ok = (X["flow_s"] > 0)
    keepk = {k: (p >= thr[k]).fillna(False) for k in thr}
    S = {}
    for k in (0.2, 0.3, 0.4, 0.6):
        for r in (400.0, 800.0):
            S[f"top {int(k * 100)}% · ${int(r)}"] = tr[r].where(keepk[k], 0.0)
    S["TIERED 60% · $400 / top-20% $800"] = tr[400.0].where(keepk[0.6] & ~keepk[0.2], 0.0) + tr[800.0].where(keepk[0.2], 0.0)
    S["v1.9 + overnight flow agrees · $400"] = tr[400.0].where(keepk[0.6] & flow_ok, 0.0)
    S["v1.9 + overnight flow agrees · $800"] = tr[800.0].where(keepk[0.6] & flow_ok, 0.0)
    print("High-confluence TruePath ML · after costs")
    print(f"  {'variant':<36} {'2012-21: win · $/tr · $/day · PF':<36} {'2022-26: win · $/tr · $/day · PF':<36}  per purchase: pass · days→pass · paid · days→1st $ · $   (2018-26 | 2022-26 | bootstrap)")
    for name, s in S.items():
        cols = []
        for a, b in ((2012, 2021), (2022, 2026)):
            x = s[s.index.map(lambda d: a <= d.year <= b)]
            t = x[x != 0]
            g, l_ = t[t > 0].sum(), -t[t < 0].sum()
            cols.append(f"{100 * (t > 0).mean():3.0f}% · {t.mean():+6.1f} · {x.mean():+5.1f} · {g / l_ if l_ else 0:4.2f}")
        dates, pnl = list(s.index), list(s.values)
        pol = dict(eval=400.0, funded=400.0)
        views = [[EL.account({q: pnl for q in EL.RISKS}, i, pol) for i, d in enumerate(dates) if d.year >= lo] for lo in (2018, 2022)]
        i0 = next(i for i, d in enumerate(dates) if d.year >= 2018)
        bs, rng, bo = pnl[i0:], random.Random(4), []
        for _ in range(1500):
            seq = []
            while len(seq) < 504:
                j = rng.randrange(0, len(bs) - 20)
                seq += bs[j:j + 20]
            bo.append(EL.account({q: seq[:504] for q in EL.RISKS}, 0, pol))
        views.append(bo)
        txt = []
        for outs in views:
            n = len(outs)
            ps = [o for o in outs if o[0] == "pass"]
            paid = [o for o in outs if o[2] is not None]
            txt.append(f"{100 * len(ps) / n:3.0f}% {statistics.median([o[1] for o in ps]) if ps else float('nan'):3.0f}d {100 * len(paid) / n:3.0f}% {statistics.median([o[2] for o in paid]) if paid else float('nan'):3.0f}d ${statistics.mean(o[3] for o in outs):5,.0f}")
        print(f"  {name:<36} {cols[0]:<36} {cols[1]:<36}  {' | '.join(txt)}")


if __name__ == "__main__":
    main()
