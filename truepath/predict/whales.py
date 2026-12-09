"""Polymarket leaderboard + "whale" reader (public, read-only data; nothing is traded here).

    python truepath/predict/whales.py consistency [--top 10] [--days 120]   # score the top traders for consistency
    python truepath/predict/whales.py watch [--top 10] [--period MONTH] [--json] # this month's top traders: biggest open positions + any in markets we hold

Data: data-api.polymarket.com/v2 (leaderboard, positions, trades; cursor-paged). Every Polymarket
trade settles on Polygon, so wallets, positions and fills are public.

Consistency score (closed positions over the window, bucketed by the week they closed):
    weeks_pos   share of active weeks with positive realized P&L
    sharpe_w    mean / stdev of weekly realized P&L (higher = steadier)
    top5_share  share of the window's gross wins that came from the 5 biggest wins (lower = less luck-driven)
    win_rate    share of closed positions with positive realized P&L
    score       weeks_pos * min(sharpe_w, 3)/3 * (1 - top5_share); needs >= 8 active weeks and a profit
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DATA = "https://data-api.polymarket.com/v2"
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "trader" / "predict"


def api(path: str, **q) -> dict:
    url = f"{DATA}/{path}?{urllib.parse.urlencode({k: v for k, v in q.items() if v is not None})}"
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "curl/8", "Accept": "application/json"})
            return json.load(urllib.request.urlopen(req, timeout=30))
        except Exception:
            if i == 3:
                raise
            time.sleep(2 * (i + 1))
    return {}


def paged(path: str, max_rows: int, stop=None, **q) -> list[dict]:
    """Follow next_cursor until max_rows, no more pages, or stop(row) is true for a row."""
    rows, cursor = [], None
    while len(rows) < max_rows:
        d = api(path, cursor=cursor, **q)
        batch = d.get("data") or []
        for r in batch:
            if stop and stop(r):
                return rows
            rows.append(r)
        pg = d.get("pagination") or {}
        if not batch or not pg.get("has_more") or not pg.get("next_cursor"):
            break
        cursor = pg["next_cursor"]
    return rows


def leaders(period: str = "ALL", n: int = 10) -> list[dict]:
    return api("leaderboard", timePeriod=period, orderBy="PNL", limit=n)["data"]


def closed_since(user: str, since_ts: int, max_rows: int = 30000) -> list[dict]:
    return paged("positions", max_rows, stop=lambda r: r.get("last_event_at", 0) < since_ts,
                 user=user, status="CLOSED", sortBy="TIMESTAMP", limit=1000)


def open_positions(user: str, max_rows: int = 2000) -> list[dict]:
    return paged("positions", max_rows, user=user, status="OPEN", limit=1000)


def trades(user: str, limit: int = 50) -> list[dict]:
    return api("trades", user=user, limit=limit).get("data") or []


def consistency(user: str, days: int) -> dict:
    since = int(time.time()) - days * 86400
    rows = closed_since(user, since)
    weekly: dict[str, float] = {}
    pnls = []
    for r in rows:
        p = float(r.get("realized_pnl") or 0)
        pnls.append(p)
        wk = datetime.fromtimestamp(r["last_event_at"], timezone.utc).strftime("%G-W%V")
        weekly[wk] = weekly.get(wk, 0.0) + p
    w = list(weekly.values())
    total = sum(pnls)
    # equal-stake copy return: each closed position's realized P&L over its cost basis (avg price x shares)
    rets = []
    for r in rows:
        basis = float(r.get("avg_price") or 0) * float(r.get("total_size") or 0)
        if basis >= 50:  # ignore dust
            rets.append(max(-1.0, float(r.get("realized_pnl") or 0) / basis))
    wins = sorted((p for p in pnls if p > 0), reverse=True)
    gross = sum(wins)
    top5 = sum(wins[:5]) / gross if gross else 1.0
    sd = statistics.pstdev(w) if len(w) > 1 else 0.0
    sharpe = (statistics.mean(w) / sd) if sd else 0.0
    weeks_pos = sum(x > 0 for x in w) / len(w) if w else 0.0
    ok = len(w) >= 8 and total > 0
    score = weeks_pos * min(max(sharpe, 0), 3) / 3 * (1 - top5) if ok else 0.0
    return {"closed": len(rows), "weeks": len(w), "weeks_pos": round(weeks_pos, 3), "sharpe_w": round(sharpe, 2),
            "top5_share": round(top5, 3), "win_rate": round(sum(p > 0 for p in pnls) / len(pnls), 3) if pnls else 0.0,
            "pnl_window": round(total, 2), "worst_week": round(min(w), 2) if w else 0.0,
            "avg_bet": round(statistics.mean(float(r.get("total_cost_usdc") or 0) for r in rows), 2) if rows else 0.0,
            "copy_roi": round(statistics.mean(rets), 4) if rets else 0.0, "copy_n": len(rets),
            "score": round(score, 4)}


def cmd_consistency(a) -> None:
    out = []
    for r in leaders("ALL", a.top):
        c = consistency(r["user_id"], a.days)
        out.append({"rank": r["rank"], "name": r["user_name"], "user": r["user_id"], "pnl_all": r["pnl"], "volume_all": r["volume"], **c})
        print(f"#{r['rank']:>2} {r['user_name'][:24]:<24} closed {c['closed']:>6} weeks {c['weeks']:>3} "
              f"wk+ {c['weeks_pos']:.0%} sharpe {c['sharpe_w']:5.2f} top5 {c['top5_share']:.0%} win {c['win_rate']:.0%} "
              f"pnl ${c['pnl_window'] / 1e6:6.2f}M worst wk ${c['worst_week'] / 1e3:8.0f}k copyROI {c['copy_roi']:+.1%} (n={c['copy_n']})  score {c['score']:.3f}", flush=True)
    out.sort(key=lambda x: -x["score"])
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "whale_consistency.json").write_text(json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                                                            "days": a.days, "traders": out}, indent=1))
    best = out[0]
    print(f"\nMost consistent ({a.days}d): #{best['rank']} {best['name']} ({best['user']}) score {best['score']:.3f}")


def watch(top: int = 10, held_markets: dict[str, list[dict]] | None = None, per: int = 3, period: str = "MONTH") -> list[dict]:
    """Biggest open positions of the top traders, flagged when they are in a market we hold (and whether with us or against)."""
    held_markets = held_markets or {}
    rows = []
    for r in leaders(period, top):
        pos = [p for p in open_positions(r["user_id"]) if p.get("status") == "OPEN" and not p.get("redeemable")]
        pos.sort(key=lambda p: -float(p.get("current_value") or 0))
        pick = pos[:per] + [p for p in pos[per:] if p["condition_id"] in held_markets and float(p.get("current_value") or 0) >= 50]
        for p in pick:
            rows.append({"trader": r["user_name"][:28], "rank": r["rank"], "user": r["user_id"], "title": p["title"],
                         "outcome": p.get("outcome"), "avg_price": p.get("avg_price"), "price": p.get("current_price"),
                         "value": round(float(p.get("current_value") or 0), 2), "upnl": round(float(p.get("unrealized_pnl") or 0), 2),
                         "market": p["condition_id"], "ours": p["condition_id"] in held_markets, "period": period,
                         "vs_us": vs_us(p, held_markets.get(p["condition_id"], []))})
    return rows


def our_pm_markets() -> dict[str, list[dict]]:
    """conditionId -> our open Polymarket legs in both paper books ({id, side}); side "yes" = outcome index 0."""
    out: dict[str, list[dict]] = {}
    for f in ("paper_account.json", "copy_account.json"):
        path = OUT / f
        if path.exists():
            for p in json.loads(path.read_text()).get("positions", []):
                if p.get("venue") == "polymarket":
                    out.setdefault(p["market"], []).append({"id": p["id"], "side": p["side"]})
    return out


def vs_us(p: dict, legs: list[dict]) -> str:
    """'' if we don't hold the market, else e.g. 'with T0003' or 'against T0003'."""
    theirs = "yes" if int(p.get("outcome_index", 0)) == 0 else "no"
    return ", ".join(f"{'with' if l['side'] == theirs else 'against'} {l['id']}" for l in legs)


def cmd_watch(a) -> None:
    ours = our_pm_markets()
    rows = watch(a.top, ours, period=a.period)
    if a.json:
        print(json.dumps(rows))
        return
    for x in rows:
        flag = f"  <-- {x['vs_us']}" if x["ours"] else ""
        print(f"#{x['rank']:>2} {x['trader'][:20]:<20} ${x['value'] / 1e3:9.0f}k {str(x['outcome'])[:8]:<8} avg {x['avg_price']:.3f} "
              f"now {x['price']:.3f}  {x['title'][:60]}{flag}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("consistency")
    c.add_argument("--top", type=int, default=10)
    c.add_argument("--days", type=int, default=120)
    w = sub.add_parser("watch")
    w.add_argument("--top", type=int, default=10)
    w.add_argument("--json", action="store_true")
    w.add_argument("--period", default="MONTH", help="leaderboard window: DAY, WEEK, MONTH or ALL")
    a = ap.parse_args()
    {"consistency": cmd_consistency, "watch": cmd_watch}[a.cmd](a)


if __name__ == "__main__":
    main()
