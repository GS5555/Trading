"""Agent folders: every agent has its own folder (agent_folders/<id>/agent.json + README.md [+ agent.py]).
Built-in agents are described there (role, goal, tasks, skills) and can be switched on/off. You can add your own agents:
 - 'skills' mode: pick skills (technical, OI, news, X sentiment, EIA ...) and the agent combines them, no code needed.
 - 'code' mode: write agent.py with run(ctx, symbol) for anything else (runs on your PC, only add code you trust).
Optional CrewAI bridge: crewai_adapter.py builds a CrewAI crew from these folders if crewai + an LLM key are installed (untested here)."""
import json, re, shutil, time, importlib.util, datetime as dt, traceback
from . import config, store

FOLDER = config.ROOT / "agent_folders"

# ---------- skills library ----------
def _sk(fn, desc): return (fn, desc)
def _tech(b, s): r = b.technical_head(s); return r["score"], r["reasons"]
def _insight(b, s): r = b.stock_insight(s); return r["overall"]["score"], [r["summary"]] + r["intraday"]["reasons"][:2]
def _oi(b, s): r = b.stock_insight(s)["oi"]; return (r["score"], r["reasons"][:4]) if r.get("available") else (0, ["No option chain"])
def _news(b, s): r = b.news_bot(s); return r["score"], r["reasons"][:3]
def _xs(b, s):
    k = "crude" if "CRUDE" in s.upper() or s.upper() in ("WTI_SIM", "BRENT_SIM", "USOIL", "WTIOIL", "BRENTOIL") else "gold" if "GOLD" in s.upper() else "usd" if "USD" in s.upper() else "eq"; v = b.xmon.bias_for(k) if b.xmon else 0; return v, [f"X monitor sentiment for this asset: {v}"]
def _flow(b, s): r = b.orderbook(s); return r["score"], r["reasons"]
def _eia(b, s):
    if not b.eia or not any(x in s.upper() for x in ("CRUDE", "WTI", "BRENT", "USOIL")): return 0, ["Not a crude instrument"]
    g = b.eia.snapshot()["signal"]; return g["score"], [g["level"] + ": " + g["headline"]]
def _vol(b, s):
    try: v = b.w.variables(s)[1]["vol_rel"]; return (25 if v >= 3 else 0), [f"Volume {v}x normal"]
    except Exception: return 0, ["No volume data"]
def _rsi(b, s): st = b.stats(s); r = st["rsi"] or 50; return (30 if r < 30 else -30 if r > 70 else 0), [f"RSI {r:.0f}"]
SKILLS = {
    "technical_trend": _sk(_tech, "Trend, RSI, breakouts, VWAP (Technical head)"), "stock_insight": _sk(_insight, "Full per-stock insight (intraday + daily + OI)"), "oi_analysis": _sk(_oi, "Option chain: PCR, OI walls, change in OI, buildup"),
    "news_sentiment": _sk(_news, "News tone for the symbol's sector"), "x_sentiment": _sk(_xs, "X handle monitor sentiment for the asset"), "order_flow": _sk(_flow, "Buyers vs sellers and buildup"),
    "eia_inventory": _sk(_eia, "EIA crude inventory surprise (crude symbols only)"), "volume_surge": _sk(_vol, "Volume vs normal"), "rsi_extremes": _sk(_rsi, "RSI overbought / oversold"),
}

