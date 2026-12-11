"""External market data: Yahoo Finance (no login), Fyers and Flattrade (need your saved login). Used for charts, watchlists, backtests and PAPER trading.
Tokens: YF:GC=F | USOIL | XAUUSD | BTCUSD ... (Yahoo)  FYERS:NSE:SBIN-EQ  FLAT:NSE:SBIN-EQ.  Written from the public API docs; Yahoo is an unofficial public endpoint and can change or throttle.
Market-data calls do not need your static IP (only order placement does, per the brokers' rules as I understand them); verify with each broker."""
import datetime as dt, json, re, time, threading
import requests
from . import config, credentials

UA = {"User-Agent": "Mozilla/5.0 (compatible; AlgoCommandCenter)"}
try:
    from zoneinfo import ZoneInfo; IST = ZoneInfo("Asia/Kolkata")
except Exception: IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

ALIASES = {  # friendly name -> Yahoo ticker
    "USOIL": "CL=F", "WTIOIL": "CL=F", "WTI": "CL=F", "CRUDE": "CL=F", "BRENTOIL": "BZ=F", "BRENT": "BZ=F", "UKOIL": "BZ=F", "NATGAS": "NG=F", "XAUUSD": "GC=F", "XAGUSD": "SI=F", "GOLDUSD": "GC=F", "SILVERUSD": "SI=F",
    "PLATINUM": "PL=F", "PALLADIUM": "PA=F", "COPPERUSD": "HG=F", "USDX": "DX-Y.NYB", "DXY": "DX-Y.NYB", "EURUSD": "EURUSD=X", "GBPUSD": "GBPUSD=X", "USDJPY": "USDJPY=X", "AUDUSD": "AUDUSD=X", "USDCAD": "USDCAD=X",
    "USDCHF": "USDCHF=X", "NZDUSD": "NZDUSD=X", "EURGBP": "EURGBP=X", "EURJPY": "EURJPY=X", "GBPJPY": "GBPJPY=X", "USDINR": None,
    "BTCUSD": "BTC-USD", "ETHUSD": "ETH-USD", "SOLUSD": "SOL-USD", "XRPUSD": "XRP-USD", "BNBUSD": "BNB-USD", "DOGEUSD": "DOGE-USD", "ADAUSD": "ADA-USD",
    "SPX": "^GSPC", "SPX500": "^GSPC", "NASDAQ": "^IXIC", "NAS100": "^NDX", "US30": "^DJI", "DOW": "^DJI", "VIX": "^VIX", "DAX": "^GDAXI", "FTSE": "^FTSE", "NIKKEI": "^N225", "HANGSENG": "^HSI",
}
ALIASES = {k: v for k, v in ALIASES.items() if v}
NOTE = {"XAUUSD": "COMEX gold futures (GC=F) used as the gold proxy", "XAGUSD": "COMEX silver futures (SI=F) used as the silver proxy", "USOIL": "WTI crude futures (CL=F)", "WTIOIL": "WTI crude futures (CL=F)", "BRENTOIL": "Brent crude futures (BZ=F)"}
INTERVAL = {"1m": "1m", "3m": "5m", "5m": "5m", "15m": "15m", "30m": "30m", "60m": "60m"}

def is_ext_token(t):
    u = t.upper()
    return u.startswith(("YF:", "FYERS:", "FLAT:")) or u in ALIASES or bool(re.fullmatch(r"\^[A-Z0-9.]+|[A-Z0-9.]+=[FX]|[A-Z]{2,6}-USD|[A-Z]{3,6}-[A-Z]{3,4}", u))

def split(token):
    """-> (provider, spec, display)"""
    t = token.strip(); u = t.upper()
    if u.startswith("YF:"): return "yahoo", t[3:], t[3:].upper()
    if u.startswith("FYERS:"): return "fyers", t[6:], u
    if u.startswith("FLAT:"): return "flattrade", t[5:], u
    return "yahoo", ALIASES.get(u, u), u

def _ts(e): return dt.datetime.fromtimestamp(e, tz=IST).replace(tzinfo=None)

# ---------------- Yahoo ----------------
def parse_yahoo(j):
    r = j["chart"]
    if r.get("error"): raise ValueError(r["error"].get("description", "Yahoo error"))
    res = r["result"][0]; meta = res.get("meta", {}); ts = res.get("timestamp") or []; q = res["indicators"]["quote"][0]; out = []
    for i, t in enumerate(ts):
        o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        if None in (o, h, l, c): continue
        out.append([_ts(t), float(o), float(h), float(l), float(c), float((q.get("volume") or [0] * len(ts))[i] or 0), 0])
    return out, meta

def yahoo_get(ticker, interval, rng):
    last = None
    for host in ("query1", "query2"):
        try:
            r = requests.get(f"https://{host}.finance.yahoo.com/v8/finance/chart/{requests.utils.quote(ticker)}", params=dict(interval=interval, range=rng, includePrePost="false"), headers=UA, timeout=12)
            r.raise_for_status(); return parse_yahoo(r.json())
        except Exception as e: last = e
    raise RuntimeError(f"Yahoo Finance not reachable or symbol not found ({ticker}): {last}")

