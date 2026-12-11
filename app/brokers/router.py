"""Segment router + hard-coded risk guard + order service.
Risk rules live here (plain deterministic code) - no AI agent can bypass them."""
import time, threading, collections, datetime as dt
import json
from .. import config, store, notify, analytics
from .demo import DemoBroker
from .flattrade import FlattradeAdapter
from .stubs import IciciDirect, Dhan, Zerodha
from .fyers import FyersAdapter

SEGMENTS = ["NSE_EQ", "BSE_EQ", "NSE_FO", "BSE_FO", "MCX", "CDS", "INDEX", "GLOBAL"]
LIVE_CLASSES = {"flattrade": FlattradeAdapter, "icici": IciciDirect, "fyers": FyersAdapter, "dhan": Dhan, "zerodha": Zerodha}
DEFAULT_CFG = dict(
    accounts=[
        dict(id="ACC-FLATTRADE", broker="flattrade", label="Flattrade", segments=["NSE_EQ", "BSE_EQ", "NSE_FO", "BSE_FO"], role="master"),
        dict(id="ACC-FYERS", broker="fyers", label="FYERS", segments=["MCX", "CDS"], role="trade"),
    ],
    routing={"NSE_EQ": ["ACC-FLATTRADE"], "BSE_EQ": ["ACC-FLATTRADE"], "NSE_FO": ["ACC-FLATTRADE", "ACC-FYERS"], "BSE_FO": ["ACC-FLATTRADE"],
             "MCX": ["ACC-FYERS", "ACC-FLATTRADE"], "CDS": ["ACC-FYERS", "ACC-FLATTRADE"]},
    data_feed="ACC-FLATTRADE",
)

class RiskGuard:
    def __init__(self):
        self.cfg = dict(config.load_json("risk.json", config.RISK_DEFAULTS))
        for k, v in config.RISK_DEFAULTS.items(): self.cfg.setdefault(k, v)
        self.stamps = collections.deque(maxlen=100); self.lock = threading.Lock()
    def save(self): config.save_json("risk.json", self.cfg)
    def update(self, **kw):
        for k, v in kw.items():
            if k in self.cfg: self.cfg[k] = type(self.cfg[k])(v) if not isinstance(self.cfg[k], bool) else bool(v)
        self.save(); return self.cfg
    def check(self, broker, quote, side, qty, is_exit=False):
        c = self.cfg
        if c["kill_switch"] and not is_exit: return False, "KILL SWITCH is ON - no new orders."
        if not is_exit:
            val = qty * quote["ltp"]
            if val > c["max_order_value"]: return False, f"Order value Rs {val:,.0f} is above the limit Rs {c['max_order_value']:,.0f}."
            if hasattr(broker, "pnl") and broker.pnl()["total"] <= -c["max_daily_loss"]:
                return False, "Max daily loss reached - trading halted for today."
            if hasattr(broker, "positions") and broker.live is False:
                opens = {p["symbol"] for p in broker.positions()}
                if quote["symbol"] not in opens and len(opens) >= c["max_open_positions"]: return False, "Max open positions reached."
        with self.lock:                       # SEBI-style order-rate throttle
            now = time.time()
            recent = [t for t in self.stamps if now - t < 1]
            if len(recent) >= c["max_orders_per_sec"]: return False, "Order rate limit hit (orders per second). Try again."
            self.stamps.append(now)
        return True, "ok"

