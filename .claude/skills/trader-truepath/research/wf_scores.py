"""Walk-forward ORB-filter scores for setup A (Dec 19 2026): the exact ml_orb.py procedure (logistic regression refit
each year on all prior days, 5-day embargo, threshold = the training predictions' 60th percentile -> keep the top 40%).
Writes wf_scores_nq.csv (day, p, thr, keep). Usage: python wf_scores.py <data15_dir>"""
import os
import sys

import numpy as np
import pandas as pd

import ml_audit as A
import ml_orb as MO
import wide_lab as W
from payout_lab import load_days

data = sys.argv[1]
df = A.build(data, "nq")
D = {dd["date"]: dd for dd in load_days(data, "nq")}
df = df[df.index.isin(D.keys())]
base = {}
for d in df.index:
    W.NORMAL_K = 3.0
    r = W.day_result(D[d], 0, "D")
    base[d] = r["pnl"] if r and r["taken"] else 0.0
base = pd.Series(base)
X = MO.side_adjust(df)
win = (base > 0).astype(float).where(base != 0)
p, t40 = MO.walk(X, win, range(2012, 2027), "clf", keep=0.40)
out = pd.DataFrame({"p": p, "thr": t40})
out["keep"] = out.p >= out.thr
out.index.name = "day"
out.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "wf_scores_nq.csv"))
print(out.dropna().groupby(out.dropna().index.map(lambda d: d.year)).keep.mean().round(2).to_dict())
