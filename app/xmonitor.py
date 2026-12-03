"""X (Twitter) monitor: default @realDonaldTrump + user handles. Keyword sentiment analysis -> impact on equities / crude / gold / USD.
DEMO mode shows clearly-labelled SIMULATED sample posts (paraphrased topics, not real quotes). LIVE mode uses the X API v2 if X_BEARER_TOKEN is set (untested)."""
import re, time, random, collections, datetime as dt, threading
from . import config, store
from .market import _rng

LEVELS = ["Extremely Bearish", "Bearish", "Neutral", "Bullish", "Extremely Bullish"]
def five(s): return LEVELS[4] if s >= 60 else LEVELS[3] if s >= 20 else LEVELS[2] if s > -20 else LEVELS[1] if s > -60 else LEVELS[0]

# keyword -> impact on (equities, crude, gold, usd), -100..100
LEX = [
    (r"\btariffs?\b|\bduty\b|\bduties\b", dict(eq=-30, crude=-10, gold=15, usd=10), "tariffs"), (r"\btrade deal\b|\bdeal (reached|signed|done)\b|\bagreement\b", dict(eq=30, crude=10, gold=-10, usd=-5), "trade deal"),
    (r"\bsanction(s|ed)?\b", dict(eq=-10, crude=35, gold=10, usd=5), "sanctions"), (r"\bdrill\b|\bdrilling\b|\bproduction\b|\benergy dominance\b|\bmore oil\b", dict(eq=5, crude=-35, gold=0, usd=0), "oil supply up"),
    (r"\bopec\b.*\b(cut|cuts|reduce)", dict(eq=-5, crude=40, gold=0, usd=0), "OPEC cut"), (r"\bopec\b.*\b(raise|increase|boost)", dict(eq=5, crude=-40, gold=0, usd=0), "OPEC increase"),
    (r"\brate cut|lower (interest )?rates\b|\bcut rates\b", dict(eq=35, crude=10, gold=25, usd=-25), "rate cut"), (r"\brate hike|raise (interest )?rates\b|\bhigher rates\b", dict(eq=-30, crude=-10, gold=-15, usd=25), "rate hike"),
    (r"\bwar\b|\battack\b|\bmissile\b|\bstrike on\b|\bmilitary\b|\binvasion\b", dict(eq=-35, crude=40, gold=40, usd=10), "conflict"), (r"\bceasefire\b|\bpeace\b|\btruce\b", dict(eq=30, crude=-30, gold=-25, usd=-5), "peace / ceasefire"),
    (r"\brecord high\b|\bstock market\b.*\b(up|great|high)", dict(eq=25, crude=0, gold=-5, usd=0), "markets strong"), (r"\bcrash\b|\brecession\b|\bcollapse\b|\bcrisis\b", dict(eq=-40, crude=-20, gold=30, usd=10), "recession fear"),
    (r"\bchina\b", dict(eq=-5, crude=0, gold=0, usd=0), "china"), (r"\bdollar\b.*\b(weak|down)", dict(eq=10, crude=10, gold=20, usd=-30), "weak dollar"), (r"\bdollar\b.*\b(strong|up)", dict(eq=-10, crude=-10, gold=-20, usd=30), "strong dollar"),
    (r"\bstimulus\b|\btax cut", dict(eq=30, crude=10, gold=0, usd=-5), "stimulus / tax cut"), (r"\binflation\b", dict(eq=-15, crude=5, gold=15, usd=5), "inflation"),
]
DEFAULT = [dict(handle="realDonaldTrump", enabled=True, default=True, note="Default monitor: US policy, tariffs, energy, sanctions")]

def analyze(text):
    t = (text or "").lower(); tot = dict(eq=0, crude=0, gold=0, usd=0); tags = []
    for pat, imp, tag in LEX:
        if re.search(pat, t):
            tags.append(tag)
            for k, v in imp.items(): tot[k] += v
    tot = {k: max(-100, min(100, v)) for k, v in tot.items()}
    overall = tot["eq"]; ev = [dict(asset=n, score=tot[k], level=five(tot[k])) for k, n in (("eq", "Equities (Nifty / US)"), ("crude", "Crude oil"), ("gold", "Gold"), ("usd", "US dollar"))]
    imp = max(abs(v) for v in tot.values()) if tags else 0
    return dict(score=overall, level=five(overall), tags=tags, impacts=ev, impact="High" if imp >= 50 else "Medium" if imp >= 25 else "Low" if tags else "None",
                summary=("Mentions: " + ", ".join(tags)) if tags else "No market-moving keywords found")

