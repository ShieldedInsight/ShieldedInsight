"""TruePath prediction-market scanner: read-only public data from Polymarket, Kalshi and Manifold.

    python truepath/predict/scanner.py                       # all venues, report + snapshot
    python truepath/predict/scanner.py --venues polymarket --min-volume 50000
    python truepath/predict/scanner.py --search "fed rate"   # only markets whose title matches

What it does (no keys, no wallet, no orders; public GET requests only):
  1. Pulls open markets from each venue and normalizes them (title, YES probability, bid/ask,
     24h change, 24h volume, liquidity, close time, link).
  2. Scans for:  top markets by 24h volume
                 big movers   |24h change| >= --move (default 10 points) with real volume
                 price-sum gaps  binary YES + NO prices off $1.00 by >= 3 cents (usually spread, not free money)
                 wide spreads    ask - bid >= 5 cents on active markets (costly to trade)
  3. Writes trader/predict/report.md and a timestamped JSON snapshot in trader/predict/snapshots/.

Manifold is play money (mana): use it to practise. Polymarket and Kalshi are real money with
different rules and eligibility by country; check before trading. This tool never trades.
"""

from __future__ import annotations

import argparse
import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "trader" / "predict"
UA = {"User-Agent": "Mozilla/5.0 (TruePath scanner; read-only)", "Accept": "application/json",
      "Accept-Encoding": "gzip"}   # Polymarket requires gzip for pages over 50

GAMMA = "https://gamma-api.polymarket.com"
KALSHI = "https://external-api.kalshi.com/trade-api/v2"
MANIFOLD = "https://api.manifold.markets/v0"


def get(url: str, params: dict | None = None, tries: int = 5):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                body = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                return json.loads(body)
        except urllib.error.HTTPError as e:
            if i == tries - 1 or e.code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(5 * (i + 1) if e.code == 429 else 2 * (i + 1))   # back off on rate limits
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))


def f(x) -> float | None:
    try:
        return None if x is None or x == "" else float(x)
    except (TypeError, ValueError):
        return None


# ══════════════════════════════════════════════════════════════════════════════
# VENUES  ->  list of normalized rows
# ══════════════════════════════════════════════════════════════════════════════

def polymarket(n_events: int = 300) -> list[dict]:
    rows = []
    for offset in range(0, n_events, 100):
        events = get(f"{GAMMA}/events", {"limit": 100, "offset": offset, "active": "true", "closed": "false",
                                         "order": "volume24hr", "ascending": "false"})
        if not events:
            break
        for e in events:
            for m in e.get("markets") or []:
                if m.get("closed") or not m.get("active", True):
                    continue
                try:
                    labels = json.loads(m.get("outcomes") or "[]")
                    prices = [float(p) for p in json.loads(m.get("outcomePrices") or "[]")]
                except (ValueError, TypeError):
                    continue
                if len(labels) != 2 or len(prices) != 2:
                    continue
                bid, ask = f(m.get("bestBid")), f(m.get("bestAsk"))
                rows.append({
                    "venue": "Polymarket", "id": m.get("conditionId") or m.get("id"),
                    "title": m.get("question") or e.get("title"), "event": e.get("title"),
                    "prob": prices[0], "yes_no_sum": round(prices[0] + prices[1], 4),
                    "bid": bid, "ask": ask, "change_24h": f(m.get("oneDayPriceChange")),
                    "volume_24h": f(m.get("volume24hr")) or 0.0, "liquidity": f(m.get("liquidityNum") or m.get("liquidity")),
                    "close": m.get("endDate"), "url": f"https://polymarket.com/event/{e.get('slug')}",
                })
    return rows


def kalshi(max_pages: int = 10) -> list[dict]:
    rows, cursor = [], None
    for _ in range(max_pages):
        params = {"status": "open", "limit": 1000, "mve_filter": "exclude"}
        if cursor:
            params["cursor"] = cursor
        page = get(f"{KALSHI}/markets", params)
        for m in page.get("markets", []):
            bid, ask = f(m.get("yes_bid_dollars")), f(m.get("yes_ask_dollars"))
            last, prev = f(m.get("last_price_dollars")), f(m.get("previous_price_dollars"))
            mid = (bid + ask) / 2 if bid and ask else last
            rows.append({
                "venue": "Kalshi", "id": m.get("ticker"), "title": " ".join(x for x in [m.get("title"), m.get("yes_sub_title")] if x),
                "event": m.get("event_ticker"), "prob": mid, "yes_no_sum": None, "bid": bid, "ask": ask,
                "change_24h": (last - prev) if last and prev else None,
                "volume_24h": f(m.get("volume_24h_fp")) or 0.0, "liquidity": f(m.get("open_interest_fp")),
                "close": m.get("close_time"), "url": f"https://kalshi.com/markets/{(m.get('event_ticker') or '').lower()}",
            })
        cursor = page.get("cursor")
        if not cursor:
            break
        time.sleep(1.0)   # stay well under Kalshi's public rate limit
    return rows


def manifold(limit: int = 500) -> list[dict]:
    rows = []
    for m in get(f"{MANIFOLD}/search-markets", {"term": "", "limit": limit, "sort": "24-hour-vol", "filter": "open"}):
        if m.get("outcomeType") != "BINARY":
            continue
        rows.append({
            "venue": "Manifold (play money)", "id": m.get("id"), "title": m.get("question"), "event": None,
            "prob": f(m.get("probability")), "yes_no_sum": None, "bid": None, "ask": None, "change_24h": None,
            "volume_24h": f(m.get("volume24Hours")) or 0.0, "liquidity": f(m.get("totalLiquidity")),
            "close": datetime.fromtimestamp(m["closeTime"] / 1000, timezone.utc).isoformat() if m.get("closeTime") else None,
            "url": m.get("url"),
        })
    return rows


