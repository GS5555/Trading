"""Option chain (demo) with Black-Scholes Greeks, OI profile (support/resistance), expiries and option pricing used by paper trading."""
import math, datetime as dt
from .market import _rng, expiry_for, LOT, MCX, CUR

R = .07
def _cdf(x): return .5 * (1 + math.erf(x / math.sqrt(2)))
def _pdf(x): return math.exp(-x * x / 2) / math.sqrt(2 * math.pi)

def bs(S, K, T, iv, is_call):
    T = max(T, 1 / 365 / 6); sq = iv * math.sqrt(T)
    d1 = (math.log(S / K) + (R + iv * iv / 2) * T) / sq; d2 = d1 - sq
    if is_call:
        price = S * _cdf(d1) - K * math.exp(-R * T) * _cdf(d2); delta = _cdf(d1)
        theta = (-S * _pdf(d1) * iv / (2 * math.sqrt(T)) - R * K * math.exp(-R * T) * _cdf(d2)) / 365
    else:
        price = K * math.exp(-R * T) * _cdf(-d2) - S * _cdf(-d1); delta = _cdf(d1) - 1
        theta = (-S * _pdf(d1) * iv / (2 * math.sqrt(T)) + R * K * math.exp(-R * T) * _cdf(-d2)) / 365
    return dict(price=max(price, .05), delta=delta, gamma=_pdf(d1) / (S * sq), theta=theta, vega=S * _pdf(d1) * math.sqrt(T) / 100)

def step_for(S):
    for lim, st in [(150, 2.5), (500, 5), (1500, 10), (3000, 20), (8000, 50), (30000, 100)]:
        if S < lim: return st
    return 250

def base_iv(market, u):
    k = market.inst[u]["kind"]
    return {"IDX": .14, "EQ": .24, "COM": .26, "CUR": .06}.get(k, .2)

def iv_for(market, u, K, S):
    m = math.log(K / S); b = base_iv(market, u)
    iv = b * (1 + 9 * m * m) - .35 * m * b + _rng("iv", u, K).uniform(-.004, .004)
    return max(iv, .04)

def expiries(market, u):
    """Weekly (indices) + monthly expiries, nearest first."""
    today = market.vdate; out = []
    kind = "MCX" if u in MCX else "CDS" if u in CUR else "NSE"
    if u in ("NIFTY", "BANKNIFTY", "SENSEX"):
        d = today
        while len(out) < 4:
            if d.weekday() == 1 and d >= today: out.append(d)
            d += dt.timedelta(days=1)
    y, m = today.year, today.month
    for _ in range(4):
        e = expiry_for(kind, y, m)
        if e >= today and e not in out: out.append(e)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return sorted(out)[:6]

def opt_symbol(u, exp, K, typ):
    return f"{u}{exp:%d%b%y}".upper() + (f"{K:g}") + typ

def quote_option(market, u, K, typ, exp, S=None):
    S = S or market.st[u]["price"]; T = max((exp - market.vdate).days, 0) / 365
    iv = iv_for(market, u, K, S); g = bs(S, K, T or 1 / 365, iv, typ == "CE")
    return dict(ltp=round(g["price"], 2), iv=round(iv * 100, 2), delta=round(g["delta"], 3), gamma=round(g["gamma"], 5), theta=round(g["theta"], 2), vega=round(g["vega"], 2), T=T)

def price_for(market, sym):
    m = market.inst[sym]
    return quote_option(market, m["underlying"], m["strike"], m["otype"], dt.date.fromisoformat(m["expiry"]))["ltp"]

def _underlying(market, symbol):
    u = market.resolve(symbol); m = market.inst[u]
    if m["kind"] == "FUT": u = m["underlying"]
    if m["kind"] in ("GLOBAL",): raise KeyError("no options for " + symbol)
    return u

