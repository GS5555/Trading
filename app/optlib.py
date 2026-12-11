"""Option strategy library (Sensibull-style readymade strategies) + strategy analytics (payoff, T+0 curve, breakevens, POP, Greeks)."""
import math, datetime as dt
from . import options as O
from .market import LOT

# (type, side, strike offset in steps from ATM, ratio)
def L(t, s, o=0, r=1): return (t, s, o, r)
LIB = [
 # ---- Bullish
 ("Long Call", "Bullish", [L("CE", "BUY")], "Buy a call. Profit if the market rises a lot.", "Premium paid", "Unlimited"),
 ("Short Put", "Bullish", [L("PE", "SELL")], "Sell a put. Earn premium if market stays above the strike.", "Large (to zero)", "Premium received"),
 ("Bull Call Spread", "Bullish", [L("CE", "BUY", 0), L("CE", "SELL", 3)], "Buy a call, sell a higher call. Cheaper bullish bet with capped profit.", "Net debit", "Capped"),
 ("Bull Put Spread", "Bullish", [L("PE", "SELL", 0), L("PE", "BUY", -3)], "Sell a put, buy a lower put. Credit received; mildly bullish.", "Capped", "Net credit"),
 ("Call Ratio Back Spread", "Bullish", [L("CE", "SELL", 0, 1), L("CE", "BUY", 2, 2)], "Sell 1 call, buy 2 higher calls. Big upside, small loss if market falls.", "Capped", "Unlimited"),
 ("Bull Call Ladder", "Bullish", [L("CE", "BUY", 0), L("CE", "SELL", 2), L("CE", "SELL", 4)], "Moderately bullish; risk above the highest strike.", "Unlimited above", "Capped"),
 ("Synthetic Long", "Bullish", [L("CE", "BUY", 0), L("PE", "SELL", 0)], "Behaves like a future: buy call + sell put at the same strike.", "Large", "Unlimited"),
 ("Strap", "Bullish", [L("CE", "BUY", 0, 2), L("PE", "BUY", 0, 1)], "2 calls + 1 put. Wants a big move, prefers up.", "Premium paid", "Unlimited"),
 ("Jade Lizard", "Bullish", [L("PE", "SELL", -2), L("CE", "SELL", 2), L("CE", "BUY", 4)], "Sell put + call spread. No upside risk if credit > spread width.", "Large (downside)", "Net credit"),
 ("Bull Put Ladder", "Bullish", [L("PE", "SELL", 0), L("PE", "BUY", -2), L("PE", "BUY", -4)], "Credit put ladder; profits on rally or a deep fall.", "Capped", "Unlimited downside gain"),
 # ---- Bearish
 ("Long Put", "Bearish", [L("PE", "BUY")], "Buy a put. Profit if the market falls.", "Premium paid", "Large (to zero)"),
 ("Short Call", "Bearish", [L("CE", "SELL")], "Sell a call. Earn premium if market stays below the strike.", "Unlimited", "Premium received"),
 ("Bear Put Spread", "Bearish", [L("PE", "BUY", 0), L("PE", "SELL", -3)], "Buy a put, sell a lower put. Cheaper bearish bet.", "Net debit", "Capped"),
 ("Bear Call Spread", "Bearish", [L("CE", "SELL", 0), L("CE", "BUY", 3)], "Sell a call, buy a higher call. Credit received; mildly bearish.", "Capped", "Net credit"),
 ("Put Ratio Back Spread", "Bearish", [L("PE", "SELL", 0, 1), L("PE", "BUY", -2, 2)], "Sell 1 put, buy 2 lower puts. Big downside payoff.", "Capped", "Large (downside)"),
 ("Bear Put Ladder", "Bearish", [L("PE", "BUY", 0), L("PE", "SELL", -2), L("PE", "SELL", -4)], "Moderately bearish; risk below the lowest strike.", "Large below", "Capped"),
 ("Synthetic Short", "Bearish", [L("PE", "BUY", 0), L("CE", "SELL", 0)], "Behaves like a short future: buy put + sell call.", "Unlimited", "Large"),
 ("Strip", "Bearish", [L("PE", "BUY", 0, 2), L("CE", "BUY", 0, 1)], "2 puts + 1 call. Wants a big move, prefers down.", "Premium paid", "Large"),
 ("Reverse Jade Lizard", "Bearish", [L("CE", "SELL", 2), L("PE", "SELL", -2), L("PE", "BUY", -4)], "Sell call + put spread. No downside risk if credit > spread width.", "Unlimited upside", "Net credit"),
 # ---- Neutral / range
 ("Short Straddle", "Neutral", [L("CE", "SELL", 0), L("PE", "SELL", 0)], "Sell ATM call and put. Best if market stays flat.", "Unlimited", "Net credit"),
 ("Short Strangle", "Neutral", [L("CE", "SELL", 3), L("PE", "SELL", -3)], "Sell OTM call and put. Wider range than straddle.", "Unlimited", "Net credit"),
 ("Iron Condor", "Neutral", [L("PE", "BUY", -5), L("PE", "SELL", -3), L("CE", "SELL", 3), L("CE", "BUY", 5)], "Range-bound strategy with limited risk both sides.", "Capped", "Net credit"),
 ("Iron Butterfly", "Neutral", [L("PE", "BUY", -3), L("PE", "SELL", 0), L("CE", "SELL", 0), L("CE", "BUY", 3)], "Sell ATM straddle, buy wings. Limited risk, max profit at ATM.", "Capped", "Net credit"),
 ("Long Call Butterfly", "Neutral", [L("CE", "BUY", -3), L("CE", "SELL", 0, 2), L("CE", "BUY", 3)], "Low-cost bet that market pins near the middle strike.", "Net debit", "Capped"),
 ("Long Put Butterfly", "Neutral", [L("PE", "BUY", 3), L("PE", "SELL", 0, 2), L("PE", "BUY", -3)], "Same idea with puts.", "Net debit", "Capped"),
 ("Call Condor", "Neutral", [L("CE", "BUY", -4), L("CE", "SELL", -2), L("CE", "SELL", 2), L("CE", "BUY", 4)], "Wider profit zone than a butterfly.", "Net debit", "Capped"),
 ("Put Condor", "Neutral", [L("PE", "BUY", 4), L("PE", "SELL", 2), L("PE", "SELL", -2), L("PE", "BUY", -4)], "Wider profit zone with puts.", "Net debit", "Capped"),
 ("Broken Wing Butterfly (Call)", "Neutral", [L("CE", "BUY", 0), L("CE", "SELL", 3, 2), L("CE", "BUY", 8)], "Butterfly with an extended wing; often a credit with no downside risk.", "Capped (upside)", "Capped"),
 ("Broken Wing Butterfly (Put)", "Neutral", [L("PE", "BUY", 0), L("PE", "SELL", -3, 2), L("PE", "BUY", -8)], "Mirror image with puts.", "Capped (downside)", "Capped"),
 ("Short Guts", "Neutral", [L("CE", "SELL", -2), L("PE", "SELL", 2)], "Sell ITM call and put. Higher premium, range-bound.", "Unlimited", "Net credit"),
 ("Call Ratio Spread", "Neutral", [L("CE", "BUY", 0), L("CE", "SELL", 3, 2)], "Buy 1, sell 2 higher calls. Profit if market rises slowly.", "Unlimited above", "Capped"),
 ("Put Ratio Spread", "Neutral", [L("PE", "BUY", 0), L("PE", "SELL", -3, 2)], "Buy 1, sell 2 lower puts. Profit if market falls slowly.", "Large below", "Capped"),
 # ---- Volatile
 ("Long Straddle", "Volatile", [L("CE", "BUY", 0), L("PE", "BUY", 0)], "Buy ATM call and put. Profit from a big move either way.", "Premium paid", "Unlimited"),
 ("Long Strangle", "Volatile", [L("CE", "BUY", 3), L("PE", "BUY", -3)], "Cheaper than straddle; needs a bigger move.", "Premium paid", "Unlimited"),
 ("Long Guts", "Volatile", [L("CE", "BUY", -2), L("PE", "BUY", 2)], "Buy ITM call and put. Costlier, smaller loss zone.", "Premium paid", "Unlimited"),
 ("Reverse Iron Condor", "Volatile", [L("PE", "SELL", -5), L("PE", "BUY", -3), L("CE", "BUY", 3), L("CE", "SELL", 5)], "Capped-risk bet on a breakout either way.", "Net debit", "Capped"),
 ("Long Iron Butterfly", "Volatile", [L("PE", "SELL", -3), L("PE", "BUY", 0), L("CE", "BUY", 0), L("CE", "SELL", 3)], "Capped-risk straddle: buy ATM, sell wings.", "Net debit", "Capped"),
 # ---- Hedging / income (with futures)
 ("Covered Call", "Hedging", [L("FUT", "BUY"), L("CE", "SELL", 3)], "Hold the future, sell a call for income.", "Large (downside)", "Capped"),
 ("Protective Put", "Hedging", [L("FUT", "BUY"), L("PE", "BUY", -2)], "Hold the future, buy a put as insurance.", "Capped", "Unlimited"),
 ("Collar", "Hedging", [L("FUT", "BUY"), L("PE", "BUY", -3), L("CE", "SELL", 3)], "Future + put + call: low-cost protection.", "Capped", "Capped"),
 ("Covered Put", "Hedging", [L("FUT", "SELL"), L("PE", "SELL", -3)], "Short future, sell a put for income.", "Unlimited", "Capped"),
 ("Protective Call", "Hedging", [L("FUT", "SELL"), L("CE", "BUY", 2)], "Short future, buy a call as insurance.", "Capped", "Large"),
 ("Risk Reversal", "Hedging", [L("PE", "SELL", -2), L("CE", "BUY", 2)], "Sell a put, buy a call: bullish with low cost.", "Large downside", "Unlimited"),
]
VIEWS = ["Bullish", "Bearish", "Neutral", "Volatile", "Hedging"]

