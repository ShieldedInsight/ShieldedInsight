"""Find the same question on Polymarket and Kalshi automatically (non-sports), and price the cross-venue gap.

    python truepath/predict/pair_finder.py              # write trader/predict/pair_candidates.json
    python truepath/predict/pair_finder.py --propose    # also file paper proposals for candidates with a gap (UNVERIFIED)

Both sides: open, non-sports markets closing within --days (120). A candidate pair needs every number in
the two questions equal (thresholds, dates, dollar amounts), closing dates within 3 days, and near-identical wording: word overlap
(Jaccard, after common synonyms such as Federal Reserve -> fed, hike -> increase) >= --min-sim (0.85). Questions
worded with different numbers for the same thing (Polymarket "50+ bps" vs Kalshi ">25bps") are not
matched: those go in pairs.json by hand. Distinctive words (rare across all questions, such as names)
must be identical on both sides, and so must direction words (increase/decrease, above/below, before/after). Sports are skipped: stats and timing rules differ too much.

An automatic match is only a guess that two questions are the same. Proposals from it are marked
verified=false, and the risk team never auto-approves them: the user reads both venues' rules first,
and a confirmed pair is added to trader/predict/pairs.json (where edges.py trusts it).
"""

from __future__ import annotations

import argparse
import json
import re
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from edges import kalshi_fee, pm_fee, propose
from scanner import GAMMA, KALSHI, f, get

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "trader" / "predict" / "pair_candidates.json"
PAIRS = ROOT / "trader" / "predict" / "pairs.json"
STOP = set("will the a an be of in on by to for at or and is are with from this that than end its it as during "
           "who what which when how does do between any their his her".split())
SPORTY = re.compile(r"\b(vs\.?|o/u|spread|points|rebounds|assists|goals|touchdowns?|yards|innings?|quarter|1q|2q|3q|4q|half|map \d|bo\d|"
                    r"nba|nfl|nhl|mlb|ncaa|ufc|premier league|champions league|grand prix|wins? the match|double double)\b", re.I)


def numbers(text: str) -> frozenset:
    """Numbers with their qualifier: '25' (exact), '25+' / '>25' / 'above 25' (more than) are different."""
    t = text.lower().replace(",", "")
    out = set()
    for m in re.finditer(r"(>|=>|>=|over |above |more than |at least |<|under |below |less than )?\$?(\d+(?:\.\d+)?)\s*(k|m|bn|b|%|bps)?(\+|\s*or more|\s*or above)?", t):
        pre, v, unit, post = m.group(1), float(m.group(2)), m.group(3), m.group(4)
        v *= {"k": 1e3, "m": 1e6, "b": 1e9, "bn": 1e9}.get(unit, 1)
        q = "gt" if (post or (pre and pre.strip() in (">", "=>", ">=", "over", "above", "more than", "at least"))) else \
            "lt" if (pre and pre.strip() in ("<", "under", "below", "less than")) else ""
        out.add((round(v, 4), q))
    return frozenset(out)


POLARITY = {"increase", "decrease", "above", "below", "over", "under", "more", "less", "before", "after", "out", "win",
            "lose", "yes", "no", "not", "remain", "change", "higher", "lower", "rise", "fall"}


SYN = [(r"\bfederal reserve\b|\bthe fomc\b|\bfomc\b", "fed"), (r"\bhikes?\b|\braises?\b", "increase"),
       (r"\bcuts?\b|\blowers?\b", "decrease"), (r"\bbtc\b", "bitcoin"), (r"\beth\b", "ethereum"),
       (r"\bsecretary of state\b", "secstate"), (r"\bpresident\b", "president")]


def words(text: str) -> set:
    t = text.lower()
    for pat, rep in SYN:
        t = re.sub(pat, rep, t)
    return {w for w in re.findall(r"[a-z]+", t) if w not in STOP and len(w) > 1}


def day(iso: str | None):
    try:
        return datetime.fromisoformat((iso or "").replace("Z", "+00:00")).date()
    except ValueError:
        return None


