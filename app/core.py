"""Wires everything together (one shared context) and runs the background market loop."""
import threading, time, datetime as dt, traceback
from . import config, store
from .market import Market
from .brokers.router import Router
from .copytrade import CopyTrading
from .watchlist import Watchlists
from .strategy import LiveRunner
from .agents import Brain
from .smart import Smart
from .eia import EIA
from .xmonitor import XMonitor
from .agentkit import Kit
from .studio import StudioRunner

class Ctx:
    def __init__(self):
        self.market = Market(days=10)
        self.router = Router(self.market)
        self.copy = CopyTrading(self.market, self.router)
        self.watch = Watchlists(self.market)
        self.runner = LiveRunner(self.market, self.router)
        self.brain = Brain(self.market, self.router, self.watch, self.runner)
        self.smart = Smart(self.market, self.router)
        self.eia = EIA(); self.xmon = XMonitor(); self.eia.start()
        self.brain.eia, self.brain.xmon = self.eia, self.xmon; self.studio = StudioRunner(self.market, self.router, self.smart, self.brain); self.brain.kit = Kit(self.brain)
        self.alerts, self.running, self.errors = [], True, 0
        self.started = dt.datetime.now()
        self.thread = threading.Thread(target=self.loop, daemon=True); self.thread.start()
        threading.Thread(target=self.heart, daemon=True).start(); threading.Thread(target=self.extloop, daemon=True).start()

    def alert(self, msg):
        self.alerts.append(dict(time=store.now(), msg=msg)); self.alerts = self.alerts[-50:]

    def loop(self):
        n = 0
        while self.running:
            t = time.time()
            try:
                self.market.step(); self.router.tick(); n += 1
                self.watch.scan(self.market.now())
                self.runner.tick(); self.brain.autopilot_tick(); self.smart.tick(); self.studio.tick()
                if n % 30 == 0: self.brain.review_mistakes(); self.watch.save()
                self._risk_watch()
            except Exception as e:
                self.errors += 1
                if self.errors < 5: traceback.print_exc()
                store.add_journal("Engine", f"Background loop error: {type(e).__name__}", str(e)[:200], "Loop continued with the next tick.")
            time.sleep(max(0, 1 - (time.time() - t)))

    def extloop(self):
        """Keeps Yahoo / Fyers / Flattrade instruments live (separate thread: network calls never block the market loop)."""
        while self.running:
            now = time.time()
            for k in list(self.market.ext):
                m = self.market.inst[k]["ext"]
                if now - m.get("last", 0) >= (15 if m["provider"] == "yahoo" else 4): self.market.refresh_ext(k); m["last"] = max(m.get("last", 0), time.time())
            time.sleep(2)

    def heart(self):
        time.sleep(6)
        while self.running:
            try: self.brain.heartbeat(); self.brain.kit.tick()
            except Exception: traceback.print_exc()
            time.sleep(25)

    def _risk_watch(self):
        cfg = self.router.risk.cfg
        for aid, ad in self.router.accounts.items():
            if hasattr(ad, "pnl") and ad.pnl()["total"] <= -cfg["max_daily_loss"] and not cfg.get("_halted_" + aid):
                cfg["_halted_" + aid] = True; self.alert(f"Max daily loss hit on {aid}: closing all positions and halting new orders.")
                self.router.close_all(aid)
