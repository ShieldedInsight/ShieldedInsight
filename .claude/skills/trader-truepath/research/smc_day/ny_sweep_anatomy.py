"""Why do both the NY sweep reversal AND the failed-sweep breakout lose? Anatomy of every reclaimed NY sweep, 2012-2026.
Usage: python ny_sweep_anatomy.py <data15_dir>"""
import os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import smc_v2 as V  # noqa: E402

H_ = 24   # bars to watch (2 hours on 5-min)
for name, f in (("ES", "es_5m.parquet"), ("NQ", "nq_5m.parquet")):
    sp = V.MKTS[name]
    B = V.Bars(pd.read_parquet(os.path.join(sys.argv[1], f)), sp)
    ev = [e for e in V.key_levels(B) if any(a <= B.m[e["tr"]] < b for a, b in sp["ny"]) and e["tr"] + H_ < B.n]
    rows = []
    for e in ev:
        i, s, a = e["tr"], e["dir"], B.atr[e["tr"]]
        if np.isnan(a) or a <= 0:
            continue
        c0 = B.C[i]
        hi, lo = B.H[i + 1:i + 1 + H_], B.L[i + 1:i + 1 + H_]
        rev_path = (hi - c0) / a if s == 1 else (c0 - lo) / a          # reversal-direction excursion per bar
        brk_path = (c0 - lo) / a if s == 1 else (hi - c0) / a          # breakout-direction excursion per bar
        ext_d = abs(c0 - e["ext"]) / a                                 # distance from reclaim close to sweep extreme
        beyond = ((e["ext"] - lo) if s == 1 else (hi - e["ext"])) / a  # how far past the extreme price went
        taken = beyond.max() > 0
        # race: which comes first, +1 ATR reversal or the extreme taken out?
        k_rev = np.argmax(rev_path >= 1.0) if (rev_path >= 1.0).any() else 99
        k_tk = np.argmax(beyond > 0) if taken else 99
        # after taking out the extreme: does it run 1 ATR beyond, or come back through the swept level?
        run1 = come_back = False
        if taken:
            k = k_tk
            past = beyond[k:]
            back = ((hi[k:] - e["level"]) if s == 1 else (e["level"] - lo[k:])) > 0
            k_run = np.argmax(past >= 1.0) if (past >= 1.0).any() else 99
            k_back = np.argmax(back) if back.any() else 99
            run1, come_back = k_run < k_back, k_back < k_run
        rows.append(dict(yr=B.day[i].year, ext_d=ext_d, taken=taken, max_beyond=beyond.max(), rev_first=k_rev < k_tk,
                         rev1=(rev_path >= 1).any(), brk1=(brk_path >= 1).any(), both1=(rev_path >= 1).any() and (brk_path >= 1).any(),
                         run1=run1, come_back=come_back, mfe_rev=rev_path.max(), mfe_brk=brk_path.max()))
    d = pd.DataFrame(rows)
    # random-bar baseline (NY bars, random side): same race with a pseudo-extreme at the same distance
    rng = np.random.default_rng(3)
    nyb = np.where([any(a <= m < b for a, b in sp["ny"]) for m in B.m[:-H_ - 1]])[0]
    smp = rng.choice(nyb, 6000, replace=False)
    rb = []
    for i in smp:
        a = B.atr[i]
        if np.isnan(a) or a <= 0:
            continue
        s = rng.choice([-1, 1]); c0 = B.C[i]; dist = rng.choice(d.ext_d.values) * a
        ext = c0 - s * dist
        hi, lo = B.H[i + 1:i + 1 + H_], B.L[i + 1:i + 1 + H_]
        rp = (hi - c0) / a if s == 1 else (c0 - lo) / a
        bp = ((ext - lo) if s == 1 else (hi - ext)) / a
        kr = np.argmax(rp >= 1) if (rp >= 1).any() else 99; kt = np.argmax(bp > 0) if (bp > 0).any() else 99
        rb.append(dict(taken=(bp > 0).any(), rev_first=kr < kt, both1=(rp >= 1).any() and ((c0 - lo) / a if s == 1 else (hi - c0) / a).max() >= 1))
    r = pd.DataFrame(rb)
    P = lambda x: f"{100 * x:4.0f}%"  # noqa: E731
    print(f"\n######## {name} · {len(d):,} reclaimed NY sweeps 2012-2026 · next {H_} bars (2 h) · ATR = 14-bar ATR at the reclaim")
    print(f"  reclaim close sits {d.ext_d.median():.2f} ATR (median) from the sweep extreme -> the 'invalidation' is very close")
    print(f"  extreme taken out within 2 h: {P(d.taken.mean())} (random bar, same distance: {P(r.taken.mean())})")
    print(f"    of those, median overshoot past the extreme: {d[d.taken].max_beyond.median():.2f} ATR · overshoot < 0.25 ATR: {P((d[d.taken].max_beyond < .25).mean())}")
    print(f"    after taking it out: runs 1 ATR beyond FIRST {P(d[d.taken].run1.mean())} · comes back through the level FIRST {P(d[d.taken].come_back.mean())}")
    print(f"  race from the reclaim close: +1 ATR reversal before the extreme is taken: {P(d.rev_first.mean())} (random: {P(r.rev_first.mean())})")
    print(f"  BOTH a 1-ATR reversal move and a 1-ATR breakout move inside 2 h: {P(d.both1.mean())} (random: {P(r.both1.mean())})")
    print(f"  max move in 2 h: reversal side {d.mfe_rev.median():.2f} ATR vs breakout side {d.mfe_brk.median():.2f} ATR (medians)")
    for lab, a_, b_ in (("2012-21", 2012, 2021), ("2022-26", 2022, 2026)):
        x = d[(d.yr >= a_) & (d.yr <= b_)]
        print(f"    {lab}: taken {P(x.taken.mean())} · reversal first {P(x.rev_first.mean())} · both sides 1 ATR {P(x.both1.mean())} · "
              f"after take-out: run on {P(x[x.taken].run1.mean())} / come back {P(x[x.taken].come_back.mean())}")
