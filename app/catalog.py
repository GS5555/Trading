"""Instrument master (demo catalog). LIVE mode would download the broker scrip master instead (see fetch_live_master)."""
import io, zipfile, csv
from . import config

_EQ = """RELIANCE:Energy TCS:IT HDFCBANK:Banks INFY:IT ICICIBANK:Banks SBIN:Banks TATAMOTORS:Auto ITC:FMCG LT:Infra BHARTIARTL:Telecom AXISBANK:Banks MARUTI:Auto
SUNPHARMA:Pharma ONGC:Energy ADANIENT:Infra HINDUNILVR:FMCG TATASTEEL:Metals DRREDDY:Pharma KOTAKBANK:Banks BAJFINANCE:Finance BAJAJFINSV:Finance ASIANPAINT:Consumer
HCLTECH:IT WIPRO:IT TECHM:IT ULTRACEMCO:Cement GRASIM:Cement TITAN:Consumer NESTLEIND:FMCG POWERGRID:Power NTPC:Power COALINDIA:Metals JSWSTEEL:Metals HINDALCO:Metals
M&M:Auto EICHERMOT:Auto HEROMOTOCO:Auto BAJAJ-AUTO:Auto CIPLA:Pharma DIVISLAB:Pharma APOLLOHOSP:Healthcare BPCL:Energy IOC:Energy GAIL:Energy ADANIPORTS:Infra
ADANIPOWER:Power ADANIGREEN:Power INDUSINDBK:Banks SBILIFE:Finance HDFCLIFE:Finance BRITANNIA:FMCG TATACONSUM:FMCG SHRIRAMFIN:Finance LTIM:IT BEL:Defence HAL:Defence
PNB:Banks BANKBARODA:Banks CANBK:Banks UNIONBANK:Banks IDFCFIRSTB:Banks FEDERALBNK:Banks AUBANK:Banks YESBANK:Banks IDBI:Banks RBLBANK:Banks
DLF:Realty GODREJPROP:Realty OBEROIRLTY:Realty LODHA:Realty PRESTIGE:Realty VEDL:Metals NMDC:Metals SAIL:Metals JINDALSTEL:Metals NATIONALUM:Metals
ZOMATO:Consumer NYKAA:Consumer PAYTM:Finance POLICYBZR:Finance DMART:Consumer TRENT:Consumer PIDILITIND:Chemicals SRF:Chemicals UPL:Chemicals PIIND:Chemicals
TATAPOWER:Power TORNTPHARM:Pharma LUPIN:Pharma AUROPHARMA:Pharma ZYDUSLIFE:Pharma BIOCON:Pharma ALKEM:Pharma MAXHEALTH:Healthcare FORTIS:Healthcare
MPHASIS:IT COFORGE:IT PERSISTENT:IT OFSS:IT LTTS:IT TATAELXSI:IT KPITTECH:IT
BHEL:Infra SIEMENS:Infra ABB:Infra CUMMINSIND:Infra HAVELLS:Consumer VOLTAS:Consumer POLYCAB:Infra DIXON:Consumer
MOTHERSON:Auto BOSCHLTD:Auto ASHOKLEY:Auto TVSMOTOR:Auto BALKRISIND:Auto MRF:Auto APOLLOTYRE:Auto
IRCTC:Travel INDIGO:Travel RVNL:Infra IRFC:Finance PFC:Finance RECLTD:Finance HUDCO:Finance
VBL:FMCG GODREJCP:FMCG DABUR:FMCG MARICO:FMCG COLPAL:FMCG UBL:FMCG MCDOWELL-N:FMCG
CHOLAFIN:Finance MUTHOOTFIN:Finance MANAPPURAM:Finance LICHSGFIN:Finance ICICIPRULI:Finance ICICIGI:Finance
INDHOTEL:Travel JUBLFOOD:Consumer PAGEIND:Consumer BATAINDIA:Consumer
PETRONET:Energy IGL:Energy MGL:Energy OIL:Energy HINDPETRO:Energy
ZENITHLITE:Industrials PRAGATIFAB:Textiles RAJWADATEX:Textiles KESARPOWER:Power""".split()