class Router:
    def __init__(self, market):
        self.m = market
        self.cfg = config.load_json("routing.json", DEFAULT_CFG)
        self.risk = RiskGuard()
        self.accounts = {}
        self.copy = None
        self._build()

    def _build(self):
        self.accounts = {}
        for a in self.cfg["accounts"]:
            if config.MODE == "LIVE":
                cls = LIVE_CLASSES[a["broker"]]; ad = cls(); ad.account = a["id"]; ad.label = a["label"]
            else:
                ad = DemoBroker(self.m, account=a["id"], label=a["label"], segments=a["segments"])
            ad.cfg = a; self.accounts[a["id"]] = ad

    def save(self, cfg):
        self.cfg = cfg; config.save_json("routing.json", cfg); self._build()
        if self.copy: self.copy.rebuild()

    def segment_of(self, symbol): return self.m.inst[self.m.resolve(symbol)]["segment"]

    def pick(self, symbol, quote=None, need_value=0):
        seg = self.segment_of(symbol); chain = self.cfg["routing"].get(seg, []) or (list(self.accounts)[:1] if seg == "GLOBAL" else [])
        for aid in chain:
            ad = self.accounts.get(aid)
            if not ad: continue
            if need_value and hasattr(ad, "margin") and not ad.live:
                if ad.margin()["available"] < need_value * .2: continue     # fallback routing when margin is short
            return ad
        return None

    SRC = (("ceo#", "CEO agent"), ("smart", "Smart order"), ("gtt#", "GTT order"), ("manual", "Manual order"))
    def _reason(self, tag):
        src = next((n for k, n in self.SRC if tag.startswith(k)), "Strategy / algo: " + (tag or "unknown"))
        why, did = "", None
        try:
            if tag.startswith("ceo#"):
                did = int(tag.split("ceo#")[1].split("-")[0]); r = store.query("SELECT detail FROM decisions WHERE id=?", (did,))
                if r:
                    d = json.loads(r[0]["detail"]); why = f"CEO score {d.get('score')}, {d.get('agree')} departments agreed. " + " | ".join(f"{k}: {'; '.join(v['reasons'][:2])}" for k, v in d.get("heads", {}).items())
                if "stop" in tag: why = "Protective stop-loss placed with the entry. " + why
            elif tag.startswith("smart"): why = "Smart order: entry or exit by your SL / trailing / target / profit-booking / underlying-price rules."
            elif tag.startswith("gtt"): why = "GTT trigger reached."
            elif tag == "manual": why = "Placed manually by you."
            else: why = "Algorithmic strategy signal."
        except Exception: pass
        return src, why, did

    def place(self, symbol, side, qty, otype="MKT", price=0.0, trigger=0.0, tag="manual", account=None, is_exit=False, replicate=True, product="MIS", validity="DAY", reason=None):
        """Every attempt (success, rejection, block or crash) is written to the trade log with the reasoning, then alerts are sent."""
        src, why, did = self._reason(tag or "manual"); err = None
        if reason: why = reason
        try: res = self._place(symbol, side, qty, otype, price, trigger, tag, account, is_exit, replicate, product, validity)
        except KeyError:
            store.execute("INSERT INTO trade_log(ts,order_id,account,broker,symbol,side,qty,otype,price,status,source,reasoning,note,decision_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (store.now(), None, account or "", "", str(symbol), side, qty, otype, price, "FAILED", src, why, "Unknown symbol", did)); raise
        except Exception as e: res = dict(status="FAILED", note=f"{type(e).__name__}: {e}")
        try:
            sym = self.m.inst.get(self.m.resolve(symbol), {}).get("symbol", str(symbol)); ltp = self.m.st[sym]["price"] if sym in self.m.st else 0
            tg = analytics.tag_at(self.m, sym)          # query 1-minute history up to this exact timestamp -> 1H SMA9, SMA20, RSI14
            store.execute("INSERT INTO trade_log(ts,order_id,account,broker,symbol,side,qty,otype,price,status,fill_price,source,reasoning,note,decision_id,vt,tag_close,tag_sma9,tag_sma20,tag_rsi14,tag_tf) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (store.now(), res.get("order_id"), res.get("account", account or ""), res.get("broker", ""), sym, side.upper(), qty, otype, round(ltp, 2), res.get("status"), res.get("fill_price") or None, src, why, res.get("note", ""), did, tg["vt"], tg["close"], tg["sma9"], tg["sma20"], tg["rsi14"], tg["tf"]))
            if res.get("order_id") in store.CLOSES:
                e_, x_, p_ = store.CLOSES.pop(res["order_id"]); store.execute("UPDATE trade_log SET entry_price=?, exit_price=?, pnl=? WHERE order_id=?", (e_, x_, p_, res["order_id"]))
            notify.trade_attempt(dict(status=res.get("status"), symbol=sym, side=side.upper(), qty=qty, price=round(ltp, 2), fill_price=res.get("fill_price"), source=src, reasoning=why))
        except Exception: pass
        return res

    def _place(self, symbol, side, qty, otype="MKT", price=0.0, trigger=0.0, tag="manual", account=None, is_exit=False, replicate=True, product="MIS", validity="DAY"):
        sym = self.m.resolve(symbol); q = self.m.quote(sym)
        if q["segment"] == "GLOBAL" and config.MODE == "LIVE": return dict(status="REJECTED", note="Yahoo / external-feed symbols are for charts and paper trading only; they cannot be sent to an Indian broker.")
        ad = self.accounts.get(account) if account else self.pick(sym, q, qty * q["ltp"])
        if not ad: return dict(status="REJECTED", note=f"No account is set up for segment {q['segment']}.")
        ok, why = self.risk.check(ad, q, side, qty, is_exit)
        if not ok:
            store.add_decision(sym, "BLOCKED", dict(reason=why, side=side, qty=qty)); return dict(status="BLOCKED", note=why)
        res = ad.place_order(sym, side, qty, otype, price, trigger, product=product, tag=tag, validity=validity) if not ad.live else ad.place_order(sym, side, qty, otype, price, trigger, tag=tag)
        res["account"] = ad.cfg["id"]; res["broker"] = ad.cfg["label"]
        if replicate and self.copy and ad.cfg.get("role") == "master" or (replicate and self.copy and self.cfg["accounts"][0]["id"] == ad.cfg["id"]):
            res["copied_to"] = self.copy.replicate(sym, side, qty, otype, price, trigger, tag)
        return res

    def close_all(self, account=None):
        out = []
        for aid, ad in self.accounts.items():
            if account and aid != account: continue
            for p in (ad.positions() if not ad.live else []):
                out.append(self.place(p["symbol"], "SELL" if p["qty"] > 0 else "BUY", abs(p["qty"]), "MKT", tag="kill-switch exit", account=aid, is_exit=True))
        return out

    def tick(self):
        for ad in self.accounts.values():
            if hasattr(ad, "process_pending"): ad.process_pending()
        if self.copy:
            for ad in self.copy.books.values(): ad.process_pending()
