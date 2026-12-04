"""Corrected walk-forward kNN ("Machine Learning: Cosine Similarity & Euclidean + Lorentzian Distance", Dec 4 2026).
Standalone strategy on MNQ (NQ 1-minute data -> 5m and 15m bars), Dec 2021 - Nov 2026 (5 years).

Fixes vs the TradingView script:
  * label = what price does NEXT: sign(close[t+4] - close[t]) (+1 up, -1 down), and a bar's label only enters the
    training set once it is known (4 bars later): no look-ahead
  * neighbours come from a sliding window of the most recent 2,000 labelled bars (every 4th bar, as the script),
    not the oldest bars on the chart
  * features scaled correctly to 0..1 by their own rolling min / max (100 bars), no swapped min / max:
      RSI(14) · KST (RSI of the KST line) · distance to session VWAP / ATR · distance to EMA(9) / ATR ·
      distance to FRAMA(14) / ATR · MACD(12,26) / ATR
  * Cosine: the 8 MOST similar; Lorentzian: the 8 CLOSEST (sum of log(1 + |diff|)); prediction = sum of their labels
  * trend filter = causal Nadaraya-Watson rational-quadratic kernel (h 8, r 8, last 25 bars), no 25-bar lag bug
  * trades: entry at the NEXT bar's open when the filtered signal changes, RTH entries 09:30-15:30, flat 15:55,
    protective stop 2 x ATR(14), $1.55 + 1 tick per side; one MNQ contract per trade
Grid fixed before running (16 configs): timeframe {5m, 15m} x distance {cosine, lorentzian} x exit {4 bars, signal /
trend flip} x trend filter {on, off}. DESIGN Dec 2021 - Dec 2024, CHECK Jan 2025 - Nov 2026 (looked at once).
Usage: python -I knn_lab.py <repo_dir>"""
import itertools
import math
import os
import statistics
import sys

import numpy as np
import pandas as pd

PV, TICK = 2.0, 0.25
COST = 2 * (1.55 + TICK * PV)          # $ per round trip per contract
START, SPLIT = pd.Timestamp("2021-12-01", tz="America/New_York"), pd.Timestamp("2025-01-01", tz="America/New_York")
K, WIN, STEP, H = 8, 2000, 4, 4


def bars(repo, rule):
    d = pd.concat(pd.read_parquet(os.path.join(repo, "research", "data", f"nq_1min_2020_2026_{s}.parquet"),
                                  columns=["ts", "open", "high", "low", "close", "volume", "sess"]) for s in ("dev", "oot"))
    d = d.set_index("ts").sort_index()
    d = d[d.index >= START - pd.Timedelta(days=200)]
    b = d.resample(rule, label="left", closed="left").agg({"open": "first", "high": "max", "low": "min", "close": "last",
                                                         "volume": "sum", "sess": "first"}).dropna(subset=["open"])
    return b


def rsi(c, n=14):
    dlt = c.diff()
    up = dlt.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-dlt.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def frama(c, h, l_, n=14):
    out = np.full(len(c), np.nan)
    half = n // 2
    hv, lv, cv = h.values, l_.values, c.values
    prev = cv[0]
    for i in range(len(c)):
        if i < n:
            out[i] = cv[i]
            prev = cv[i]
            continue
        n1 = (hv[i - n + 1:i - half + 1].max() - lv[i - n + 1:i - half + 1].min()) / half
        n2 = (hv[i - half + 1:i + 1].max() - lv[i - half + 1:i + 1].min()) / half
        n3 = (hv[i - n + 1:i + 1].max() - lv[i - n + 1:i + 1].min()) / n
        dim = (math.log(n1 + n2) - math.log(n3)) / math.log(2) if n1 > 0 and n2 > 0 and n3 > 0 else 1.0
        a = min(1.0, max(0.01, math.exp(-4.6 * (dim - 1))))
        prev = a * cv[i] + (1 - a) * prev
        out[i] = prev
    return pd.Series(out, index=c.index)