# non-equity instruments: segment, sector, base price, avg minute volume, minute sigma %, lot
_OTHER = {
    "CRUDEOILM": ("MCX", "Commodity", 6084, 500, .05, 10), "GOLDM": ("MCX", "Commodity", 7200, 600, .03, 10), "GOLDPETAL": ("MCX", "Commodity", 7200, 300, .03, 1),
    "SILVERM": ("MCX", "Commodity", 84200, 500, .06, 5), "SILVERMIC": ("MCX", "Commodity", 84200, 300, .06, 1), "NATGASMINI": ("MCX", "Commodity", 262, 400, .1, 250),
    "ZINC": ("MCX", "Commodity", 270, 300, .05, 5000), "LEAD": ("MCX", "Commodity", 185, 200, .04, 5000), "ALUMINIUM": ("MCX", "Commodity", 245, 300, .04, 5000),
    "NICKEL": ("MCX", "Commodity", 1550, 150, .06, 1500), "MENTHAOIL": ("MCX", "Commodity", 960, 100, .05, 360), "COTTON": ("MCX", "Commodity", 56000, 100, .04, 25),
    "CPO": ("MCX", "Commodity", 930, 100, .05, 1000), "CARDAMOM": ("MCX", "Commodity", 2200, 60, .07, 100),
    "JPYINR": ("CDS", "Currency", 0.56, 800, .015, 100000), "AUDINR": ("CDS", "Currency", 55.2, 500, .015, 1000), "CADINR": ("CDS", "Currency", 61.4, 400, .015, 1000),
    "CHFINR": ("CDS", "Currency", 96.0, 300, .015, 1000), "EURUSD_CDS": ("CDS", "Currency", 1.08, 400, .012, 1000),
}
META = {}
for e in _EQ:
    n, sec = e.split(":"); META[n] = dict(segment="NSE_EQ", sector=sec)
for n, (seg, sec, price, vol, sig, lot) in _OTHER.items(): META[n] = dict(segment=seg, sector=sec, price=price, vol=vol, sigma=sig, lot=lot)
CORE = {"MCX": ["CRUDEOIL", "GOLD", "SILVER", "NATURALGAS", "COPPER"], "CDS": ["USDINR", "EURINR", "GBPINR"]}

def listing(segment):
    """segment: NSE_EQ | MCX | CDS -> list of symbols."""
    if segment == "NSE_EQ": return [n for n, m in META.items() if m["segment"] == "NSE_EQ"]
    return CORE.get(segment, []) + [n for n, m in META.items() if m["segment"] == segment]

def search(q, segment=None, limit=60):
    q = (q or "").upper(); out = []
    segs = [segment] if segment else ["NSE_EQ", "MCX", "CDS"]
    for sg in segs:
        for s in listing(sg):
            if q in s: out.append(dict(symbol=s, segment=sg, sector=META.get(s, {}).get("sector", "")))
            if len(out) >= limit: return out
    return out

def counts(): return {sg: len(listing(sg)) for sg in ("NSE_EQ", "MCX", "CDS")}

# ---- LIVE hook (not tested; needs your broker login). Flattrade/Shoonya style scrip master ----
LIVE_URLS = {"NSE_EQ": "https://api.shoonya.com/NSE_symbols.txt.zip", "MCX": "https://api.shoonya.com/MCX_symbols.txt.zip", "CDS": "https://api.shoonya.com/CDS_symbols.txt.zip"}
def fetch_live_master(segment):
    import requests
    url = config.env("SCRIPMASTER_" + segment, LIVE_URLS[segment])
    z = zipfile.ZipFile(io.BytesIO(requests.get(url, timeout=30).content)); txt = z.read(z.namelist()[0]).decode("utf-8", "ignore")
    rows = list(csv.DictReader(io.StringIO(txt))); out = []
    for r in rows:
        ts = r.get("TradingSymbol") or r.get("Tradingsymbol") or ""
        if segment == "NSE_EQ" and ts.endswith("-EQ"): out.append(ts[:-3])
        elif segment != "NSE_EQ" and (r.get("Instrument") or "").startswith(("FUT", "OPT")) is False: out.append(ts)
    return sorted(set(out))