def polymarket_markets(n_events: int, days: int = 60) -> list[dict]:
    out = []
    for offset in range(0, n_events, 100):
        page = get(f"{GAMMA}/events", {"limit": 100, "offset": offset, "active": "true", "closed": "false",
                                       "order": "volume24hr", "ascending": "false"})
        if not page:
            break
        for e in page:
            for m in e.get("markets") or []:
                q = m.get("question") or ""
                if m.get("closed") or not m.get("active", True) or SPORTY.search(q) or SPORTY.search(e.get("title") or ""):
                    continue
                c = day(m.get("endDate"))
                if not c or (c - datetime.now(timezone.utc).date()).days > days:
                    continue
                bid, ask = f(m.get("bestBid")), f(m.get("bestAsk"))
                if bid is None or ask is None:
                    continue
                out.append({"id": m["conditionId"], "title": q, "close": day(m.get("endDate")), "bid": bid, "ask": ask, "raw": m})
    return out


SPORT_TICKERS = ("KXNBA", "KXWNBA", "KXNFL", "KXNHL", "KXMLB", "KXNCAA", "KXUFC", "KXEPL", "KXUCL", "KXLALIGA", "KXSERIEA",
                 "KXBUNDES", "KXLIGUE", "KXMLS", "KXATP", "KXWTA", "KXPGA", "KXF1", "KXNASCAR", "KXCS2", "KXLOL", "KXVAL", "KXDOTA",
                 "KXBOX", "KXCFB", "KXCBB", "KXSOCCER", "KXTENNIS", "KXGOLF", "KXMVE", "KXDPW", "KXITF", "KXLPGA", "KXDARTS",
                 "KXCRICKET", "KXRUGBY", "KXNBL", "KXKBL", "KXEURO", "KXCHESS")


def kalshi_markets(pages: int, days: int = 60, chunk: int = 30) -> list[dict]:
    """Open single (non-parlay) markets closing within `days`, sports left out. Fetched in 30-day slices:
    one wide window comes back cut short."""
    out, seen = [], set()
    now = int(time.time())
    for lo in range(0, days, chunk):
        cursor = None
        for _ in range(pages):
            params = {"status": "open", "limit": 1000, "mve_filter": "exclude",
                      "min_close_ts": now + lo * 86400, "max_close_ts": now + min(days, lo + chunk) * 86400}
            if cursor:
                params["cursor"] = cursor
            page = get(f"{KALSHI}/markets", params, tries=8)
            for m in page.get("markets", []):
                title = " ".join(x for x in [m.get("title"), m.get("yes_sub_title")] if x)
                if m["ticker"] in seen or m["ticker"].startswith(SPORT_TICKERS) or SPORTY.search(title):
                    continue
                seen.add(m["ticker"])
                bid, ask = f(m.get("yes_bid_dollars")), f(m.get("yes_ask_dollars"))
                if not bid or not ask:
                    continue
                out.append({"id": m["ticker"], "title": title, "close": day(m.get("close_time")), "bid": bid, "ask": ask})
            cursor = page.get("cursor")
            if not cursor:
                break
            time.sleep(1.0)
    return out