TOPICS = [  # synthetic topic descriptions (NOT quotes)
    "Announces new import tariffs on a group of countries", "Says a trade deal with a major partner is close to being signed", "Calls for lower interest rates from the central bank", "Pushes for more domestic oil drilling and energy production",
    "Threatens fresh sanctions on an oil-producing country", "Comments that stock markets are at a record high", "Warns of a possible recession if policies are not changed", "Mentions a military attack and rising tensions in the Middle East",
    "Talks about a ceasefire and peace talks", "Says the dollar is too strong for exporters", "Announces a tax cut and stimulus plan", "Criticises inflation numbers", "Comments on China trade and tariffs", "Congratulates a company on a new factory (no market impact)",
]

class XMonitor:
    def __init__(self):
        self.handles = config.load_json("x_handles.json", DEFAULT)
        if not any(h.get("default") for h in self.handles): self.handles = DEFAULT + [h for h in self.handles if not h.get("default")]
        self.feed = collections.deque(maxlen=250); self.lock = threading.RLock(); self.tick_n = 0; self.status = dict(last=None, mode=config.MODE, note="")
        self.poll(initial=True)

    def save(self, handles):
        clean = []
        for h in handles:
            hd = re.sub(r"[^A-Za-z0-9_]", "", (h.get("handle") or "").lstrip("@"))[:15]
            if hd: clean.append(dict(handle=hd, enabled=bool(h.get("enabled", True)), default=hd.lower() == "realdonaldtrump", note=(h.get("note") or "")[:120]))
        if not any(h["default"] for h in clean): clean = DEFAULT + clean          # the default monitor is always kept
        self.handles = clean; config.save_json("x_handles.json", clean); return clean

    def _demo_post(self, handle, k):
        r = _rng("xdemo", handle, k); topic = TOPICS[r.randrange(len(TOPICS))]
        return dict(handle=handle, time=dt.datetime.now().strftime("%H:%M:%S"), text=f"[SIMULATED SAMPLE] {topic}", simulated=True, url="")

    def _live_posts(self, handle):   # LIVE hook (untested): X API v2 needs a paid bearer token
        import requests
        tok = config.env("X_BEARER_TOKEN"); H = {"Authorization": "Bearer " + tok}
        uid = requests.get(f"https://api.twitter.com/2/users/by/username/{handle}", headers=H, timeout=15).json()["data"]["id"]
        j = requests.get(f"https://api.twitter.com/2/users/{uid}/tweets?max_results=5&tweet.fields=created_at", headers=H, timeout=15).json()
        return [dict(handle=handle, time=t.get("created_at", "")[11:19], text=t["text"], simulated=False, url=f"https://x.com/{handle}/status/{t['id']}", id=t["id"]) for t in j.get("data", [])]

    def poll(self, initial=False):
        with self.lock:
            self.tick_n += 1; new = []
            for h in self.handles:
                if not h["enabled"]: continue
                try:
                    if config.MODE == "LIVE" and config.env("X_BEARER_TOKEN"):
                        seen = {p.get("id") for p in self.feed}; ps = [p for p in self._live_posts(h["handle"]) if p["id"] not in seen]; self.status["note"] = "live X API"
                    else:
                        r = _rng("xcad", h["handle"], self.tick_n)
                        ps = [self._demo_post(h["handle"], self.tick_n * 7 + i) for i in range(3 if initial else (1 if r.random() < .35 else 0))]; self.status["note"] = "simulated sample posts (set MODE=LIVE and X_BEARER_TOKEN for real posts)"
                except Exception as e: ps = []; self.status["note"] = "X fetch failed: " + str(e)[:80]
                for p in ps:
                    p.update(analysis=analyze(p["text"])); self.feed.appendleft(p); new.append(p)
            self.status["last"] = dt.datetime.now().strftime("%H:%M:%S"); return new

    def snapshot(self):
        with self.lock:
            feed = list(self.feed)[:60]; per = {}
            for h in self.handles:
                ps = [p for p in feed if p["handle"] == h["handle"]][:10]; s = sum(p["analysis"]["score"] for p in ps) / len(ps) if ps else 0
                per[h["handle"]] = dict(score=round(s), level=five(s), posts=len(ps))
            allsc = sum(p["analysis"]["score"] for p in feed[:20]) / max(1, len(feed[:20]))
            assets = {}
            for k in ("Equities (Nifty / US)", "Crude oil", "Gold", "US dollar"):
                vals = [i["score"] for p in feed[:20] for i in p["analysis"]["impacts"] if i["asset"] == k]; sc = sum(vals) / max(1, len(vals)); assets[k] = dict(score=round(sc), level=five(sc))
            return dict(handles=self.handles, feed=feed, per_handle=per, overall=dict(score=round(allsc), level=five(allsc)), assets=assets, status=self.status)

    def bias_for(self, symbol_kind):
        s = self.snapshot()["assets"]; k = {"crude": "Crude oil", "gold": "Gold", "usd": "US dollar"}.get(symbol_kind, "Equities (Nifty / US)"); return s[k]["score"]