def chain(market, underlying, n=40, expiry=None):
    u = _underlying(market, underlying); S = market.st[u]["price"]
    exps = expiries(market, u); exp = dt.date.fromisoformat(expiry) if expiry else exps[0]
    step = {"NIFTY": 50, "BANKNIFTY": 100, "SENSEX": 100}.get(u) or step_for(S); atm = round(S / step) * step
    rows, tot_ce, tot_pe = [], 0, 0
    bucket = market.vidx // 5
    for i in range(-n, n + 1):
        K = atm + i * step
        if K <= 0: continue
        r = _rng("oi", u, K, str(market.vdate)); rb = _rng("oib", u, K, bucket)
        base_oi = int((120000 * math.exp(-abs(i) / 6) + r.uniform(5000, 60000)) * (LOT.get(u, 100) / 100 + 1))
        ce, pe = quote_option(market, u, K, "CE", exp, S), quote_option(market, u, K, "PE", exp, S)
        co = int(base_oi * (1.15 if i > 0 else .9) * (1 + rb.uniform(-.1, .1))); po = int(base_oi * (1.15 if i < 0 else .9) * (1 + rb.uniform(-.1, .1)))
        cc = int(co * rb.uniform(-.12, .22)); pc = int(po * rb.uniform(-.12, .22)); tot_ce += co; tot_pe += po
        rows.append(dict(strike=K, moneyness="ATM" if i == 0 else ("ITM" if i < 0 else "OTM"),
                         ce=dict(ce, oi=co, chg_oi=cc, symbol=opt_symbol(u, exp, K, "CE")), pe=dict(pe, oi=po, chg_oi=pc, symbol=opt_symbol(u, exp, K, "PE"))))
    pain = {k["strike"]: sum(max(0, k["strike"] - r2["strike"]) * r2["ce"]["oi"] + max(0, r2["strike"] - k["strike"]) * r2["pe"]["oi"] for r2 in rows) for k in rows}
    mp = min(pain, key=pain.get)
    f = lambda key, side, fn: fn(rows, key=lambda r: r[side][key])["strike"]
    return dict(underlying=u, spot=round(S, 2), expiry=str(exp), expiries=[str(e) for e in exps], atm=atm, step=step, lot=LOT.get(u, 1), pcr=round(tot_pe / tot_ce, 2), max_pain=mp,
                highest_ce_oi=f("oi", "ce", max), highest_pe_oi=f("oi", "pe", max), lowest_ce_oi=f("oi", "ce", min), lowest_pe_oi=f("oi", "pe", min),
                max_ce_oi_add=f("chg_oi", "ce", max), max_pe_oi_add=f("chg_oi", "pe", max), rows=rows)

def oi_profile(market, symbol, n=15):
    """Support / resistance from open interest and change in OI (like Dhan's OI Profile)."""
    ch = chain(market, symbol, n); S = ch["spot"]; rows = ch["rows"]
    levels = []
    mx_c = max(r["ce"]["oi"] for r in rows); mx_p = max(r["pe"]["oi"] for r in rows)
    above = sorted([r for r in rows if r["strike"] >= S], key=lambda r: -r["ce"]["oi"])[:3]
    below = sorted([r for r in rows if r["strike"] <= S], key=lambda r: -r["pe"]["oi"])[:3]
    for i, r in enumerate(above): levels.append(dict(strike=r["strike"], kind="resistance", basis="OI", value=r["ce"]["oi"], strength=round(r["ce"]["oi"] / mx_c, 2), rank=i + 1))
    for i, r in enumerate(below): levels.append(dict(strike=r["strike"], kind="support", basis="OI", value=r["pe"]["oi"], strength=round(r["pe"]["oi"] / mx_p, 2), rank=i + 1))
    ca = sorted([r for r in rows if r["ce"]["chg_oi"] > 0], key=lambda r: -r["ce"]["chg_oi"])[:2]
    pa = sorted([r for r in rows if r["pe"]["chg_oi"] > 0], key=lambda r: -r["pe"]["chg_oi"])[:2]
    for r in ca: levels.append(dict(strike=r["strike"], kind="resistance", basis="ChgOI", value=r["ce"]["chg_oi"], strength=round(r["ce"]["chg_oi"] / max(1, max(x["ce"]["chg_oi"] for x in rows)), 2), rank=0))
    for r in pa: levels.append(dict(strike=r["strike"], kind="support", basis="ChgOI", value=r["pe"]["chg_oi"], strength=round(r["pe"]["chg_oi"] / max(1, max(x["pe"]["chg_oi"] for x in rows)), 2), rank=0))
    return dict(underlying=ch["underlying"], spot=S, expiry=ch["expiry"], pcr=ch["pcr"], max_pain=ch["max_pain"], levels=levels,
                bars=[dict(strike=r["strike"], call_oi=r["ce"]["oi"], put_oi=r["pe"]["oi"], call_chg=r["ce"]["chg_oi"], put_chg=r["pe"]["chg_oi"]) for r in rows])

def payoff(legs, spot, lo=.85, hi=1.15, n=61):
    pts = []
    for i in range(n):
        S = spot * (lo + (hi - lo) * i / (n - 1)); pnl = 0
        for l in legs:
            sg = 1 if l["side"] == "BUY" else -1
            if l["type"] == "CE": v = max(0, S - l["strike"]) - l["premium"]
            elif l["type"] == "PE": v = max(0, l["strike"] - S) - l["premium"]
            else: v = S - l["premium"]
            pnl += sg * v * l.get("qty", 1)
        pts.append(dict(spot=round(S, 2), pnl=round(pnl, 2)))
    return pts
