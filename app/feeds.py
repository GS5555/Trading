"""Demo news, X (Twitter) posts, event calendar, global/commodity feeds.
In LIVE mode the same functions would call Alpha Vantage / Finnhub / RSS / X API (hooks marked LIVE)."""
import datetime as dt, random
from .market import _rng

NEWS_T = [
 ("RBI keeps repo rate unchanged; signals data-dependent stance", "Banks", 0, "RBI"), ("Crude oil jumps as OPEC+ hints at deeper output cut", "Energy", 1, "OPEC"),
 ("IT majors win large deal pipeline; deal wins up QoQ", "IT", 1, "Mint"), ("FIIs net sellers for third straight session", "Index", -1, "Moneycontrol"),
 ("Auto sales beat estimates in festive month", "Auto", 1, "ET"), ("SEBI tightens F&O norms for retail traders", "Index", -1, "SEBI"),
 ("US Fed minutes point to slower rate cuts", "Global", -1, "Reuters"), ("Gold hits fresh high on safe-haven demand", "Commodity", 1, "Reuters"),
 ("Steel prices soften on weak China demand", "Metals", -1, "Bloomberg"), ("Pharma exports see strong US generics growth", "Pharma", 1, "BS"),
 ("Rupee weakens past 84.5 on dollar strength", "Currency", -1, "Reuters"), ("Natural gas rallies on cold-weather forecasts", "Commodity", 1, "EIA"),
 ("Government announces capex push for infrastructure", "Infra", 1, "PIB"), ("Bank credit growth slows to multi-month low", "Banks", -1, "RBI"),
]
TWEET_T = [
 ("@OPECSecretariat", "OPEC", "Joint Ministerial Monitoring Committee to review market conditions at next meeting.", 0, "Energy"),
 ("@RBI", "Regulator", "Governor to address the media after the Monetary Policy Committee meeting.", 0, "Banks"),
 ("@SEBI_India", "Regulator", "Consultation paper issued on revised margin norms for derivatives.", -1, "Index"),
 ("@NSEIndia", "Exchange", "Revised lot sizes for index derivatives effective next series.", 0, "Index"),
 ("@PMOIndia", "Government", "Cabinet approves new infrastructure package.", 1, "Infra"),
 ("@zerodhaonline", "Broker", "Markets update: heavy call writing seen at higher strikes.", 0, "Index"),
 ("@FederalReserve", "Central bank", "FOMC statement: committee remains attentive to inflation risks.", -1, "Global"),
 ("@DeItaone", "News", "*CRUDE OIL FUTURES RISE AFTER EIA SHOWS DRAWDOWN IN STOCKS", 1, "Energy"),
 ("@MCXIndia", "Exchange", "New contract month launched for Crude Oil and Natural Gas.", 0, "Commodity"),
 ("@upstox", "Broker", "Option writers active near 24,600 and 24,700 strikes.", 0, "Index"),
]

def news(now=None, n=12):
    now = now or dt.datetime.now(); r = _rng("news", now.strftime("%Y%m%d%H"))
    items = []
    for i in range(n):
        h, sec, sent, src = NEWS_T[(i + r.randint(0, 5)) % len(NEWS_T)]
        t = now - dt.timedelta(minutes=i * r.randint(6, 25))
        items.append(dict(time=t.strftime("%H:%M"), headline=h, sector=sec, sentiment=sent, source=src, important=abs(sent) == 1 and r.random() < .4))
    return items

def tweets(now=None, n=10):
    now = now or dt.datetime.now(); r = _rng("tw", now.strftime("%Y%m%d%H"))
    items = []
    for i in range(n):
        h, kind, text, sent, sec = TWEET_T[(i + r.randint(0, 4)) % len(TWEET_T)]
        items.append(dict(time=(now - dt.timedelta(minutes=i * r.randint(4, 18))).strftime("%H:%M"), handle=h, kind=kind, text=text,
                          sentiment=sent, sector=sec, important=kind in ("OPEC", "Regulator", "Central bank", "Government")))
    return items

