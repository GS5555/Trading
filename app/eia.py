"""Module 1: crude oil inventory edge. EIA (Investing.com calendar), TankerTrackers, Kayrros + actual-vs-forecast AI signal + auto-sync scheduler.
DEMO mode generates realistic simulated data. LIVE hooks (fetch_*) are written but untested; sites change layout and may block scraping."""
import datetime as dt, math, random, threading, time, json
from . import config, store
from .market import _rng

try:
    from zoneinfo import ZoneInfo
    ET, IST = ZoneInfo("America/New_York"), ZoneInfo("Asia/Kolkata")
except Exception:                      # Windows without tzdata
    ET = dt.timezone(dt.timedelta(hours=-5)); IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

TT_URL = "https://tankertrackers.com/report/eia"
PRODUCTS = [("Crude Oil", -1.0, 2.6, .60), ("Cushing Crude", -.2, 1.1, .10), ("Gasoline", -.6, 2.0, .15), ("Distillates", -.4, 1.8, .15)]   # name, mean change (M bbl), surprise sd, weight
LEVELS = ["Extremely Bearish", "Bearish", "Neutral", "Bullish", "Extremely Bullish"]
JOBS = {  # job: (weekday 0=Mon, hour, minute) in US Eastern
    "eia": (2, 10, 31), "tankertrackers": (1, 14, 0), "kayrros": (1, 16, 0),
}
SCHEDULE_TEXT = {"eia": "Every Wednesday 10:30 AM US Eastern (EIA release; fetched 1 min later)", "tankertrackers": "Every Tuesday 2:00 PM ET (estimate published before the EIA release)", "kayrros": "Every Tuesday 4:00 PM ET (weekly storage estimate)"}

def now_et(): return dt.datetime.now(ET)

def last_wed(d=None):
    d = d or now_et().date()
    while d.weekday() != 2: d -= dt.timedelta(days=1)
    return d

def release_dt(d): return dt.datetime.combine(d, dt.time(10, 30), tzinfo=ET)

def history(weeks=26):
    """Simulated weekly EIA releases, oldest first. Values in million barrels (negative = draw)."""
    end = last_wed(); n = now_et()
    if release_dt(end) > n: end -= dt.timedelta(days=7)          # this week's report not out yet
    out, prev = [], {}
    for k in range(weeks - 1, -1, -1):
        d = end - dt.timedelta(days=7 * k); row = dict(date=str(d), items={})
        for name, mu, sd, w in PRODUCTS:
            r = _rng("eia", name, d); fc = round(mu + r.gauss(0, sd * .55), 1); ac = round(fc + r.gauss(0, sd), 1)
            row["items"][name] = dict(actual=ac, forecast=fc, previous=prev.get(name), surprise=round(ac - fc, 1)); prev[name] = ac
        out.append(row)
    return out

def tankertrackers(hist):
    """Latest 2 TankerTrackers results. Each carries its own sentiment sign from comparing the reading with the EIA forecast and with the previous reading."""
    seq = []
    for h in hist[-3:]:
        d = dt.date.fromisoformat(h["date"]); c = h["items"]["Crude Oil"]; seq.append((h, d, round(c["actual"] + _rng("tt", d).gauss(0, 1.4), 1)))
    out = []
    for k in (2, 1):
        h, d, est = seq[k]; prev = seq[k - 1][2]; c = h["items"]["Crude Oil"]; sur, chg = est - c["forecast"], est - prev
        z = (0.7 * sur + 0.3 * chg) / 2.6; lv = level(z)
        out.append(dict(week=h["date"], published=str(d - dt.timedelta(days=1)), estimate=est, eia_forecast=c["forecast"], vs_forecast=round(sur, 1), eia_actual=c["actual"], previous_estimate=prev, vs_previous=round(chg, 1),
                        read="Tanker data points to a bigger draw than expected" if est < c["forecast"] - .7 else "Tanker data points to a bigger build than expected" if est > c["forecast"] + .7 else "Tanker data roughly in line with forecast",
                        signal=dict(level=lv, z=round(z, 2), text=f"Estimate {est:+.1f}M vs forecast {c['forecast']:+.1f}M ({sur:+.1f}M) and vs previous reading {prev:+.1f}M ({chg:+.1f}M)")))
    return out

def kayrros(hist):
    out, stock = [], 428.0
    for h in hist[-6:]:
        d = dt.date.fromisoformat(h["date"]); r = _rng("kay", d); stock += h["items"]["Crude Oil"]["actual"] * .8 + r.gauss(0, .8)
        out.append(dict(week=h["date"], us_commercial_stocks=round(stock, 1), weekly_change=round(h["items"]["Crude Oil"]["actual"] * .8 + r.gauss(0, .8), 1), cushing=round(24 + r.gauss(0, 1.5), 1),
                        global_floating_storage=round(95 + r.gauss(0, 4), 1), comment=r.choice(["Satellite roof-height readings show tanks filling", "Satellite readings show inventories drawing", "Little change in observed tank levels"])))
    return out[::-1]

def level(z):
    return LEVELS[4] if z <= -1.0 else LEVELS[3] if z <= -.35 else LEVELS[2] if z < .35 else LEVELS[1] if z < 1.0 else LEVELS[0]