def yahoo_search(q, n=10):
    r = requests.get("https://query2.finance.yahoo.com/v1/finance/search", params=dict(q=q, quotesCount=n, newsCount=0), headers=UA, timeout=10); r.raise_for_status()
    return [dict(symbol=x.get("symbol"), name=x.get("shortname") or x.get("longname") or "", type=x.get("quoteType", ""), exchange=x.get("exchDisp", "")) for x in r.json().get("quotes", []) if x.get("symbol")]

# ---------------- Fyers ----------------
FY_DATA = "https://api-t1.fyers.in/data"
def fyers_headers():
    c = credentials.get("fyers"); tok = credentials.token("fyers")
    if not tok: raise RuntimeError("Fyers login needed today (Settings > Brokers > Fyers).")
    return {"Authorization": f"{c['app_id']}:{tok}"}
def fyers_history(sym, resolution="1", days=5):
    to = dt.date.today(); frm = to - dt.timedelta(days=days)
    r = requests.get(FY_DATA + "/history", params=dict(symbol=sym, resolution=resolution, date_format=1, range_from=str(frm), range_to=str(to), cont_flag=1), headers=fyers_headers(), timeout=20).json()
    if r.get("s") != "ok": raise RuntimeError("Fyers history: " + str(r.get("message") or r))
    return [[_ts(c[0]), c[1], c[2], c[3], c[4], c[5], 0] for c in r.get("candles", [])]
def fyers_quote(sym):
    r = requests.get(FY_DATA + "/quotes", params=dict(symbols=sym), headers=fyers_headers(), timeout=10).json()
    if r.get("s") != "ok": raise RuntimeError("Fyers quote: " + str(r.get("message") or r))
    v = r["d"][0]["v"]; return dict(price=v["lp"], prev_close=v.get("prev_close_price"), open=v.get("open_price"), high=v.get("high_price"), low=v.get("low_price"), volume=v.get("volume", 0))

# ---------------- Flattrade ----------------
FT = "https://piconnect.flattrade.in/PiConnectTP/"
def _ft(ep, d):
    c = credentials.get("flattrade"); tok = credentials.token("flattrade")
    if not tok: raise RuntimeError("Flattrade login needed today (Settings > Brokers > Flattrade).")
    r = requests.post(FT + ep, data="jData=" + json.dumps(dict(uid=c["user_id"], **d)) + "&jKey=" + tok, timeout=15); return r.json()
def _ft_token(spec):
    ex, ts = spec.split(":", 1); r = _ft("SearchScrip", dict(stext=ts, exch=ex)); v = (r.get("values") or [{}])[0]
    if not v.get("token"): raise RuntimeError("Flattrade: symbol not found " + spec)
    return ex, v["token"]
def flattrade_history(spec, interval="1", days=5):
    ex, tok = _ft_token(spec); now = int(time.time()); r = _ft("TPSeries", dict(exch=ex, token=tok, st=now - 86400 * days, et=now, intrv=str(interval)))
    if isinstance(r, dict): raise RuntimeError("Flattrade history: " + str(r.get("emsg") or r))
    out = [[dt.datetime.strptime(x["time"], "%d-%m-%Y %H:%M:%S"), float(x["into"]), float(x["inth"]), float(x["intl"]), float(x["intc"]), float(x.get("intv", 0)), 0] for x in r if "time" in x]
    return sorted(out, key=lambda c: c[0])
def flattrade_quote(spec):
    ex, tok = _ft_token(spec); r = _ft("GetQuotes", dict(exch=ex, token=tok)); return dict(price=float(r["lp"]), prev_close=float(r.get("c", r["lp"])), open=float(r.get("o", r["lp"])), high=float(r.get("h", r["lp"])), low=float(r.get("l", r["lp"])), volume=float(r.get("v", 0)))

# ---------------- unified interface ----------------
def history(provider, spec, interval="1m", days=5, daily=False):
    """-> list of [datetime(IST naive), o, h, l, c, v, oi]"""
    if provider == "yahoo":
        if daily: return yahoo_get(spec, "1d", "2y")[0]
        return yahoo_get(spec, INTERVAL.get(interval, "1m"), "7d" if interval == "1m" else "60d" if interval != "1m" else "7d")[0]
    if provider == "fyers": return fyers_history(spec, "D" if daily else {"1m": "1", "3m": "3", "5m": "5", "15m": "15", "30m": "30", "60m": "60"}[interval], 400 if daily else days)
    if provider == "flattrade": return flattrade_history(spec, "1440" if daily else {"1m": "1", "3m": "3", "5m": "5", "15m": "15", "30m": "30", "60m": "60"}[interval], 400 if daily else days)
    raise ValueError(provider)

def recent(provider, spec):
    """Latest minute candles + quote info for live updates."""
    if provider == "yahoo": c, m = yahoo_get(spec, "1m", "1d"); return c, dict(price=m.get("regularMarketPrice"), prev_close=m.get("chartPreviousClose") or m.get("previousClose"), high=m.get("regularMarketDayHigh"), low=m.get("regularMarketDayLow"), volume=m.get("regularMarketVolume"), currency=m.get("currency"), name=m.get("shortName") or m.get("longName"))
    if provider == "fyers": return fyers_history(spec, "1", 1), fyers_quote(spec)
    if provider == "flattrade": return flattrade_history(spec, "1", 1), flattrade_quote(spec)
    raise ValueError(provider)