SEV = {"High": "#e5575a", "Medium": "#f2a33a", "Low": "#6aa7d8"}

def events(now=None):
    """Demo event calendar anchored to 'now' so there is always something upcoming."""
    now = now or dt.datetime.now(); d0 = now.replace(second=0, microsecond=0)
    def at(days, h, m): return (d0 + dt.timedelta(days=days)).replace(hour=h, minute=m)
    E = [
     (at(0, 14, 30) if now.hour < 14 else at(1, 11, 0), "India", "RBI Monetary Policy decision", "High", ["Banks", "Index"], "Rates, banking stocks, rupee"),
     (at(0, 19, 0), "US", "US CPI inflation (YoY)", "High", ["Global", "Index", "Currency"], "USD, gold, global risk sentiment"),
     (at(1, 20, 0), "US", "FOMC rate decision + press conference", "High", ["Global", "Index", "Currency", "Commodity"], "All global markets"),
     (at(1, 20, 0), "US", "EIA crude oil inventories", "Medium", ["Energy", "Commodity"], "Crude oil, ONGC, RELIANCE"),
     (at(2, 17, 30), "OPEC", "OPEC+ ministerial meeting", "High", ["Energy", "Commodity"], "Crude oil, natural gas"),
     (at(2, 11, 0), "India", "India CPI inflation data", "Medium", ["Banks", "Index"], "Rates-sensitive sectors"),
     (at(3, 19, 0), "US", "US Non-Farm Payrolls", "High", ["Global", "Commodity", "Currency"], "Gold, USDINR, indices"),
     (at(3, 15, 0), "India", "Weekly index expiry day", "Medium", ["Index"], "NIFTY / BANKNIFTY option premiums"),
     (at(4, 16, 0), "India", "TCS quarterly results", "Medium", ["IT"], "TCS, IT index"),
     (at(5, 11, 0), "India", "Union Budget / policy announcement (demo)", "High", ["Index", "Infra", "Banks"], "Broad market"),
     (at(-1, 17, 0), "US", "US PPI data (released)", "Low", ["Global"], "USD"),
    ]
    out = []
    for t, region, title, sev, sectors, impact in sorted(E, key=lambda x: x[0]):
        hrs = (t - now).total_seconds() / 3600
        out.append(dict(datetime=t.strftime("%Y-%m-%d %H:%M"), region=region, title=title, severity=sev, color=SEV[sev],
                        sectors=sectors, impact=impact, hours_away=round(hrs, 1), advice=event_advice(sev, hrs)))
    return out

def event_advice(sev, hrs):
    """Enter / avoid / hold / exit guidance around an event."""
    if hrs < -2: return dict(action="NORMAL", text="Event is over; trade normally, expect volatility to fade.")
    if -2 <= hrs < 0: return dict(action="WAIT", text="Event just declared. Wait 15-30 min for the spike to settle; do not chase the first move.")
    if sev == "High":
        if hrs <= 1: return dict(action="EXIT / AVOID", text="High-impact event within 1 hour: exit scalps and short-option positions, no fresh entries (long or short).")
        if hrs <= 6: return dict(action="HOLD WITH HEDGE", text="Event later today: keep only hedged positions (spreads / protective options) and tighten stops.")
        if hrs <= 24: return dict(action="REDUCE SIZE", text="Event within a day: smaller position size; avoid naked short options.")
        return dict(action="NORMAL", text="Event is more than a day away; plan ahead, no action needed yet.")
    if sev == "Medium":
        if hrs <= 1: return dict(action="AVOID NEW", text="Medium-impact event soon: avoid fresh entries in affected sectors.")
        return dict(action="NORMAL", text="Trade normally; watch affected sectors around the event time.")
    return dict(action="NORMAL", text="Low impact. Trade normally.")

def next_high_event(now=None):
    for e in events(now):
        if e["severity"] == "High" and e["hours_away"] > -2: return e
    return None