def features(b):
    c, h, l_ = b.close, b.high, b.low
    tr = pd.concat([h - l_, (h - c.shift()).abs(), (l_ - c.shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()
    tp = (h + l_ + c) / 3
    pv = (tp * b.volume).groupby(b.sess).cumsum()
    vv = b.volume.groupby(b.sess).cumsum().replace(0, np.nan)
    vwap = pv / vv
    roc = lambda n: c.diff(n)
    kst = roc(10).rolling(3).mean() + 2 * roc(15).rolling(3).mean() + 3 * roc(20).rolling(3).mean() + 4 * roc(30).rolling(3).mean()
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    raw = pd.DataFrame({
        "rsi": rsi(c),
        "kst": rsi(kst),
        "vwap": (c - vwap) / atr,
        "cpma": (c - c.ewm(span=9, adjust=False).mean()) / atr,
        "frama": (c - frama(c, h, l_)) / atr,
        "macd": macd / atr,
    })
    lo, hi = raw.rolling(100).min(), raw.rolling(100).max()
    X = ((raw - lo) / (hi - lo).replace(0, np.nan)).clip(0, 1)
    # causal rational-quadratic kernel trend (h 8, r 8, last 25 bars)
    w = np.array([(1 + i * i / (2 * 8 * 8 * 8)) ** -8 for i in range(25)])
    cv = c.values
    trend = np.full(len(c), np.nan)
    for i in range(24, len(c)):
        trend[i] = np.dot(w, cv[i - np.arange(25)]) / w.sum()
    return X, atr, pd.Series(trend, index=c.index)


def predictions(X, c, dist):
    Xv = X.values
    n = len(Xv)
    lab = np.zeros(n)
    fwd = c.shift(-H).values - c.values
    lab[:] = np.sign(np.nan_to_num(fwd))
    pred = np.zeros(n)
    ok = ~np.isnan(Xv).any(axis=1)
    for t in range(n):
        if not ok[t]:
            continue
        lo = max(0, t - H - WIN)
        idx = np.arange(t - H, lo - 1, -STEP)          # labelled (known) bars only, newest first, every 4th
        idx = idx[(idx >= 0) & ok[idx]]
        if len(idx) < 50:
            continue
        cand = Xv[idx]
        if dist == "cosine":
            num = cand @ Xv[t]
            den = np.linalg.norm(cand, axis=1) * np.linalg.norm(Xv[t])
            s = np.where(den > 0, num / np.where(den > 0, den, 1), -1)
            top = idx[np.argsort(-s)[:K]]
        else:
            dd = np.log1p(np.abs(cand - Xv[t])).sum(axis=1)
            top = idx[np.argsort(dd)[:K]]
        pred[t] = lab[top].sum()
    return pred


def backtest(b, pred, atr, trend, exit_mode, filt):
    o, h, l_, c = b.open.values, b.high.values, b.low.values, b.close.values
    mins = (b.index.hour * 60 + b.index.minute).values
    tfm = int((b.index[1] - b.index[0]).total_seconds() // 60)
    days = b.index.date
    trades = []
    sig = 0
    pos = 0
    entry = stop = 0.0
    held = 0
    for t in range(len(b) - 1):
        bull = c[t] >= trend[t] if filt else True
        bear = c[t] <= trend[t] if filt else True
        new = 1 if (pred[t] > 0 and bull) else -1 if (pred[t] < 0 and bear) else sig
        changed = new != sig
        sig = new
        nm = mins[t + 1]
        same_day = days[t + 1] == days[t]
        # manage the open position on bar t+1 (decisions made at the close of t)
        if pos:
            exit_now = False
            if exit_mode == "4bars" and held >= H:
                exit_now = True
            if exit_mode == "flip" and ((pos == 1 and (sig == -1 or c[t] < trend[t])) or (pos == -1 and (sig == 1 or c[t] > trend[t]))):
                exit_now = True
            if nm + tfm > 15 * 60 + 55 or not same_day:
                exit_now = True
            if exit_now:
                px = o[t + 1] if same_day else c[t]
                trades.append((b.index[t], pos * (px - entry) * PV - COST))
                pos = 0
        if not pos and changed and sig != 0 and same_day and 9 * 60 + 30 <= nm <= 15 * 60 + 30 and not np.isnan(atr.values[t]):
            pos, entry, held = sig, o[t + 1], 0
            stop = entry - pos * 2 * atr.values[t]
        if pos:
            held += 1
            hit = (l_[t + 1] <= stop) if pos == 1 else (h[t + 1] >= stop)
            if hit:
                px = min(stop, o[t + 1]) if pos == 1 else max(stop, o[t + 1])
                trades.append((b.index[t + 1], pos * (px - entry) * PV - COST))
                pos = 0
    return trades


def st(p):
    n = len(p)
    if n < 5:
        return f"{n} trades"
    m, s = statistics.mean(p), statistics.stdev(p)
    g, lo = sum(x for x in p if x > 0), -sum(x for x in p if x < 0)
    return f"{n:5d} tr · win {100 * sum(x > 0 for x in p) / n:3.0f}% · {m:+7.2f} $/tr · PF {g / lo if lo else 0:4.2f} · t {m / (s / math.sqrt(n)):+5.2f} · net ${sum(p):+9,.0f}"


def main():
    repo = sys.argv[1]
    rows = []
    for rule in ("15min", "5min"):
        b = bars(repo, rule)
        X, atr, trend = features(b)
        for dist in ("cosine", "lorentzian"):
            pred = predictions(X, b.close, dist)
            for ex, fl in itertools.product(("4bars", "flip"), (True, False)):
                tr = [(t, p) for t, p in backtest(b, pred, atr.fillna(method=None) if False else atr, trend.values, ex, fl) if t >= START]
                rows.append((f"{rule:<5} {dist:<10} exit {ex:<5} filter {'on ' if fl else 'off'}",
                             [p for t, p in tr if t < SPLIT], [p for t, p in tr if t >= SPLIT],
                             sorted({(t.year, t.month) for t, p in tr if t < SPLIT}), tr))
            print(f"  done {rule} {dist}", file=sys.stderr)
    def tval(p):
        return statistics.mean(p) / (statistics.stdev(p) / math.sqrt(len(p))) if len(p) > 5 else 0
    rows.sort(key=lambda r: -tval(r[1]))
    print("MNQ corrected walk-forward kNN · 1 contract · after costs · DESIGN Dec 2021 – Dec 2024, ranked by t")
    for name, d, c_, months, tr in rows:
        pm = sum(1 for ym in months if sum(p for t, p in tr if (t.year, t.month) == ym) > 0)
        print(f"  {name}  {st(d)} · months + {pm}/{len(months)}")
    best = [r for r in rows if r[1] and sum(r[1]) > 0][:3]
    print("\nSHORTLIST (top 3 by design t with positive design net) → CHECK Jan 2025 – Nov 2026, looked at once:")
    if not best:
        print("  none qualifies (no configuration made money in the design period)")
    for name, d, c_, months, tr in best:
        print(f"  {name}  design {st(d)}")
        print(f"  {'':<38}  check  {st(c_)}")


if __name__ == "__main__":
    main()
