"""Demo / paper broker: fills against the simulated market. Also used for live-market paper trading."""
import threading, time, json
from .base import BrokerAdapter
from .. import store, config, analytics

CAPITAL = 1_000_000.0

class Ledger:
    """One paper account: cash, positions, orders, realised P&L."""
    def __init__(self, account, capital=CAPITAL):
        self.account, self.capital = account, capital
        self.pos = {}       # symbol -> dict(qty, avg)
        self.open_orders = []
        self.realized = 0.0

class DemoBroker(BrokerAdapter):
    name = "Demo (paper)"
    live = False
    status_note = "Simulated market, instant paper fills. No static IP or login needed."

    def __init__(self, market, account="MASTER", label="Demo", segments=None, capital=CAPITAL):
        self.m, self.account, self.label = market, account, label
        self.led = Ledger(account, capital)
        self.segments = segments or self.segments
        self.name = f"{label} (demo)"
        self._oid = int(time.time()) % 100000 * 10
        self.lock = threading.RLock()
        self._load()

    def _path(self): return f"paper_{self.account}.json"
    def _load(self):
        d = config.load_json(self._path(), None)
        if d:
            self.led.pos, self.led.realized = d.get("pos", {}), d.get("realized", 0.0)
            self.led.capital = d.get("capital", self.led.capital)
            for sym in list(self.led.pos):
                try: self.m.resolve(sym)
                except Exception: self.led.pos.pop(sym, None)
    def _save(self):
        config.save_json(self._path(), dict(pos=self.led.pos, realized=self.led.realized, capital=self.led.capital))

    def login(self, **kw): return dict(ok=True, note="demo mode")
    def quote(self, symbol): return self.m.quote(symbol)
    def depth(self, symbol): return self.m.depth(symbol)
    def history(self, symbol, tf="5m", limit=300): return self.m.candles_tf(symbol, tf, limit)

    def place_order(self, symbol, side, qty, otype="MKT", price=0.0, trigger=0.0, product="MIS", tag="", validity="DAY"):
        with self.lock:
            sym = self.m.resolve(symbol); q = self.m.quote(sym)
            self._oid = store.next_order_id()
            o = dict(id=self._oid, ts=store.now(), account=self.account, symbol=sym, side=side.upper(), qty=int(qty), price=price,
                     otype=otype, trigger=trigger, status="OPEN", fill_price=0.0, tag=tag, broker=self.name, product=product, validity=validity)
            if q["circuit"] == "UPPER" and o["side"] == "BUY" and otype == "MKT":
                o["status"] = "REJECTED"; o["note"] = "Stock is locked in upper circuit; no sellers available."
            else:
                self.led.open_orders.append(o); self._try_fill(o, q["ltp"])
                if o["status"] == "OPEN" and validity == "IOC":
                    self.led.open_orders.remove(o); o["status"] = "CANCELLED"; o["note"] = "IOC: could not fill immediately, cancelled."
            store.execute("INSERT INTO orders(id,ts,account,symbol,side,qty,price,otype,status,fill_price,tag,broker,product,validity) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (o["id"], o["ts"], o["account"], sym, o["side"], o["qty"], price, otype, o["status"], o["fill_price"], tag, self.name, product, validity))
            return dict(order_id=o["id"], status=o["status"], fill_price=o["fill_price"], note=o.get("note", ""))

    def _try_fill(self, o, ltp):
        if o["status"] != "OPEN": return
        t, buy = o["otype"], o["side"] == "BUY"
        if t == "MKT": px = ltp
        elif t == "LMT":
            if (buy and ltp <= o["price"]) or (not buy and ltp >= o["price"]): px = min(ltp, o["price"]) if buy else max(ltp, o["price"])
            else: return
        elif t in ("SL-LMT", "SL-MKT"):
            trig = (buy and ltp >= o["trigger"]) or (not buy and ltp <= o["trigger"])
            if not trig: return
            if t == "SL-MKT": px = ltp
            elif (buy and ltp <= o["price"]) or (not buy and ltp >= o["price"]): px = ltp
            else: return
        else: return
        self._fill(o, px)

    def _fill(self, o, px):
        o["status"], o["fill_price"] = "COMPLETE", round(px, 2)
        if o in self.led.open_orders: self.led.open_orders.remove(o)
        sign = 1 if o["side"] == "BUY" else -1
        p = self.led.pos.get(o["symbol"], dict(qty=0, avg=0.0))
        q0, q1 = p["qty"], p["qty"] + sign * o["qty"]
        if q0 == 0 or (q0 > 0) == (sign > 0):
            if q0 == 0:
                p["vt"] = str(self.m.now()); p["tags"] = analytics.tag_at(self.m, o["symbol"])      # tag SMA9 / SMA20 / RSI14 (1H) at the entry timestamp
            p["avg"] = (p["avg"] * abs(q0) + px * o["qty"]) / max(1, abs(q0) + o["qty"])
        else:
            closed = min(abs(q0), o["qty"]); pnl = (px - p["avg"]) * closed * (1 if q0 > 0 else -1)
            lot = self.m.inst[o["symbol"]]["lot"] or 1
            self.led.realized += pnl
            tg = p.get("tags") or {}; mfe, mae = analytics.excursion(self.m, o["symbol"], 1 if q0 > 0 else -1, p["avg"], p.get("vt") or str(self.m.now()), str(self.m.now()))
            store.execute("INSERT INTO trades(ts,account,symbol,side,qty,entry,exit,pnl,strategy,entry_vt,exit_vt,tag_close,tag_sma9,tag_sma20,tag_rsi14,mfe,mae) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (store.now(), self.account, o["symbol"], "LONG" if q0 > 0 else "SHORT", closed, round(p["avg"], 2), round(px, 2), round(pnl, 2), o.get("tag", ""), p.get("vt"), str(self.m.now()), tg.get("close"), tg.get("sma9"), tg.get("sma20"), tg.get("rsi14"), mfe, mae))
            store.CLOSES[o["id"]] = (round(p["avg"], 2), round(px, 2), round(pnl, 2))
            if abs(o["qty"]) > abs(q0): p["avg"] = px
        p["qty"] = q1
        if q1 == 0: self.led.pos.pop(o["symbol"], None)
        else: self.led.pos[o["symbol"]] = p
        store.execute("UPDATE orders SET status=?, fill_price=? WHERE id=?", ("COMPLETE", o["fill_price"], o["id"]))
        self._save()

    def process_pending(self):
        with self.lock:
            for o in list(self.led.open_orders): self._try_fill(o, self.m.st[o["symbol"]]["price"])

    def modify_order(self, order_id, **kw):
        for o in self.led.open_orders:
            if o["id"] == order_id: o.update({k: v for k, v in kw.items() if k in ("price", "trigger", "qty")}); return dict(ok=True)
        return dict(ok=False, note="order not open")

    def cancel_order(self, order_id):
        for o in list(self.led.open_orders):
            if o["id"] == order_id:
                self.led.open_orders.remove(o); store.execute("UPDATE orders SET status='CANCELLED' WHERE id=?", (order_id,)); return dict(ok=True)
        return dict(ok=False)

    def positions(self):
        out = []
        for sym, p in self.led.pos.items():
            ltp = self.m.st[sym]["price"]; lot = 1
            out.append(dict(symbol=sym, qty=p["qty"], avg=round(p["avg"], 2), ltp=round(ltp, 2), pnl=round((ltp - p["avg"]) * p["qty"], 2)))
        return out

    def orders(self): return store.query("SELECT * FROM orders WHERE account=? ORDER BY id DESC LIMIT 200", (self.account,))
    def pnl(self):
        unreal = sum(p["pnl"] for p in self.positions())
        return dict(realized=round(self.led.realized, 2), unrealized=round(unreal, 2), total=round(self.led.realized + unreal, 2))
    def margin(self):
        used = sum(abs(p["qty"]) * p["avg"] * .2 for p in self.led.pos.values())   # demo: 20% blocked
        t = self.pnl()["total"]
        return dict(capital=self.led.capital, used=round(used, 2), available=round(self.led.capital + t - used, 2))