# ---------- built-in agent descriptions ----------
B = {
 "ceo": ("Tier 1", "CEO Decision-Maker", "Make the final BUY / SELL / HOLD / SKIP / EXIT call with position size, stop and target.", "A disciplined portfolio manager who never breaks the risk rules.",
         ["Collect reports from all department heads", "Weigh conflicting signals using learned department weights", "Apply vetoes (high-impact event, circuit, manipulation, kill switch)", "Size the position from risk % and ATR stop", "Log the decision with reasoning"], ["risk guard", "position sizing"]),
 "tech": ("Tier 2", "Derivatives & Technical Analysis Head", "Turn price structure, indicators, option chain and Greeks into one technical score.", "A veteran derivatives trader.", ["Check 5-min and 15-min trend", "Read RSI, VWAP, breakouts", "Ask the Strike-Selector bot for the best option"], ["technical_trend", "oi_analysis"]),
 "newshead": ("Tier 2", "News, Tweets & Event Intelligence Head", "Combine news, official posts, X monitor and scheduled events; veto entries before high-impact events.", "A news-desk editor with a risk officer's caution.", ["Read news bot, X bot and event bot", "Raise a VETO if a high-impact event is within 1 hour"], ["news_sentiment", "x_sentiment"]),
 "flow": ("Tier 2", "Market Sentiment & Order-Flow Head", "Judge who is in control: buyers or sellers, and whether the move is genuine.", "A tape reader.", ["Read order-book bot", "Run the cross-market comparator for commodities", "Run the manipulation auditor", "Add EIA inventory signal for crude"], ["order_flow", "eia_inventory"]),
 "rnd": ("Tier 2", "R&D & Strategy Lab Head", "Back-test the strategy library on the symbol and report the best one and whether it is signalling.", "A quant researcher.", ["Back-test every ready-made strategy", "Rank by expectancy", "Report current signal of the best one"], []),
 "scanner": ("Tier 3", "Stock & Options Scanner", "Find trade candidates across all stocks and futures.", "A screener that never sleeps.", ["Scan trend, breakouts, RSI, volume, imbalance", "Rank candidates by score"], ["technical_trend", "volume_surge"]),
 "strike": ("Tier 3", "Option Chain & Greeks Strike-Selector", "Recommend the best strike using OI, change in OI, IV and Greeks.", "An options specialist.", ["Read PCR, max pain, OI walls", "Compare ITM / ATM / OTM IV", "Pick strike near delta 0.45"], ["oi_analysis"]),
 "orderbook": ("Tier 3", "Order-Book & Buildup Bot", "Track buyers vs sellers and long/short buildup and unwinding.", "A depth watcher.", ["Compute imbalance", "Classify buildup"], ["order_flow"]),
 "news": ("Tier 3", "News Reader Bot", "Read headlines and score their tone.", "A news reader.", ["Fetch headlines", "Score tone by sector"], ["news_sentiment"]),
 "tweets": ("Tier 3", "X & Institutional Tracker Bot", "Follow OPEC, regulators, governments, brokers and your monitored X handles.", "A social-media analyst.", ["Read posts", "Highlight important ones"], ["x_sentiment"]),
 "events": ("Tier 3", "Event Calendar Bot", "Track India and global events and advise enter / avoid / hold / exit.", "A calendar keeper.", ["List upcoming events", "Raise entry veto before high-impact events"], []),
 "us": ("Tier 3", "US Commodities / Forex / CFD Bot", "Watch US and global benchmarks.", "A global macro desk.", ["Read WTI, Brent, gold, silver, natural gas, EURUSD, USDINR"], []),
 "india": ("Tier 3", "MCX & NSE Commodity / Currency Bot", "Watch MCX commodities and NSE currency futures.", "A domestic commodity desk.", ["Read MCX and CDS prices"], []),
 "compare": ("Tier 3", "Cross-Market Comparator Bot", "Compare MCX with global price x USDINR and flag divergence.", "An arbitrage watcher.", ["Compute ratio z-score", "Flag divergence / confirmation"], []),
 "auditor": ("Tier 3", "Watchlist Signal & Manipulation Auditor", "Judge each filtered signal: BUY / DO NOT BUY / WATCH.", "A suspicious auditor.", ["Check circuits, depth walls, volume, delivery, follow-through"], []),
 "mistake": ("Tier 3", "Mistake-Learning & Self-Evolution Bot", "Learn from losses and errors, update rules, write plain-language journal.", "A coach.", ["Review losing trades", "Adjust weights and thresholds", "Write lesson"], []),
 "stockbot": ("Tier 3", "Stock Insight Bot", "For every chart: analyse chart, option data and OI change (intraday and daily) and recommend Extremely Bullish / Bullish / Neutral / Bearish / Extremely Bearish.", "A per-stock analyst assigned to every chart.", ["Score intraday and daily trend", "Score PCR, OI walls, change in OI, buildup", "Combine into one recommendation"], ["stock_insight"]),
 "eia": ("Tier 3", "EIA Crude Inventory Agent", "Compare EIA actual vs forecast, add TankerTrackers and Kayrros, and give a crude bias.", "An oil-inventory specialist.", ["Sync EIA / TankerTrackers / Kayrros on schedule", "Compute surprise and signal"], ["eia_inventory"]),
 "xmon": ("Tier 3", "X Sentiment Agent", "Monitor @realDonaldTrump (default) and your custom handles; estimate market impact on equities, crude, gold and USD.", "A policy-news analyst.", ["Poll handles", "Analyse keywords", "Report sentiment"], ["x_sentiment"]),
}
SK2KEY = {"CEO": "ceo", "Derivatives & Technical Head": "tech", "News/Event Head": "newshead", "Sentiment & Order-Flow Head": "flow", "R&D Head": "rnd", "Scanner": "scanner",
          "Option Chain & Greeks Strike-Selector": "strike", "Order-Book & Buildup Bot": "orderbook", "News Reader Bot": "news", "X & Institutional Tracker Bot": "tweets", "Event Calendar Bot": "events",
          "US Bot": "us", "India Bot": "india", "Cross-Market Comparator Bot": "compare", "Auditor": "auditor", "Mistake Bot": "mistake", "Stock Insight Bot": "stockbot", "EIA Agent": "eia", "X Agent": "xmon"}
