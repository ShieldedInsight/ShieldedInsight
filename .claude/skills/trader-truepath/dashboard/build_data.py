#!/usr/bin/env python3
"""Data for the TruePath dashboard (guide, Project 4): 15-minute candles, ORB trades and equity.
Trades come from the forward-test ledger once it has any; before that, from a replay of the same
engine (forward.settle_day) over recent sessions, labelled "replay".
    python3 build_data.py OUT.json [--days 30]"""
import datetime as dt, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import forward as F  # noqa: E402
from truepath import fetch_bars, mom5, NY  # noqa: E402

days_back = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 30
out_path = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "data.json"


def local_ts(t):
    """Lightweight Charts plots UTC; shift so the axis reads New York time."""
    return int(t.replace(tzinfo=dt.timezone.utc).timestamp()) if t.tzinfo is None else int(t.replace(tzinfo=None).replace(tzinfo=dt.timezone.utc).timestamp())


def candles15(bars):
    out, cur = [], None
    for t, o, h, l, c, v in bars:
        k = t.replace(minute=t.minute - t.minute % 15, second=0, microsecond=0)
        if cur and cur["k"] == k:
            cur["high"] = max(cur["high"], h); cur["low"] = min(cur["low"], l); cur["close"] = c
        else:
            if cur:
                out.append(cur)
            cur = dict(k=k, open=o, high=h, low=l, close=c)
    if cur:
        out.append(cur)
    return [dict(time=local_ts(x["k"]), open=x["open"], high=x["high"], low=x["low"], close=x["close"]) for x in out]


ledger = [r for r in F.read_ledger() if r.get("sym") in ("MES", "MNQ") and r.get("result") in ("target", "stop", "end of day")]
source = "forward test" if ledger else "replay"
data = dict(built=dt.datetime.now(NY).strftime("%Y-%m-%d %H:%M ET"), source=source, rules=F.RULES_VERSION, markets={})
for sym in ("MES", "MNQ"):
    m = F.MARKETS[sym]
    bars = fetch_bars(m["yahoo"], "5m", "60d")
    sessions = sorted({b[0].date() for b in bars if b[0].weekday() < 5})[-days_back:]
    first = sessions[0]
    trades = []
    if ledger:
        rows = [r for r in ledger if r["sym"] == sym]
    else:
        dly = fetch_bars(m["yahoo"], "1d", "3mo")
        rows = [r for d in sessions for r in [F.settle_day(bars, d, m, mom5(dly, d))] if r and r.get("result") in ("target", "stop", "end of day")]
    eq, curve = 0.0, []
    for r in rows:
        d = dt.date.fromisoformat(r["date"]) if isinstance(r["date"], str) else r["date"]
        if d < first:
            continue
        te = dt.datetime.combine(d, dt.time.fromisoformat(r["entry_time"]))
        tx = dt.datetime.combine(d, dt.time.fromisoformat(r["exit_time"]))
        pnl = float(r["pnl"])
        eq += pnl
        trades.append(dict(date=str(d), side=r["side"], qty=int(float(r["qty"])), entry=float(r["entry"]), exit=float(r["exit"]),
                           stop=float(r["stop"]), target=float(r["target"]), result=r["result"], pnl=round(pnl, 2),
                           t_in=local_ts(te.replace(minute=te.minute - te.minute % 15)), t_out=local_ts(tx.replace(minute=tx.minute - tx.minute % 15))))
        curve.append(dict(time=local_ts(dt.datetime.combine(d, dt.time(16, 0))), value=round(eq, 2)))
    data["markets"][sym] = dict(role=m["role"], candles=[c for c in candles15(bars) if c["time"] >= local_ts(dt.datetime.combine(first, dt.time(0, 0)))],
                                trades=trades, equity=curve, net=round(eq, 2))
with open(out_path, "w") as f:
    json.dump(data, f)
print(f"wrote {out_path}: source={source}, " + ", ".join(f"{s} {len(v['candles'])} candles / {len(v['trades'])} trades / net ${v['net']:,.0f}" for s, v in data["markets"].items()))