def _fut_for(market, u):
    f = [s for s, m in market.inst.items() if m.get("underlying") == u and m.get("tag") == "CUR"]
    return f[0] if f else None

def build(market, name, underlying, lots=1, expiry=None):
    spec = next((x for x in LIB if x[0] == name), None)
    if not spec: raise KeyError(name)
    ch = O.chain(market, underlying, 12, expiry); u = ch["underlying"]; atm, step = ch["atm"], ch["step"]; lot = ch["lot"]; exp = dt.date.fromisoformat(ch["expiry"])
    legs = []
    for t, side, off, ratio in spec[2]:
        if t == "FUT":
            fs = _fut_for(market, u)
            if not fs: raise ValueError("No future available for " + u)
            legs.append(dict(type="FUT", side=side, strike=0, symbol=fs, premium=round(market.st[fs]["price"], 2), qty=lot * lots * ratio, iv=0))
        else:
            K = atm + off * step; q = O.quote_option(market, u, K, t, exp, ch["spot"])
            legs.append(dict(type=t, side=side, strike=K, symbol=O.opt_symbol(u, exp, K, t), premium=q["ltp"], qty=lot * lots * ratio, iv=q["iv"]))
    return dict(name=name, view=spec[1], desc=spec[3], underlying=u, spot=ch["spot"], expiry=ch["expiry"], lot=lot, legs=legs, risk=spec[4], reward=spec[5])

