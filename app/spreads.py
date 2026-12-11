"""Derivatives spread opportunity finder (calendar spreads and cash-futures basis)."""
import math, time, datetime as dt
from . import options as O

KINDS = {
    "f2_f1": ("Future 2 (next) - Future 1 (current)", 2, 1),
    "f3_f2": ("Future 3 (far) - Future 2 (next)", 3, 2),
    "f3_f1": ("Future 3 (far) - Future 1 (current)", 3, 1),
    "f1_spot": ("Future 1 (current) - Spot / Stock", 1, 0),
    "f2_spot": ("Future 2 (next) - Spot / Stock", 2, 0),
}
EXCH = {"ALL": "All exchanges", "NFO": "NSE F&O (NFO)", "BFO": "BSE F&O (BFO)", "MCX": "MCX commodities", "CDS": "Currency (CDS)"}
_cache = {}

def _legs(market):
    by = {}
    for s, m in market.inst.items():
        if m["kind"] == "FUT": by.setdefault(m["underlying"], {})[{"CUR": 1, "NEXT": 2, "NEXT2": 3}[m["tag"]]] = s
    return by

def find(market, exch="ALL", kind="f2_f1", sort="z", rate=7.0):
    key = (exch, kind, sort, market.vdate, market.vidx // 3)
    if key in _cache: return _cache[key]
    name, na, nb = KINDS[kind]; rows = []
    for u, fs in _legs(market).items():
        if na not in fs or (nb and nb not in fs): continue
        a = fs[na]; b = fs[nb] if nb else u
        ex = market.inst[a]["exch"]
        if exch != "ALL" and ex != exch: continue
        pa, pb = market.st[a]["price"], market.st[b]["price"]; sp = pa - pb
        ea = dt.date.fromisoformat(market.inst[a]["expiry"]); eb = dt.date.fromisoformat(market.inst[b]["expiry"]) if nb else market.vdate
        days = max(1, (ea - eb).days) if nb else max(1, (ea - market.vdate).days)
        hist = _history(market, a, b)
        cur = sp / pb * 100; z = pct = 0.0
        if len(hist) > 20:
            mean = sum(hist) / len(hist); sd = math.sqrt(sum((x - mean) ** 2 for x in hist) / len(hist)) or 1e-9
            z = (cur - mean) / sd; pct = sum(1 for x in hist if x <= cur) / len(hist) * 100
        carry = sp / pb * 100; ann = carry * 365 / days; fair = pb * rate / 100 * days / 365; mis = sp - fair
        lot = market.inst[a]["lot"]
        if kind in ("f1_spot", "f2_spot"):
            if ann > rate + 5: v = ("Cash & carry", "Buy stock/spot, sell the future: locks ~%.1f%% annualised (above funding cost)." % ann, "green")
            elif ann < 0: v = ("Backwardation", "Future below spot: reverse cash-and-carry or bullish sign. Check borrowing/short-selling limits.", "amber")
            else: v = ("No edge", "Basis is close to the fair carry.", "")
        else:
            if z >= 1.5: v = ("Spread rich", "Far leg expensive vs near. Idea: SELL far / BUY near, expect the spread to narrow.", "red")
            elif z <= -1.5: v = ("Spread cheap", "Far leg cheap vs near. Idea: BUY far / SELL near, expect the spread to widen.", "green")
            else: v = ("No edge", "Spread is within its normal range.", "")
        rows.append(dict(underlying=u, exch=ex, leg_a=a, leg_b=b, price_a=round(pa, 2), price_b=round(pb, 2), spread=round(sp, 2), carry_pct=round(carry, 3), annualised=round(ann, 2),
                         fair=round(fair, 2), mispricing=round(mis, 2), z=round(z, 2), percentile=round(pct), days=days, lot=lot, per_lot=round(sp * lot, 0),
                         verdict=v[0], idea=v[1], tone=v[2], expr=f"{a} - {b}", hist_mean_pct=round(sum(hist) / len(hist), 3) if hist else None, cur_pct=round(cur, 3)))
    key_fn = {"z": lambda r: -abs(r["z"]), "ann": lambda r: -r["annualised"], "spread": lambda r: -abs(r["spread"]), "mis": lambda r: -abs(r["mispricing"])}[sort]
    rows.sort(key=key_fn); out = dict(kind=kind, title=name, exch=exch, rows=rows); _cache[key] = out
    if len(_cache) > 60: _cache.pop(next(iter(_cache)))
    return out

def _history(market, a, b):
    A = {c["t"]: c["c"] for c in market.candles_tf(a, "15m", 400)}; B = {c["t"]: c["c"] for c in market.candles_tf(b, "15m", 400)}
    return [(A[t] - B[t]) / B[t] * 100 for t in sorted(set(A) & set(B)) if B[t]]