VENUES = {"polymarket": polymarket, "kalshi": kalshi, "manifold": manifold}


# ══════════════════════════════════════════════════════════════════════════════
# SCANS
# ══════════════════════════════════════════════════════════════════════════════

def scans(rows: list[dict], min_volume: float, move: float) -> dict:
    live = [r for r in rows if r["prob"] is not None]
    active = [r for r in live if r["volume_24h"] >= min_volume]
    venues = sorted({r["venue"] for r in live})
    return {
        "top_volume": {v: sorted([r for r in live if r["venue"] == v], key=lambda r: r["volume_24h"], reverse=True)[:10] for v in venues},
        # skip markets that are effectively decided (a finished game snapping to 0% / 100% is not a tradeable move)
        "big_movers": sorted([r for r in active if r["change_24h"] is not None and abs(r["change_24h"]) >= move
                              and 0.03 <= r["prob"] <= 0.97],
                             key=lambda r: abs(r["change_24h"]), reverse=True)[:25],
        "price_sum_gaps": sorted([r for r in active if r["yes_no_sum"] is not None and abs(r["yes_no_sum"] - 1) >= 0.03],
                                 key=lambda r: abs(r["yes_no_sum"] - 1), reverse=True)[:25],
        "wide_spreads": sorted([r for r in active if r["bid"] is not None and r["ask"] and r["ask"] - r["bid"] >= 0.05],
                               key=lambda r: r["ask"] - r["bid"], reverse=True)[:25],
    }


# ══════════════════════════════════════════════════════════════════════════════
# REPORT
# ══════════════════════════════════════════════════════════════════════════════

def pct(x):
    return "—" if x is None else f"{100 * x:.1f}%"


def money(x):
    return "—" if x is None else f"{x:,.0f}"


def table(rows: list[dict], extra: str | None = None) -> str:
    if not rows:
        return "None right now.\n"
    head = "| Venue | Market | YES | Bid / Ask | 24h change | 24h volume | Closes |" + (f" {extra} |" if extra else "")
    out = [head, "|" + "---|" * (7 + bool(extra))]
    for r in rows:
        title = (r["title"] or "").replace("|", "/")[:90]
        ba = f"{pct(r['bid'])} / {pct(r['ask'])}" if r["bid"] is not None else "—"
        chg = "—" if r["change_24h"] is None else f"{100 * r['change_24h']:+.1f} pts"
        line = f"| {r['venue']} | [{title}]({r['url']}) | {pct(r['prob'])} | {ba} | {chg} | {money(r['volume_24h'])} | {(r['close'] or '')[:10]} |"
        if extra == "YES + NO" and r["yes_no_sum"] is not None:
            line += f" {r['yes_no_sum']:.3f} |"
        elif extra == "Spread":
            line += f" {100 * (r['ask'] - r['bid']):.1f} cents |"
        out.append(line)
    return "\n".join(out) + "\n"


def report(found: dict, counts: dict, args, stamp: str) -> str:
    return "\n".join([
        f"# Prediction-market scan, {stamp} UTC",
        "",
        "Read-only public data. Volumes are in each venue's units: USD for Polymarket, contracts for Kalshi, mana for Manifold (play money).",
        f"Markets scanned: " + ", ".join(f"{k} {v:,}" for k, v in counts.items())
        + f". Activity filter: 24h volume ≥ {args.min_volume:,.0f}" + (f", search \"{args.search}\"" if args.search else "") + ".",
        "",
        "## Top 10 by 24h volume, per venue", "",
        *[f"### {v}\n\n{table(rs)}" for v, rs in found["top_volume"].items()],
        f"## Big movers (24h change ≥ {100 * args.move:.0f} points)", "",
        "Markets still between 3% and 97%. A big move usually means news: find out what changed before acting on it.", "",
        table(found["big_movers"]),
        "## YES + NO prices off $1.00 by 3 cents or more (Polymarket binaries)", "",
        "Usually the bid/ask spread or stale prices, not free money. Fees and slippage eat small gaps.", "",
        table(found["price_sum_gaps"], "YES + NO"),
        "## Wide spreads (ask − bid ≥ 5 cents)", "",
        "Crossing a wide spread costs the spread up front. Use limit orders, or skip these.", "",
        table(found["wide_spreads"], "Spread"),
    ])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--venues", nargs="+", choices=list(VENUES), default=list(VENUES))
    ap.add_argument("--min-volume", type=float, default=5_000, help="24h volume needed for the mover / gap / spread scans")
    ap.add_argument("--move", type=float, default=0.10, help="24h probability change that counts as a big move (0.10 = 10 points)")
    ap.add_argument("--search", help="keep only markets whose title contains this text")
    a = ap.parse_args()

    rows, counts = [], {}
    for v in a.venues:
        try:
            got = VENUES[v]()
        except Exception as e:
            print(f"{v}: failed ({e})")
            got = []
        counts[v] = len(got)
        rows += got
    if a.search:
        s = a.search.lower()
        rows = [r for r in rows if s in (r["title"] or "").lower() or s in (r["event"] or "").lower()]

    found = scans(rows, a.min_volume, a.move)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    snap = OUT / "snapshots" / f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json"
    snap.parent.mkdir(parents=True, exist_ok=True)
    snap.write_text(json.dumps({"taken": stamp, "counts": counts, "markets": rows}, default=str))
    (OUT / "report.md").write_text(report(found, counts, a, stamp))
    print(f"scanned {counts}; movers {len(found['big_movers'])}, price-sum gaps {len(found['price_sum_gaps'])}, "
          f"wide spreads {len(found['wide_spreads'])} -> {OUT / 'report.md'}")


if __name__ == "__main__":
    main()