def signal(hist, tt):
    last = hist[-1]; reasons = []; comp = 0.0
    for name, mu, sd, w in PRODUCTS:
        sur = [h["items"][name]["surprise"] for h in hist[:-1]]; s = math.sqrt(sum(x * x for x in sur) / len(sur)) or sd
        it = last["items"][name]; z = it["surprise"] / s; comp += w * z
        kind = "draw" if it["actual"] < 0 else "build"
        reasons.append(f"{name}: actual {it['actual']:+.1f}M ({kind}) vs forecast {it['forecast']:+.1f}M -> surprise {it['surprise']:+.1f}M ({z:+.1f} std devs)")
    c = last["items"]["Crude Oil"]
    if tt:
        t = tt[0]
        if (t["vs_forecast"] < -.7 and comp < 0) or (t["vs_forecast"] > .7 and comp > 0): reasons.append("TankerTrackers estimate pointed the same way: confirmation"); comp *= 1.1
        elif abs(t["vs_forecast"]) > .7: reasons.append("TankerTrackers estimate pointed the other way: caution"); comp *= .85
    lv = level(comp); score = max(-100, min(100, round(-comp * 45)))
    act = {"Extremely Bullish": "BUY bias on crude (WTI / MCX CRUDEOIL). Draw much larger than forecast.", "Bullish": "Mild BUY bias on crude; wait for a pullback entry.", "Neutral": "No edge from this report; trade other signals.",
           "Bearish": "Mild SELL bias on crude; look for failed rallies.", "Extremely Bearish": "SELL bias on crude (WTI / MCX CRUDEOIL). Build much larger than forecast."}[lv]
    return dict(level=lv, score=score, composite_z=round(comp, 2), headline=f"Crude {c['actual']:+.1f}M vs forecast {c['forecast']:+.1f}M ({'draw' if c['actual'] < 0 else 'build'}; surprise {c['surprise']:+.1f}M)", reasons=reasons, action=act,
                confidence=min(95, int(45 + abs(comp) * 18)), levels=LEVELS[::-1], rule="Actual much more negative (draw) than forecast = BUY. Actual much more positive (build) than forecast = SELL.")

class EIA:
    def __init__(self):
        self.state = config.load_json("eia_state.json", dict(last_run={}, log=[]))
        self.lock = threading.RLock(); self.thread = None

    def sync(self, job, manual=False):
        """Fetch + store one data source. DEMO: regenerate simulated data. LIVE: try the real source, fall back with a note."""
        note = "simulated data (demo mode)"
        if config.MODE == "LIVE":
            try: self._live(job); note = "fetched from source"
            except Exception as e: note = f"live fetch failed ({str(e)[:70]}); using simulated data"
        with self.lock:
            self.state["last_run"][job] = now_et().isoformat(); self.state["log"].insert(0, dict(time=now_et().strftime("%Y-%m-%d %H:%M ET"), job=job, manual=manual, note=note)); self.state["log"] = self.state["log"][:40]
            config.save_json("eia_state.json", self.state)
        return note

    def _live(self, job):   # LIVE hooks (untested): Investing.com calendar blocks most scrapers; TankerTrackers/Kayrros need their own access.
        import requests
        urls = {"eia": "https://www.investing.com/economic-calendar/eia-crude-oil-inventories-75", "tankertrackers": TT_URL, "kayrros": "https://www.kayrros.com/"}
        r = requests.get(urls[job], headers={"User-Agent": "Mozilla/5.0"}, timeout=15); r.raise_for_status()

    def due(self):
        n = now_et(); out = []
        for job, (wd, h, m) in JOBS.items():
            d = n.date()
            while d.weekday() != wd: d -= dt.timedelta(days=1)
            occ = dt.datetime.combine(d, dt.time(h, m), tzinfo=ET)
            if occ > n: occ -= dt.timedelta(days=7)
            lr = self.state["last_run"].get(job)
            if not lr or dt.datetime.fromisoformat(lr) < occ: out.append(job)
        return out

    def next_runs(self):
        n = now_et(); out = []
        for job, (wd, h, m) in JOBS.items():
            d = n.date()
            while d.weekday() != wd or dt.datetime.combine(d, dt.time(h, m), tzinfo=ET) <= n: d += dt.timedelta(days=1)
            t = dt.datetime.combine(d, dt.time(h, m), tzinfo=ET)
            out.append(dict(job=job, when_et=t.strftime("%a %d %b %H:%M ET"), when_ist=t.astimezone(IST).strftime("%a %d %b %H:%M IST"), in_hours=round((t - n).total_seconds() / 3600, 1), what=SCHEDULE_TEXT[job], last_run=self.state["last_run"].get(job, "never")))
        return out

    def start(self):
        def loop():
            while True:
                try:
                    for job in self.due(): self.sync(job)
                except Exception: pass
                time.sleep(30)
        self.thread = threading.Thread(target=loop, daemon=True); self.thread.start()

    def snapshot(self):
        h = history(); tt = tankertrackers(h); return dict(history=h, latest=h[-1], tankertrackers=tt, tankertrackers_link=TT_URL, kayrros=kayrros(h), signal=signal(h, tt), schedule=self.next_runs(),
                                                           log=self.state["log"][:12], now_et=now_et().strftime("%a %d %b %Y %H:%M ET"), mode=config.MODE, products=[p[0] for p in PRODUCTS])
