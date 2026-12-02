"""Export the latest scan and the paper account as JSON files for the TruePath Prediction Markets dashboard.

    python truepath/predict/export_dashboard.py      # writes trader/predict/dashboard/*.json

Read-only: marks open positions at the live bid without changing the account (paper.py status settles).
Each file is {"rows": [...], "meta": [...]}; meta carries this script's code and the data time.
"""

from __future__ import annotations

import glob
import json
from datetime import datetime, timezone
from pathlib import Path

from paper import RULES, book, load, market_info

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "trader" / "predict" / "dashboard"
CODE = Path(__file__).read_text()
SPORT = ("vs.", "O/U", "Spread", "win on", "points", "rebounds", "assists", "goals", "Map ", "BO3")


def write(name: str, rows: list[dict], data_time: str, note: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    meta = [{"label": "Data as of (UTC)", "value": data_time}, {"label": "What", "value": note},
            {"label": "export_dashboard.py", "value": CODE, "type": "code", "lang": "python"}]
    (OUT / f"{name}.json").write_text(json.dumps({"rows": rows, "meta": meta}, default=str))


def main() -> None:
    snap_path = sorted(glob.glob(str(ROOT / "trader" / "predict" / "snapshots" / "*.json")))[-1]
    snap = json.loads(Path(snap_path).read_text())
    taken = snap["taken"]
    mk = [m for m in snap["markets"] if m.get("prob") is not None]

    # 1. Top 10 markets by 24h volume, per venue
    top = []
    for venue in sorted({m["venue"] for m in mk}):
        rows = sorted([m for m in mk if m["venue"] == venue], key=lambda m: m["volume_24h"], reverse=True)[:10]
        for i, m in enumerate(rows, 1):
            top.append({"key": f"{venue}|{m['id']}", "venue": venue, "rank": i, "market": m["title"], "yes_prob": m["prob"],
                        "bid": m["bid"], "ask": m["ask"], "change_24h": m["change_24h"], "volume_24h": round(m["volume_24h"], 2),
                        "closes": (m["close"] or "")[:10], "url": m["url"]})
    write("top_markets", top, taken, "Top 10 open markets by 24h volume on each venue. Volume units: USD (Polymarket), contracts (Kalshi), mana play money (Manifold).")

    # 2. Big movers: 24h change >= 10 points, still between 3% and 97%, 24h volume >= 5,000, no live sports
    movers = [m for m in mk if m["change_24h"] is not None and abs(m["change_24h"]) >= 0.10 and 0.03 <= m["prob"] <= 0.97
              and m["volume_24h"] >= 5000 and not any(s in (m["title"] or "") for s in SPORT)]
    movers = sorted(movers, key=lambda m: abs(m["change_24h"]), reverse=True)[:15]
    write("movers", [{"key": f"{m['venue']}|{m['id']}", "venue": m["venue"], "market": m["title"], "yes_prob": m["prob"],
                      "change_24h": m["change_24h"], "volume_24h": round(m["volume_24h"], 2), "url": m["url"]} for m in movers],
          taken, "Markets whose YES price moved 10+ points in 24h, still between 3% and 97%, 24h volume >= 5,000, live sports left out.")

    # 3-5. Paper account: positions marked at the live bid, pending proposals, closed trades
    acct = load()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    pos_rows, marked_value = [], 0.0
    for p in acct["positions"]:
        try:
            bids = book(market_info(p["venue"], p["market"]), p["side"])["bids"]
            bid = bids[0][0] if bids else 0.0
        except Exception:
            bid = None
        value = p["shares"] * (bid if bid is not None else p["entry_price"])
        marked_value += value
        pos_rows.append({"id": p["id"], "venue": p["venue"], "market": p["title"], "side": p["side"].upper(), "shares": p["shares"],
                         "entry": p["entry_price"], "bid": bid, "cost": p["cost"], "value": round(value, 2),
                         "unrealized": round(value - p["cost"], 2), "opened": p["opened"][:10]})
    write("positions", pos_rows, now, "Open paper positions, valued at the live best bid when exported.")

    pend = [p for p in acct["proposals"] if p["status"] == "pending"]
    write("proposals", [{"id": p["id"], "venue": p["venue"], "market": p["title"], "side": p["side"].upper(), "price": p["quote_avg"],
                         "limit": p["limit"], "max_loss": p["max_loss"], "pays_if_right": p["payout_if_right"],
                         "profit_if_right": round(p["payout_if_right"] - (p["usd"] if p.get("basket") else p["max_loss"]), 2),
                         "reason": p["reason"] + (f" If that fails, up to ${p['at_risk_if_assumption_fails']:.2f} is at risk." if p.get("basket") else ""),
                         "proposed": p["created"][:10]} for p in pend], now, "Paper trades waiting for approval; nothing fills without an OK.")

    write("closed", [{"id": c["id"], "venue": c["venue"], "market": c["title"], "side": c["side"].upper(), "entry": c["entry_price"],
                      "exit": c["exit_price"], "pnl": c["pnl"], "how": c["exit_reason"], "closed": c["closed"][:10]} for c in acct["closed"]],
          now, "Closed paper trades.")

    realized = round(sum(c["pnl"] for c in acct["closed"]), 2)
    equity = round(acct["cash"] + marked_value, 2)
    write("account", [{"cash": round(acct["cash"], 2), "equity": equity, "start": RULES["start_cash"],
                       "total_pnl": round(equity - RULES["start_cash"], 2), "realized_pnl": realized,
                       "open_positions": len(acct["positions"]), "pending": len(pend), "closed_trades": len(acct["closed"]),
                       "scan_time": taken}], now, "Paper account summary: cash plus open positions at the live bid.")
    print(f"wrote {OUT} (scan {taken}, {len(top)} top, {len(movers)} movers, {len(pos_rows)} positions, {len(pend)} pending)")


if __name__ == "__main__":
    main()
