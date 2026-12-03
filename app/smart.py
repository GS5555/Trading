"""GTT orders and smart (managed) orders: SL, trailing SL, target, profit booking, trailing profit, underlying-price based exits."""
import datetime as dt, json, threading
from . import config, store

UNITS = ("points", "percent", "rupees")

class Smart:
    def __init__(self, market, router):
        self.m, self.router, self.lock = market, router, threading.RLock()
        d = config.load_json("smart_orders.json", {})
        self.groups, self.gtts, self._id = d.get("groups", []), d.get("gtts", []), d.get("id", 0)

    def save(self): config.save_json("smart_orders.json", dict(groups=self.groups, gtts=self.gtts, id=self._id))
    def nid(self): self._id += 1; return self._id
    def px(self, sym): return self.m.st[self.m.resolve(sym)]["price"]

    # ---------- smart groups ----------
    def place_group(self, legs, rules, label="", account=None, product="MIS"):
        """legs: [{symbol, side, qty, otype, price}] -> places them, then watches the combined position."""
        out, gl = [], []
        with self.lock:
            for l in legs:
                r = self.router.place(l["symbol"], l["side"], int(l["qty"]), l.get("otype", "MKT"), float(l.get("price") or 0), 0, tag="smart-entry", account=account, product=product)
                out.append(r)
                if r.get("status") in ("COMPLETE", "OPEN"):
                    sym = self.m.resolve(l["symbol"]); fill = r.get("fill_price") or float(l.get("price") or self.px(sym))
                    gl.append(dict(symbol=sym, side=l["side"].upper(), qty=int(l["qty"]), open_qty=int(l["qty"]), entry=fill, lot=self.m.inst[sym]["lot"] or 1))
            if not gl: return dict(ok=False, results=out)
            g = self._make(gl, rules, label, account); return dict(ok=True, id=g["id"], results=out)

    def attach(self, symbols, rules, label="", account=None):
        """Attach rules to existing open positions."""
        legs = []
        for aid, ad in self.router.accounts.items():
            if account and aid != account: continue
            for p in (ad.positions() if hasattr(ad, "pnl") else []):
                if p["symbol"] in symbols and p["qty"]:
                    legs.append(dict(symbol=p["symbol"], side="BUY" if p["qty"] > 0 else "SELL", qty=abs(p["qty"]), open_qty=abs(p["qty"]), entry=p["avg"], lot=self.m.inst[p["symbol"]]["lot"] or 1))
        if not legs: return dict(ok=False, note="No matching open positions.")
        with self.lock: g = self._make(legs, rules, label or "Attached rules", account)
        return dict(ok=True, id=g["id"])

    def _make(self, legs, rules, label, account):
        g = dict(id=self.nid(), label=label or "Smart order", created=store.now(), legs=legs, rules=rules, account=account, status="ACTIVE", peak=0.0, tp_active=False, tp_peak=0.0,
                 booked=False, log=["Created"], pnl=0.0, measure={})
        self.groups.append(g); self.save(); return g

    @staticmethod
    def _sign(l): return 1 if l["side"] == "BUY" else -1
    def pnl(self, g): return sum((self.px(l["symbol"]) - l["entry"]) * l["open_qty"] * self._sign(l) for l in g["legs"] if l["open_qty"] > 0) + g.get("realised", 0.0)
    def conv(self, g, unit, pnl):
        base = max(1, g["legs"][0]["qty"]); cost = sum(abs(l["entry"]) * l["qty"] for l in g["legs"]) or 1
        return pnl / base if unit == "points" else pnl / cost * 100 if unit == "percent" else pnl

    def _exit(self, g, why, symbols=None, pct=100):
        for l in g["legs"]:
            if l["open_qty"] <= 0 or (symbols and l["symbol"] not in symbols): continue
            q = l["open_qty"] if pct >= 100 else max(l["lot"], int(l["open_qty"] * pct / 100 // l["lot"]) * l["lot"])
            q = min(q, l["open_qty"])
            r = self.router.place(l["symbol"], "SELL" if l["side"] == "BUY" else "BUY", q, "MKT", tag=f"smart#{g['id']}", account=g.get("account"), is_exit=True)
            if r.get("status") == "COMPLETE":
                g["realised"] = g.get("realised", 0.0) + (r["fill_price"] - l["entry"]) * q * self._sign(l); l["open_qty"] -= q
        g["log"].append(f"{self.m.now():%d-%b %H:%M} {why}"); g["log"] = g["log"][-25:]
        if all(l["open_qty"] <= 0 for l in g["legs"]): g["status"] = "CLOSED"

    def tick(self):
        with self.lock:
            for g in self.groups:
                if g["status"] != "ACTIVE": continue
                try: self._eval(g)
                except Exception as e: g["log"].append("error: " + str(e)[:80])
            self._gtt()
            self.groups = self.groups[-200:]

    def _eval(self, g):
        R = g["rules"] or {}
        pos = {}
        for ad in self.router.accounts.values():
            if hasattr(ad, "pnl"):
                for p in ad.positions(): pos[p["symbol"]] = pos.get(p["symbol"], 0) + p["qty"]
        for l in g["legs"]:
            if l["open_qty"] > 0 and pos.get(l["symbol"], 0) == 0: l["open_qty"] = 0   # closed elsewhere
        if all(l["open_qty"] <= 0 for l in g["legs"]): g["status"] = "CLOSED"; g["log"].append("Position closed outside this order"); return
        pnl = self.pnl(g); g["pnl"] = round(pnl, 2); g["peak"] = max(g["peak"], pnl)
        for u in R.get("underlying") or []:
            if u.get("done"): continue
            up = self.m.st[self.m.resolve(u["underlying"])]["price"]
            if (u["op"] == ">=" and up >= float(u["price"])) or (u["op"] == "<=" and up <= float(u["price"])):
                u["done"] = True; legs = None if u.get("legs") in (None, "ALL", ["ALL"]) else u["legs"]
                self._exit(g, f"{u['underlying']} {u['op']} {u['price']} reached ({up:.2f}): exit {'all legs' if not legs else ', '.join(legs)}", legs)
                if g["status"] != "ACTIVE": return
        for key in ("sl", "trail_sl", "target", "profit_booking", "trail_profit"):
            r = R.get(key)
            if not r or not r.get("value") and key != "trail_profit": continue
            unit = r.get("unit", "points"); cur = self.conv(g, unit, pnl); peak = self.conv(g, unit, g["peak"]); val = float(r.get("value") or 0)
            if key == "sl" and cur <= -val: return self._exit(g, f"Stop-loss hit ({cur:.2f} {unit})")
            if key == "trail_sl" and peak - cur >= val and (g["peak"] > 0 or cur <= -val): return self._exit(g, f"Trailing SL hit (peak {peak:.2f}, now {cur:.2f} {unit})")
            if key == "target" and cur >= val: return self._exit(g, f"Target reached ({cur:.2f} {unit})")
            if key == "profit_booking" and not g["booked"] and cur >= val:
                g["booked"] = True; self._exit(g, f"Profit booking: closed {r.get('pct', 50)}% at {cur:.2f} {unit}", None, float(r.get("pct", 50)))
                if g["status"] != "ACTIVE": return
            if key == "trail_profit":
                act = float(r.get("activate") or 0)
                if not g["tp_active"] and cur >= act: g["tp_active"] = True; g["log"].append(f"Trailing profit activated at {cur:.2f} {unit}")
                if g["tp_active"]:
                    g["tp_peak"] = max(g["tp_peak"], pnl); tpk = self.conv(g, unit, g["tp_peak"])
                    if tpk - cur >= val: return self._exit(g, f"Trailing profit exit (peak {tpk:.2f}, now {cur:.2f} {unit})")
        self.save() if int(self.m.vidx) % 10 == 0 else None

    def cancel(self, gid, close=False):
        for g in self.groups:
            if g["id"] == gid and g["status"] == "ACTIVE":
                if close: self._exit(g, "Closed manually")
                g["status"] = g["status"] if close and g["status"] == "CLOSED" else "CANCELLED" if not close else g["status"]; self.save(); return True
        return False

    def state(self):
        out = []
        for g in self.groups[::-1]:
            R = g["rules"] or {}
            lv = {}
            if g["status"] == "ACTIVE":
                for key in ("sl", "trail_sl", "target"):
                    if R.get(key) and R[key].get("value"): lv[key] = f"{R[key]['value']} {R[key].get('unit', 'points')}"
            out.append({**g, "pnl": round(self.pnl(g), 2) if g["status"] == "ACTIVE" else round(g.get("realised", 0.0), 2), "levels": lv})
        return out

    # ---------- GTT ----------
    def add_gtt(self, d):
        """d: kind single|oco, symbol, side, qty, product, trigger_on (instrument|underlying), underlying, legs:[{name, op, trigger, otype, price}], days"""
        sym = self.m.resolve(d["symbol"])
        if d.get("trigger_on") == "underlying": self.m.resolve(d["underlying"])
        legs = [dict(name=l.get("name", "trigger"), op=l["op"], trigger=float(l["trigger"]), otype=l.get("otype", "MKT"), price=float(l.get("price") or 0)) for l in d["legs"]]
        if d["kind"] == "oco" and len(legs) != 2: raise ValueError("OCO needs exactly two triggers (target and stop-loss)")
        g = dict(id=self.nid(), kind=d["kind"], symbol=sym, side=d["side"].upper(), qty=int(d["qty"]), product=d.get("product", "NRML"), trigger_on=d.get("trigger_on", "instrument"),
                 underlying=d.get("underlying"), legs=legs, created=store.now(), expires=str(dt.date.today() + dt.timedelta(days=int(d.get("days", 365)))), status="ACTIVE", log=[])
        with self.lock: self.gtts.append(g); self.save()
        return g

    def _gtt(self):
        today = str(dt.date.today())
        for g in self.gtts:
            if g["status"] != "ACTIVE": continue
            if today > g["expires"]: g["status"] = "EXPIRED"; continue
            ref = self.px(g["underlying"] if g["trigger_on"] == "underlying" else g["symbol"])
            for l in g["legs"]:
                if (l["op"] == ">=" and ref >= l["trigger"]) or (l["op"] == "<=" and ref <= l["trigger"]):
                    r = self.router.place(g["symbol"], g["side"], g["qty"], l["otype"], l["price"], 0, tag=f"gtt#{g['id']}-{l['name']}", product=g["product"], is_exit=g.get("exit", False))
                    g["status"] = "TRIGGERED"; g["fired"] = l["name"]; g["log"].append(f"{self.m.now():%d-%b %H:%M} {l['name']} trigger {l['trigger']} hit at {ref:.2f} -> {r.get('status')} {r.get('note', '')}")
                    break
        self.save() if self.m.vidx % 15 == 0 else None

    def cancel_gtt(self, gid):
        for g in self.gtts:
            if g["id"] == gid and g["status"] == "ACTIVE": g["status"] = "CANCELLED"; self.save(); return True
        return False
