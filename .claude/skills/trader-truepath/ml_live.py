"""Live twin of the v1.9 ML filter (TruePath_ML_v1.9.pine): the same 20 features at 10:00 ET and the same logistic
model (research/ml_orb.py, fit on NQ 2010-2026), computed from Yahoo 5-minute NQ=F bars and ^VIX / ^VIX3M daily
closes. Used by forward.py for the MNQ-ML shadow.

  score(bars5m, vix_daily, vix3m_daily, day) -> (p, features) or (None, reason)
"""
import bisect
import datetime as dt
import math
import statistics

INTERCEPT, THRESHOLD = -0.22139, 0.42860
# (feature, mean, std, weight) — order and values from research/ml_orb_output.txt
COEF = [
    ("or_atr", 0.49124, 0.21534, 0.11636), ("or_med", 1.12863, 0.50770, 0.00889), ("on_rng", 0.68575, 0.36884, 0.02097),
    ("pd_rng", 1.02108, 0.43019, -0.08177), ("atr_reg", 1.07075, 0.33956, -0.03327), ("vix", 18.16120, 6.71172, 0.07523),
    ("vix_ts", 0.89356, 0.07423, 0.01966), ("dow", 2.00922, 1.39876, 0.05871), ("tom", 0.23805, 0.42589, -0.04021),
    ("body_s", 0.51209, 0.25429, 0.15800), ("pos_s", 0.29401, 0.16210, -0.08132), ("m30_s", 0.25356, 0.20905, -0.04984),
    ("gap_s", 0.00351, 0.52687, 0.04521), ("on_mv_s", -0.00508, 0.45942, 0.01646), ("flow_s", -0.00190, 0.12556, 0.08433),
    ("pd_mv_s", -0.00343, 0.67178, -0.06396), ("d5_s", 0.04493, 1.81069, -0.06508), ("sma20_s", 0.04197, 2.08709, 0.12044),
    ("vix_ch_s", 0.00312, 0.17775, -0.08429), ("side", 0.08811, 0.99611, 0.11416),
]


def _m(t):
    return t.hour * 60 + t.minute


def sessions(bars):
    """CME sessions (18:00 start) from 5-minute bars [(datetime NY, o, h, l, c, v)] -> {date: stats}."""
    S = {}
    for b in bars:
        sd = (b[0] + dt.timedelta(hours=6)).date()
        S.setdefault(sd, []).append(b)
    out = {}
    for sd, bs in sorted(S.items()):
        if sd.weekday() >= 5:
            continue
        rth = [b for b in bs if 9 * 60 + 30 <= _m(b[0]) < 16 * 60]
        orb = [b for b in bs if 9 * 60 <= _m(b[0]) < 10 * 60]
        on = [b for b in bs if _m(b[0]) >= 18 * 60 or _m(b[0]) < 9 * 60]
        aft = [b for b in bs if 10 * 60 <= _m(b[0]) < 15 * 60 + 55]
        st = dict(rth=rth, orb=orb, on=on)
        st["full"] = len(rth) >= 75 and len(orb) >= 10 and len(aft) >= 60 and len(on) >= 100 and _m(rth[-1][0]) >= 15 * 60 + 50
        if rth:
            st.update(o=rth[0][1], h=max(b[2] for b in rth), l=min(b[3] for b in rth), c=rth[-1][4])
        if orb:
            st["w"] = max(b[2] for b in orb) - min(b[3] for b in orb)
        out[sd] = st
    return out


def score(bars5m, vix_daily, vix3m_daily, day):
    S = sessions(bars5m)
    if day not in S:
        return None, "no bars for the day"
    today = S[day]
    prev = [S[d] for d in sorted(S) if d < day and S[d]["full"]]
    if len(prev) < 21:
        return None, f"only {len(prev)} prior full sessions (need 21)"
    orb, rth, on = today["orb"], [b for b in today["rth"] if _m(b[0]) < 10 * 60], today["on"]
    if len(orb) < 10 or not rth or len(on) < 100:
        return None, "first hour / overnight incomplete"
    atrs = [statistics.mean(p["h"] - p["l"] for p in prev[i - 14:i]) for i in range(max(14, len(prev) - 46), len(prev) + 1)]
    if len(atrs) < 20:
        return None, "not enough ATR history"
    atr, atr60 = atrs[-1], statistics.median(atrs)
    hi, lo = max(b[2] for b in orb), min(b[3] for b in orb)
    w = hi - lo
    oo, oc = orb[0][1], orb[-1][4]
    s = (oc > oo) - (oc < oo)
    if not s or w <= 0:
        return None, "flat opening candle"
    pc = prev[-1]["c"]
    vd = sorted(vix_daily)
    k = bisect.bisect_left(vd, day) - 1
    if k < 5 or vd[k] not in vix3m_daily:
        return None, "VIX history missing"
    v0, v5, v3 = vix_daily[vd[k]], vix_daily[vd[k - 5]], vix3m_daily[vd[k]]
    fden = sum(b[5] or 0 for b in on)
    fnum = sum((b[5] or 0) * ((b[4] > b[1]) - (b[4] < b[1])) for b in on)
    f = {
        "or_atr": w / atr, "or_med": w / statistics.median(p["w"] for p in prev[-20:]),
        "on_rng": (max(b[2] for b in on) - min(b[3] for b in on)) / atr, "pd_rng": (prev[-1]["h"] - prev[-1]["l"]) / atr,
        "atr_reg": atr / atr60, "vix": v0, "vix_ts": v0 / v3, "dow": day.weekday(), "tom": float(day.day <= 3 or day.day >= 27),
        "body_s": (oc - oo) / w * s, "pos_s": ((oc - lo) / w - 0.5) * s, "m30_s": (rth[-1][4] - rth[0][1]) / atr * s,
        "gap_s": (rth[0][1] - pc) / atr * s, "on_mv_s": (on[-1][4] - on[0][1]) / atr * s,
        "flow_s": (fnum / fden if fden else 0.0) * s, "pd_mv_s": (pc - prev[-1]["o"]) / atr * s,
        "d5_s": (pc - prev[-6]["c"]) / atr * s, "sma20_s": (pc - statistics.mean(p["c"] for p in prev[-20:])) / atr * s,
        "vix_ch_s": (v0 / v5 - 1) * s, "side": float(s),
    }
    z = INTERCEPT + sum(wt * (f[n] - mu) / sd for n, mu, sd, wt in COEF)
    return 1 / (1 + math.exp(-z)), f
