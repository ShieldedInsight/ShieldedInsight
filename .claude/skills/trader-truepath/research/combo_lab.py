"""ML score + displacement confluence (Dec 5 2026): trade top-scored days, size up only on displacement days.
v1.9 trade rules (exit_lab V1). Displacement = |09:00-10:00 body| / ATR in the top third (walk-forward expanding
quantile, adaptive_lab.py). Grid fixed before running:
  days      ML top 60% (v1.9 default) | ML top 40%
  sizing    $400 flat | $600 on displacement days, else $400 | $800 on displacement days, else $400 |
            displacement days only at $400 | displacement days only at $600
Scored 2012-21 (choose) / 2022-26 (check): win %, $/trade, $/day, PF; per $80 Tradeify 50K purchase
(starts 2018-26 | 2022-26 | bootstrap): pass %, median days to pass, paid %, median days to 1st payout, $.
Usage: python combo_lab.py <data_dir>"""
import random, statistics, sys
import pandas as pd
import exit_lab as E, eval_levers as EL, ml_audit as A, ml_orb as MO, wide_lab as W
from payout_lab import load_days


def main():
    data = sys.argv[1]
    df = A.build(data, "nq")
    D = {dd["date"]: dd for dd in load_days(data, "nq")}
    df = df[df.index.isin(D.keys())]
    disp = df.body.abs() * df.or_atr
    is_disp = (disp >= disp.expanding(min_periods=250).quantile(0.67).shift(1)).fillna(False)
    base = pd.Series({d: (lambda r: r["pnl"] if r and r["taken"] else 0.0)(W.day_result(D[d], 0, "D")) for d in df.index})
    win = (base > 0).astype(float).where(base != 0)
    X = MO.side_adjust(df)
    p, t60 = MO.walk(X, win, range(2012, 2027), "clf", keep=0.60)
    _, t40 = MO.walk(X, win, range(2012, 2027), "clf", keep=0.40)
    keep = {"top 60%": (p >= t60).fillna(False), "top 40%": (p >= t40).fillna(False)}
    tr = {}
    for r in (400.0, 600.0, 800.0):
        E.RISK = r
        tr[r] = pd.Series({d: (E.trade(D[d], "V1") or 0.0) for d in df.index})
    E.RISK = 400.0
    S = {}
    for kn, k in keep.items():
        S[f"{kn} · $400 flat"] = tr[400.0].where(k, 0.0)
        S[f"{kn} · $600 displacement / $400"] = tr[600.0].where(k & is_disp, 0.0) + tr[400.0].where(k & ~is_disp, 0.0)
        S[f"{kn} · $800 displacement / $400"] = tr[800.0].where(k & is_disp, 0.0) + tr[400.0].where(k & ~is_disp, 0.0)
        S[f"{kn} · displacement only $400"] = tr[400.0].where(k & is_disp, 0.0)
        S[f"{kn} · displacement only $600"] = tr[600.0].where(k & is_disp, 0.0)
    pol = dict(eval=400.0, funded=400.0)
    print("ML score + displacement · after costs")
    print(f"  {'variant':<36} {'2012-21 win·$/tr·$/day·PF':<32} {'2022-26 win·$/tr·$/day·PF':<32}  per purchase: pass days paid days $  (2018-26 | 2022-26 | bootstrap)")
    for name, s in S.items():
        cols = []
        for a, b in ((2012, 2021), (2022, 2026)):
            x = s[s.index.map(lambda d: a <= d.year <= b)]
            t = x[x != 0]
            g, l_ = t[t > 0].sum(), -t[t < 0].sum()
            cols.append(f"{100 * (t > 0).mean():3.0f}% {t.mean():+6.1f} {x.mean():+5.1f} {g / l_ if l_ else 0:4.2f}")
        dates, pnl = list(s.index), list(s.values)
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
        print(f"  {name:<36} {cols[0]:<32} {cols[1]:<32}  {' | '.join(txt)}")


if __name__ == "__main__":
    main()