def analyze(market, legs, underlying, expiry, lo=None, hi=None, n=161):
    u = O._underlying(market, underlying); S0 = market.st[u]["price"]; exp = dt.date.fromisoformat(expiry)
    T = max((exp - market.vdate).days, 0) / 365
    strikes = [l["strike"] for l in legs if l["type"] != "FUT"] or [S0]
    lo = lo or min(S0 * .88, min(strikes) * .96); hi = hi or max(S0 * 1.12, max(strikes) * 1.04)
    iv_atm = O.iv_for(market, u, S0, S0)
    def pay_at(S, today=False):
        tot = 0
        for l in legs:
            sg = 1 if l["side"] == "BUY" else -1; q = l["qty"]
            if l["type"] == "FUT": v = S - l["premium"]
            else:
                if today and T > 0: val = O.bs(S, l["strike"], T, l.get("iv", iv_atm * 100) / 100 or iv_atm, l["type"] == "CE")["price"]
                else: val = max(0, S - l["strike"]) if l["type"] == "CE" else max(0, l["strike"] - S)
                v = val - l["premium"]
            tot += sg * v * q
        return tot
    xs = [lo + (hi - lo) * i / (n - 1) for i in range(n)]
    exp_curve = [pay_at(x) for x in xs]; t0 = [pay_at(x, True) for x in xs]
    be = [round(xs[i] + (xs[i + 1] - xs[i]) * (-exp_curve[i]) / (exp_curve[i + 1] - exp_curve[i]), 1) for i in range(n - 1) if exp_curve[i] * exp_curve[i + 1] < 0]
    far_hi, far_lo = pay_at(S0 * 3), pay_at(0.0001)
    slope_hi = pay_at(S0 * 3 + 1) - far_hi
    mx, mn = max(exp_curve + [far_lo]), min(exp_curve + [far_lo])
    unl_p = slope_hi > 1e-6 and far_hi >= mx - 1e-6; unl_l = slope_hi < -1e-6 and far_hi <= mn + 1e-6
    sigma = iv_atm * math.sqrt(max(T, 1 / 365)); mu = -.5 * sigma * sigma
    pop = 0.0
    for i in range(n - 1):
        a, b = xs[i], xs[i + 1]; mid = (a + b) / 2
        if (exp_curve[i] + exp_curve[i + 1]) / 2 > 0:
            cdf = lambda x: O._cdf((math.log(x / S0) - mu) / sigma); pop += cdf(b) - cdf(a)
    if exp_curve[0] > 0: pop += O._cdf((math.log(lo / S0) - mu) / sigma)
    if exp_curve[-1] > 0: pop += 1 - O._cdf((math.log(hi / S0) - mu) / sigma)
    net = sum((1 if l["side"] == "BUY" else -1) * l["premium"] * l["qty"] for l in legs)
    g = dict(delta=0, gamma=0, theta=0, vega=0)
    for l in legs:
        sg = 1 if l["side"] == "BUY" else -1
        if l["type"] == "FUT": g["delta"] += sg * l["qty"]; continue
        q = O.bs(S0, l["strike"], T or 1 / 365, (l.get("iv", iv_atm * 100) / 100) or iv_atm, l["type"] == "CE")
        for k in g: g[k] += sg * l["qty"] * q[k]
    shorts = sum(l["premium"] * l["qty"] for l in legs if l["side"] == "SELL" and l["type"] != "FUT")
    notional = sum(S0 * l["qty"] for l in legs if l["side"] == "SELL" or l["type"] == "FUT")
    margin = (abs(mn) + max(0, -net) * 0) if not unl_l else max(notional * .12, abs(mn))
    return dict(spot=round(S0, 2), expiry=expiry, days=(exp - market.vdate).days,
                payoff=[dict(spot=round(x, 2), pnl=round(y, 2)) for x, y in zip(xs, exp_curve)], today=[dict(spot=round(x, 2), pnl=round(y, 2)) for x, y in zip(xs, t0)],
                max_profit="Unlimited" if unl_p else round(mx, 2), max_loss="Unlimited" if unl_l else round(mn, 2), breakevens=be, pop=round(min(1, max(0, pop)) * 100, 1),
                net_premium=round(net, 2), net_type="Debit (you pay)" if net > 0 else "Credit (you receive)", margin_est=round(margin, 0),
                greeks={k: round(v, 3) for k, v in g.items()}, risk_reward=(round(mx / abs(mn), 2) if not unl_p and not unl_l and mn < 0 else None))

def thumb(market, name, underlying="NIFTY"):
    b = build(market, name, underlying, 1); a = analyze(market, b["legs"], underlying, b["expiry"], n=40)
    return [p["pnl"] for p in a["payoff"]]