TEMPLATE_PY = '''"""Custom agent code. Return a dict: {"score": -100..100, "reasons": ["..."]}.
ctx gives you: ctx.quote(sym), ctx.candles(sym, tf, n), ctx.skill(name, sym) -> (score, reasons), ctx.brain (everything).
Orders must go through ctx.brain.router.place(...) so the risk limits apply."""

def run(ctx, symbol):
    score, reasons = ctx.skill("technical_trend", symbol)
    q = ctx.quote(symbol)
    reasons.append(f"Price {q['ltp']}")
    return {"score": score, "reasons": reasons}
'''

class Ctx:
    def __init__(self, brain): self.brain = brain
    def quote(self, s): return self.brain.m.quote(s)
    def candles(self, s, tf="5m", n=200): return self.brain.m.candles_tf(s, tf, n)
    def skill(self, name, s): return SKILLS[name][0](self.brain, s)

class Kit:
    def __init__(self, brain):
        self.brain = brain; self.results = {}; self.last = {}; FOLDER.mkdir(exist_ok=True); self.ensure()
    def ensure(self):
        for key, (tier, name, goal, back, tasks, skills) in B.items():
            d = FOLDER / key
            if not (d / "agent.json").exists():
                d.mkdir(exist_ok=True)
                json.dump(dict(id=key, name=name, tier=int(tier[-1]), builtin=True, role=name, goal=goal, backstory=back, tasks=tasks, skills=skills, enabled=True, schedule_seconds=25, focus_symbols=[], weight=1.0), open(d / "agent.json", "w"), indent=2)
                (d / "README.md").write_text(f"# {name}\n\nTier: {tier}\n\n**Goal:** {goal}\n\n**Tasks:**\n" + "\n".join(f"- {t}" for t in tasks) + "\n\nEdit agent.json (role, goal, tasks, enabled) and restart, or use the AI Team > Manage agents page.\n", encoding="utf-8")
        t = FOLDER / "_template"; t.mkdir(exist_ok=True)
        if not (t / "agent.json").exists():
            json.dump(dict(id="my_agent", name="My Agent", tier=3, builtin=False, mode="skills", role="What this agent is", goal="What it tries to achieve", backstory="Who it is", tasks=["Task 1", "Task 2"], skills=["technical_trend"], enabled=True, schedule_seconds=60, focus_symbols=["NIFTY"], weight=0.0), open(t / "agent.json", "w"), indent=2)
            (t / "agent.py").write_text(TEMPLATE_PY, encoding="utf-8"); (t / "README.md").write_text("Copy this folder, rename it, edit agent.json (and agent.py for mode 'code'). Or use AI Team > Manage agents > New agent.\n", encoding="utf-8")

    def all(self):
        out = []
        for d in sorted(FOLDER.iterdir()):
            f = d / "agent.json"
            if d.is_dir() and not d.name.startswith("_") and f.exists():
                try: c = json.load(open(f)); c["id"] = d.name; c["has_code"] = (d / "agent.py").exists(); out.append(c)
                except Exception: pass
        return out
    def get(self, key): return next((c for c in self.all() if c["id"] == key), None)
    def is_enabled_sk(self, sk):
        k = SK2KEY.get(sk); c = self.get(k) if k else None; return True if not c else bool(c.get("enabled", True))
    def weight(self, key): c = self.get(key.replace("custom:", "")); return float(c.get("weight", 1.0)) if c else 1.0
    def custom(self): return [c for c in self.all() if not c.get("builtin")]
    def custom_heads(self): return [c for c in self.custom() if c.get("enabled") and c.get("tier") == 2 and float(c.get("weight", 0)) > 0]

    def save(self, cfg):
        id_ = re.sub(r"[^a-z0-9_]+", "_", (cfg.get("id") or cfg.get("name") or "agent").lower()).strip("_")[:40] or "agent"
        old = self.get(id_); d = FOLDER / id_; d.mkdir(exist_ok=True)
        base = old or {}; base.update(dict(id=id_, name=cfg.get("name", id_), tier=int(cfg.get("tier", base.get("tier", 3))), builtin=base.get("builtin", False), role=cfg.get("role", ""), goal=cfg.get("goal", ""), backstory=cfg.get("backstory", ""),
                                           tasks=[t for t in cfg.get("tasks", []) if t.strip()], skills=[s for s in cfg.get("skills", []) if s in SKILLS], enabled=bool(cfg.get("enabled", True)), schedule_seconds=max(10, int(cfg.get("schedule_seconds", 60))),
                                           focus_symbols=[s.strip().upper() for s in cfg.get("focus_symbols", []) if s.strip()], weight=float(cfg.get("weight", 0)), mode=cfg.get("mode", base.get("mode", "skills"))))
        base["dep"] = int(cfg.get("dep", base.get("dep", 3)))
        if "num" not in base: base["num"] = max([int(c.get("num", 19)) for c in self.all()] + [19]) + 1
        base.pop("has_code", None); json.dump(base, open(d / "agent.json", "w"), indent=2)
        if cfg.get("code"):
            (d / "agent.py").write_text(cfg["code"], encoding="utf-8")
        elif base["mode"] == "code" and not (d / "agent.py").exists(): (d / "agent.py").write_text(TEMPLATE_PY, encoding="utf-8")
        (d / "README.md").write_text(f"# {base['name']}\n\nRole: {base['role']}\n\nGoal: {base['goal']}\n\nTasks:\n" + "\n".join(f"- {t}" for t in base["tasks"]) + "\n", encoding="utf-8")
        return self.get(id_)
    def delete(self, key):
        c = self.get(key)
        if not c or c.get("builtin"): return False
        shutil.rmtree(FOLDER / key, ignore_errors=True); self.results.pop(key, None); return True

    def report(self, cfg, sym):
        """Run a custom agent for one symbol -> report dict like the built-in departments."""
        try:
            if cfg.get("mode") == "code" and cfg.get("has_code"):
                spec = importlib.util.spec_from_file_location("agent_" + cfg["id"], FOLDER / cfg["id"] / "agent.py"); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
                r = mod.run(Ctx(self.brain), sym); sc, rs = float(r.get("score", 0)), list(r.get("reasons", []))
            else:
                parts = [SKILLS[s][0](self.brain, sym) for s in cfg.get("skills", []) if s in SKILLS]
                if not parts: return None
                sc = sum(p[0] for p in parts) / len(parts); rs = [x for p in parts for x in p[1][:2]]
            from .agents import rep
            return rep(cfg["name"], cfg.get("tier", 2), sc, 55, rs)
        except Exception as e:
            store.add_journal(cfg.get("name", "custom agent"), f"Custom agent crashed: {type(e).__name__}", str(e)[:200], "Skipped it for this decision. Check agent.py / skills.")
            return None

    def tick(self):
        """Heartbeat for custom agents."""
        now = time.time()
        for c in self.custom():
            if not c.get("enabled"): continue
            if now - self.last.get(c["id"], 0) < c.get("schedule_seconds", 60): continue
            self.last[c["id"]] = now; per = []
            for s in (c.get("focus_symbols") or ["NIFTY"]):
                r = self.report(c, s)
                if r: per.append(dict(symbol=s, score=r["score"], verdict=r["verdict"], reasons=r["reasons"]))
            ok = bool(per); sk = "custom:" + c["id"]
            self.results[c["id"]] = dict(time=store.now(), per=per)
            self.brain.status[sk] = dict(ok=ok if per else None, last=store.now(), ms=0, msg="OK" if ok else "no output")
            self.brain.activity[sk].appendleft(dict(time=store.now(), msg=f"Ran on {len(per)} symbol(s): " + ", ".join(f"{p['symbol']} {p['verdict']}" for p in per)))
