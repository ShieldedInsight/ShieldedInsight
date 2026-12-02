"""Work out what the TruePath Risk Desk page should show: new alerts and the current summary.

    python truepath/predict/desk_sync.py            # new alerts since the last sync + summary, as JSON on stdout
    python truepath/predict/desk_sync.py --all      # every alert (backfill)
    python truepath/predict/desk_sync.py --mark     # after the page was written: remember these alerts as synced

Alerts come from the paper account (the source of truth) and the risk team's log:
    approved   a proposal that filled: "Risk team" if risk_log.jsonl approved it, else "You"
    held       the risk team held a proposal (first hold, or when its failing checks change)
    closed     a position closed at the bid or settled at resolution, with its realized P&L
    missed     an approval that found the price past its limit, or a withdrawn/blocked proposal
The summary marks open positions at the live bid (read-only) and adds the risk team's worst case
and expectancy. Synced alert ids are kept in trader/predict/desk_synced.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import risk_agent
from paper import book, load, market_info

ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / "trader" / "predict" / "risk_log.jsonl"
STATE = ROOT / "trader" / "predict" / "desk_synced.json"


def short(t: str, n: int = 110) -> str:
    return t if len(t) <= n else t[: n - 1] + "…"


def alerts(acct: dict) -> list[dict]:
    log = [json.loads(x) for x in LOG.read_text().splitlines()] if LOG.exists() else []
    by_risk = {d["id"] for d in log if d.get("action") == "approved"}
    pos_by_id = {p["id"]: p for p in acct["positions"] + acct["closed"]}
    out = []
    for p in acct["proposals"]:
        title = short(p["title"])
        cost = p["usd"] if p.get("basket") else p["max_loss"]
        if p["status"] == "filled":
            ids = p["filled"] if isinstance(p["filled"], list) else [p["filled"]]
            opened = min(pos_by_id[i]["opened"] for i in ids if i in pos_by_id) if any(i in pos_by_id for i in ids) else p["created"]
            who = "Risk team" if p["id"] in by_risk else "You"
            out.append({"id": f"approved-{p['id']}", "at": opened, "kind": "approved", "ref": p["id"], "who": who,
                        "title": title, "cost": round(cost, 2), "profit_if_right": round(p["payout_if_right"] - cost, 2), "pnl": None,
                        "text": f"{who} approved {p['id']}: {len(ids)} leg(s) {', '.join(ids)}, cost ${cost:,.2f}, "
                                f"pays ${p['payout_if_right']:,.2f} if right (+${p['payout_if_right'] - cost:,.2f})."})
        elif p["status"] in ("missed", "blocked", "withdrawn"):
            out.append({"id": f"{p['status']}-{p['id']}", "at": p.get("closed_at") or p["created"], "kind": "missed", "ref": p["id"],
                        "who": "System", "title": title, "cost": round(cost, 2), "profit_if_right": None, "pnl": None,
                        "text": f"{p['id']} {p['status']}: {p.get('note', '')}"})
    for d in log:
        if d.get("action") == "held":
            failing = d.get("failing") or [k for k, v in d.get("checks", {}).items() if not v.get("ok")]
            why = "; ".join(d["checks"][k]["why"] for k in failing if k in d.get("checks", {}))
            prop = next((p for p in acct["proposals"] if p["id"] == d["id"]), {})
            out.append({"id": f"held-{d['id']}-{'.'.join(failing) or 'x'}", "at": d["at"], "kind": "held", "ref": d["id"], "who": "Risk team",
                        "title": short(prop.get("title", d["id"])), "cost": None, "profit_if_right": None, "pnl": None,
                        "text": f"Risk team held {d['id']} for you: {why}"})
    for c in acct["closed"]:
        settled = c["exit_reason"].startswith("resolved")
        out.append({"id": f"closed-{c['id']}", "at": c["closed"], "kind": "closed", "ref": c["id"], "who": "Market" if settled else "You",
                    "title": short(c["title"]), "cost": c["cost"], "profit_if_right": None, "pnl": c["pnl"],
                    "text": f"{c['id']} {c['side'].upper()} {'settled, ' + c['exit_reason'] if settled else 'closed at the bid'}: "
                            f"realized {'+' if c['pnl'] >= 0 else '−'}${abs(c['pnl']):,.2f}."})
    return sorted(out, key=lambda a: a["at"])


def summary(acct: dict, al: list[dict]) -> dict:
    value = 0.0
    for p in acct["positions"]:
        try:
            bids = book(market_info(p["venue"], p["market"]), p["side"])["bids"]
            value += p["shares"] * (bids[0][0] if bids else 0.0)
        except Exception:
            value += p["shares"] * p["entry_price"]
    legs = risk_agent.legs_of(acct)
    worst, _ = risk_agent.worst_case(legs)
    ev = risk_agent.expectancy(legs)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    equity = round(acct["cash"] + value, 2)
    return {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "cash": round(acct["cash"], 2), "equity": equity,
            "total_pnl": round(equity - acct["rules"]["start_cash"] if "start_cash" in acct.get("rules", {}) else equity - 1000.0, 2),
            "realized_pnl": round(sum(c["pnl"] for c in acct["closed"]), 2),
            "realized_today": round(sum(c["pnl"] for c in acct["closed"] if c["closed"].startswith(today)), 2),
            "approved_today": sum(1 for a in al if a["kind"] == "approved" and a["at"].startswith(today)),
            "open_positions": len(acct["positions"]), "pending": sum(1 for p in acct["proposals"] if p["status"] == "pending"),
            "worst_case": worst, "expectancy": ev}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--mark", action="store_true")
    a = ap.parse_args()
    acct = load()
    al = alerts(acct)
    synced = set(json.loads(STATE.read_text())["ids"]) if STATE.exists() else set()
    if a.mark:
        STATE.write_text(json.dumps({"ids": sorted(synced | {x["id"] for x in al})}, indent=0))
        print(f"marked {len(al)} alerts as synced")
        return
    new = al if a.all else [x for x in al if x["id"] not in synced]
    json.dump({"summary": summary(acct, al), "new_alerts": new}, sys.stdout, indent=1)


if __name__ == "__main__":
    main()
