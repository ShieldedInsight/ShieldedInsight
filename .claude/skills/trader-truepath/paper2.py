#!/usr/bin/env python3
"""TruePath side-by-side paper test (started Dec 19 2026 at the user's request): two simulated Tradeify Select 150K
evaluation accounts, both opened on trading day 2026-12-21, run by the same bar-by-bar engine as the 15-year backtest
(research/phases_backtest.py), settled from Yahoo 5-minute NQ=F bars after each close. Nothing here places an order.

  Account CORE    playbook letters  VOLATILE "AK", TRENDING "", CHOPPY ""      (setups A + K on volatile days only)
  Account PHASES  playbook letters  VOLATILE "ABNDKW", TRENDING "DE", CHOPPY "BEG"   (TruePath_Playbook_Phases_v2.0)

Both use the book rules decided on Dec 17 (3 trades/day, $2,000 daily limit with open trades, no hedging, 1 micro on
CPI / NFP / FOMC days, halving under 50% cushion, flat 15:55) and the account model (Select 150K: $9,000 target,
$4,500 EOD trailing drawdown checked at each bar's worst point, 40% consistency). Setup A uses the deployable ML model
(fit on all history, threshold 0.475), the same one TruePath_Playbook_Phases_v2.0.pine trades.
Frozen for the paper window: do not change rules, risk or letters while it runs.

  python3 paper2.py settle     # pull new bars, re-run both accounts from the start date, write ledgers and report
  python3 paper2.py status     # print both accounts
"""
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import urllib.request

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
P2 = os.path.join(HERE, "paper2")
OUT = os.path.join(REPO, "trader", "truepath", "paper2")
HIST = os.path.join(P2, "nq_5m_history.csv.gz")
START = "2026-12-21"
BOOKS = {
    "CORE": {"NQ": {"VOLATILE": "AK", "TRENDING": "", "CHOPPY": ""}, "ES": {}},
    "PHASES": {"NQ": {"VOLATILE": "ABNDKW", "TRENDING": "DE", "CHOPPY": "BEG"}, "ES": {}},
}
UA = {"User-Agent": "Mozilla/5.0"}


def yahoo(symbol, rng, interval):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range={rng}&interval={interval}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        res = json.load(r)["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    df = pd.DataFrame({"t": res["timestamp"], "open": q["open"], "high": q["high"], "low": q["low"], "close": q["close"],
                       "volume": q.get("volume")}).dropna(subset=["open", "high", "low", "close"])
    df["ts"] = pd.to_datetime(df.t, unit="s", utc=True)
    return df.drop(columns="t")


def update_history():
    h = pd.read_csv(HIST)
    h["ts"] = pd.to_datetime(h.ts, utc=True)
    y = yahoo("NQ=F", "60d", "5m")
    y = y[(y.ts.dt.minute % 5 == 0) & (y.ts.dt.second == 0)]          # drop Yahoo's live partial bar
    y["volume"] = y.volume.fillna(0).astype("int64")
    new = y[y.ts > h.ts.max()]
    h = pd.concat([h, new[h.columns]], ignore_index=True).drop_duplicates("ts").sort_values("ts")
    keep_from = h.ts.max() - pd.Timedelta(days=420)
    h = h[h.ts >= keep_from]
    out = h.copy()
    out["ts"] = out.ts.dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    out.to_csv(HIST, index=False)
    return len(new), h.ts.max()


def daily_csv(symbol, path):
    d = yahoo(symbol, "5y", "1d")
    d["date"] = d.ts.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    d[["date", "open", "high", "low", "close"]].to_csv(path, index=False)


