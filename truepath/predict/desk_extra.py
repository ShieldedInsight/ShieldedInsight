"""Risk Desk page data for the Copy trader and Whale watch sections (read-only; trades nothing).

    python truepath/predict/desk_extra.py          # JSON: copy_summary, new copylog rows, whale rows (slots w00..w39)
    python truepath/predict/desk_extra.py --mark   # after the page was written: remember the copylog rows as posted

Page paths: data/desk/copy/now (one doc), data/desk/copylog/<id> (new docs only), data/desk/whales/w00..w39
(fixed slots; unused slots are written as {"slot": "wNN", "title": ""} so stale rows disappear).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import copytrade
import whales

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "trader" / "predict" / "copy_synced.json"
SLOTS = 40


def copylog(b: dict) -> list[dict]:
    rows = []
    for x in b["log"]:
        if x["kind"] in ("copied", "closed") and x.get("ref"):
            rows.append({"id": f"{x['kind']}-{x['ref']}", "at": x["at"], "kind": x["kind"], "ref": x["ref"], "text": x["text"],
                         "cost": x.get("cost"), "pnl": x.get("pnl")})
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mark", action="store_true")
    a = ap.parse_args()
    synced = set(json.loads(STATE.read_text())) if STATE.exists() else set()
    out: dict = {}
    if copytrade.BOOK.exists():
        b = copytrade.load()
        out["copy_summary"] = b.get("last_summary") or copytrade.summary(b, {})
        out["copylog"] = [r for r in copylog(b) if r["id"] not in synced]
        if a.mark:
            STATE.write_text(json.dumps(sorted(synced | {r["id"] for r in copylog(b)})))
            return
    rows = sorted(whales.watch(10, whales.our_pm_markets(), period="MONTH"), key=lambda r: not r["ours"])[:SLOTS]
    keep = ("rank", "trader", "title", "outcome", "avg_price", "price", "value", "upnl", "vs_us")
    out["whales"] = [{"slot": f"w{i:02d}", **({k: r[k] for k in keep} if i < len(rows) else {"title": ""})} for i, (r) in
                     enumerate(rows + [None] * (SLOTS - len(rows)))]
    print(json.dumps(out))


if __name__ == "__main__":
    main()
