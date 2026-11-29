#!/usr/bin/env python3
"""Morning brief data: futures snapshot, ES/NQ multi-timeframe alignment, data freshness.
Standard library only; reuses the TruePath Yahoo fetcher. Prints JSON for Claude to summarize."""
import datetime as dt, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "trader-truepath"))
from truepath import fetch_bars, NY  # noqa: E402

WATCH = {"ES": "ES=F", "NQ": "NQ=F", "YM": "YM=F", "RTY": "RTY=F", "GC": "GC=F", "CL": "CL=F", "ZN": "ZN=F", "VIX": "^VIX"}
TFS = [("1W", "1wk", "2y", 1), ("1D", "1d", "6mo", 1), ("4h", "60m", "60d", 4), ("1h", "60m", "30d", 1), ("15m", "15m", "10d", 1)]


def ema(xs, n):
    k, out = 2 / (n + 1), []
    for x in xs:
        out.append(x if not out else out[-1] + k * (x - out[-1]))
    return out


def trend(closes):
    """+1 / -1 / 0: close vs EMA20 and the EMA20's 3-bar slope agree."""
    if len(closes) < 25:
        return None
    e = ema(closes, 20)
    up, slope = closes[-1] > e[-1], e[-1] - e[-4]
    return 1 if up and slope > 0 else -1 if not up and slope < 0 else 0


def mtf(sym):
    out = {}
    for name, iv, rng, agg in TFS:
        try:
            b = fetch_bars(sym, iv, rng)
        except SystemExit:
            out[name] = None
            continue
        c = [x[4] for x in b]
        if agg > 1:
            c = c[agg - 1::agg]
        out[name] = trend(c)
    vals = [v for v in out.values() if v is not None]
    score = sum(vals)
    status = "ALIGNED UP" if score >= 4 else "ALIGNED DOWN" if score <= -4 else "LEANING UP" if score >= 2 else "LEANING DOWN" if score <= -2 else "MIXED"
    return dict(by_tf=out, score=score, status=status)


def main():
    now = dt.datetime.now(NY)
    snap, stale = {}, []
    for k, s in WATCH.items():
        try:
            d = fetch_bars(s, "1d", "10d")
            i5 = fetch_bars(s, "5m", "5d")
        except SystemExit as e:
            snap[k] = {"error": str(e)}
            continue
        last = i5[-1] if i5 else d[-1]
        prev = d[-2][4] if len(d) >= 2 else None
        age = (now - last[0]).total_seconds() / 60
        snap[k] = dict(last=round(last[4], 2), prev_close=prev, chg_pct=round(100 * (last[4] / prev - 1), 2) if prev else None,
                       as_of=last[0].strftime("%a %H:%M ET"), minutes_old=round(age))
        if age > 90 and now.weekday() < 5 and 9 <= now.hour < 16:
            stale.append(k)
    print(json.dumps(dict(as_of=now.strftime("%Y-%m-%d %H:%M ET"), snapshot=snap,
                          mtf={"ES": mtf("ES=F"), "NQ": mtf("NQ=F")}, stale=stale), indent=1))


if __name__ == "__main__":
    main()