def match(pm: list[dict], ka: list[dict], min_sim: float) -> list[dict]:
    if PAIRS.exists():
        _rej = tuple(json.loads(PAIRS.read_text()).get("rejected_series", {}))
        ka = [k for k in ka if not k["id"].startswith(_rej)] if _rej else ka
    index = defaultdict(list)
    df = defaultdict(int)                          # how many questions (both venues) use each word
    for x in pm + ka:
        for w in words(x["title"]):
            df[w] += 1
    rare = lambda ws: {w for w in ws if df[w] <= 25}   # distinctive words, e.g. names
    for i, k in enumerate(ka):
        k["w"], k["n"] = words(k["title"]), numbers(k["title"])
        for w in k["w"]:
            index[w].append(i)
    known, rejected = set(), ()
    if PAIRS.exists():
        pj = json.loads(PAIRS.read_text())
        known = {(p["polymarket"], p["kalshi"]) for p in pj.get("pairs", [])}
        rejected = tuple(pj.get("rejected_series", {}))      # Kalshi series whose rules differ: never matched
    found = []
    for p in pm:
        pw, pn = words(p["title"]), numbers(p["title"])
        if len(pw) < 3:
            continue
        hits = defaultdict(int)
        for w in pw:
            if len(index[w]) < 400:            # ignore very common words when looking up
                for i in index[w]:
                    hits[i] += 1
        for i, h in hits.items():
            k = ka[i]
            if h < 2 or k["n"] != pn or not p["close"] or not k["close"] or abs((p["close"] - k["close"]).days) > 3:
                continue
            sim = len(pw & k["w"]) / len(pw | k["w"])
            if sim < min_sim or rare(pw) != rare(k["w"]) or (pw & POLARITY) != (k["w"] & POLARITY):
                continue
            opts = [("yes", "polymarket", p["ask"] + pm_fee(p["ask"], p["raw"]), "no", "kalshi", (1 - k["bid"]) + kalshi_fee(1 - k["bid"])),
                    ("yes", "kalshi", k["ask"] + kalshi_fee(k["ask"]), "no", "polymarket", (1 - p["bid"]) + pm_fee(1 - p["bid"], p["raw"]))]
            best = min(opts, key=lambda o: o[2] + o[5])
            found.append({"polymarket": p["id"], "kalshi": k["id"], "pm_title": p["title"], "kalshi_title": k["title"],
                          "pm_close": str(p["close"]), "kalshi_close": str(k["close"]), "similarity": round(sim, 3),
                          "known_pair": (p["id"], k["id"]) in known, "pm_yes_bid_ask": [p["bid"], p["ask"]],
                          "kalshi_yes_bid_ask": [k["bid"], k["ask"]],
                          "best": f"{best[0]}@{best[1]}+{best[3]}@{best[4]}", "cost_per_set": round(best[2] + best[5], 4),
                          "gap_per_set": round(1 - best[2] - best[5], 4),
                          "legs": [{"venue": best[1], "side": best[0], "price": round(best[2], 4)},
                                   {"venue": best[4], "side": best[3], "price": round(best[5], 4)}]})
    found.sort(key=lambda c: (-c["gap_per_set"], -c["similarity"]))
    return found


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--min-sim", type=float, default=0.85, help="word overlap needed; the questions must read almost the same")
    ap.add_argument("--min-edge", type=float, default=0.005)
    ap.add_argument("--pm-events", type=int, default=500)
    ap.add_argument("--kalshi-pages", type=int, default=15)
    ap.add_argument("--days", type=int, default=120, help="only questions closing within this many days")
    ap.add_argument("--propose", action="store_true")
    ap.add_argument("--budget", type=float, default=100.0)
    a = ap.parse_args()
    pm, ka = polymarket_markets(a.pm_events, a.days), kalshi_markets(a.kalshi_pages, a.days)
    cands = match(pm, ka, a.min_sim)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    OUT.write_text(json.dumps({"checked": stamp, "polymarket_markets": len(pm), "kalshi_markets": len(ka), "candidates": cands}, indent=2))
    gaps = [c for c in cands if c["gap_per_set"] >= a.min_edge and not c["known_pair"]]
    print(f"{stamp}: {len(pm)} Polymarket and {len(ka)} Kalshi non-sports markets; {len(cands)} candidate pair(s); "
          f"{len(gaps)} new with a gap >= {a.min_edge:.3f} per set")
    for c in cands[:15]:
        print(f"  sim {c['similarity']:.2f} gap {c['gap_per_set']:+.4f} {'(known)' if c['known_pair'] else '':8} PM: {c['pm_title'][:55]} | K: {c['kalshi_title'][:55]}")
    if a.propose:
        for c in gaps:
            mk = {"polymarket": c["polymarket"], "kalshi": c["kalshi"]}
            edge = {"edge": "cross_venue", "kind": c["best"], "event": f"AUTO-MATCHED: {c['pm_title'][:80]}", "verified": False, "source": "pair_finder.py",
                    "profit_per_set": c["gap_per_set"], "cost_per_set": c["cost_per_set"], "payout_per_set": 1,
                    "assumption": f"UNVERIFIED automatic match (similarity {c['similarity']:.2f}): Polymarket '{c['pm_title']}' and "
                                  f"Kalshi '{c['kalshi_title']}' settle the same way. Read both rulebooks before approving.",
                    "legs": [{**l, "market": mk[l["venue"]], "label": c["pm_title"]} for l in c["legs"]]}
            print("    " + propose(edge, a.budget).replace("\n", "\n    "))


if __name__ == "__main__":
    main()