def run_books(datadir):
    os.environ["PAPER_START"] = START
    sys.path.insert(0, os.path.join(HERE, "research"))
    import phases_backtest as P
    dd = os.path.join(HERE, "research", "data_days")
    rd = lambda f: {x.strip() for x in open(os.path.join(dd, f)) if x.strip()}
    cal = dict(cpi=rd("cpi_dates.txt"), nfp=rd("nfp_dates_checked.txt"))
    res = {}
    for name, book in BOOKS.items():
        P.run.last_book = {}
        T, D, acc = P.run("NQ", book, "OFF", datadir, cal)
        res[name] = (T, D, acc)
    return res


def write(res, last_bar):
    os.makedirs(OUT, exist_ok=True)
    summary = {"start": START, "last_bar_utc": str(last_bar), "updated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M"), "accounts": {}}
    lines = [f"# TruePath side-by-side paper test (Select 150K, opened {START})", "",
             f"Last bar: {last_bar} UTC. Settled by `paper2.py` from Yahoo 5-minute NQ=F bars. Simulated only.", "",
             "| Account | Status | Balance | Profit | Floor | Cushion | Trades | Win % | Passes / fails |", "|---|---|---|---|---|---|---|---|---|"]
    for name, (T, D, acc) in res.items():
        T = T if not T.empty else pd.DataFrame(columns=["day", "k", "d", "q", "pnl", "phase"])
        T.to_csv(os.path.join(OUT, f"{name.lower()}_trades.csv"), index=False)
        status = "FAILED" if acc.failed else "PASSED" if acc.passed else "active"
        if acc.npass or acc.nfail:
            status = f"{'passed' if acc.npass else 'failed'} (evaluation ended; a new one started)"
        prof = acc.eq - 150000.0
        win = 100 * (T.pnl > 0).mean() if len(T) else 0.0
        summary["accounts"][name] = dict(status=status, balance=round(acc.eq, 2), profit=round(prof, 2), floor=round(acc.floor, 2),
                                         cushion=round(acc.eq - acc.floor, 2), trades=int(len(T)), passes=acc.npass, fails=acc.nfail)
        lines.append(f"| {name} | {status} | ${acc.eq:,.0f} | ${prof:+,.0f} | ${acc.floor:,.0f} | ${acc.eq - acc.floor:,.0f} | {len(T)} | {win:.0f}% | {acc.npass} / {acc.nfail} |")
    lines += ["", "## Trades", ""]
    for name, (T, D, acc) in res.items():
        lines.append(f"### {name}")
        if T.empty:
            lines.append("No trades yet.")
        else:
            lines.append("| Day | Setup | Side | Contracts | P&L | Phase |")
            lines.append("|---|---|---|---|---|---|")
            for _, r in T.iterrows():
                lines.append(f"| {r.day} | {r.k} | {'long' if r.d > 0 else 'short'} | {r.q} | ${r.pnl:+,.2f} | {r.phase} |")
        lines.append("")
    open(os.path.join(OUT, "README.md"), "w").write("\n".join(lines) + "\n")
    json.dump(summary, open(os.path.join(OUT, "accounts.json"), "w"), indent=2)
    return summary


def cmd_settle():
    n, last = update_history()
    with tempfile.TemporaryDirectory() as tmp:
        os.symlink(HIST, os.path.join(tmp, "nq_5m.csv.gz"))
        daily_csv("%5EVIX", os.path.join(tmp, "VIX.csv"))
        daily_csv("%5EVIX3M", os.path.join(tmp, "VIX3M.csv"))
        res = run_books(tmp)
    s = write(res, last)
    print(f"new bars {n}, last bar {last}")
    for name, a in s["accounts"].items():
        print(f"{name}: {a['status']}, balance ${a['balance']:,.0f} ({a['profit']:+,.0f}), floor ${a['floor']:,.0f}, cushion ${a['cushion']:,.0f}, trades {a['trades']}")


def cmd_status():
    p = os.path.join(OUT, "accounts.json")
    print(open(p).read() if os.path.exists(p) else "no settle run yet")


if __name__ == "__main__":
    {"settle": cmd_settle, "status": cmd_status}.get((sys.argv[1:] or ["status"])[0], cmd_status)()
