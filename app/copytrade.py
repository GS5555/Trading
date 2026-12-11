"""Master -> child copy trading with per-user books and profit-share commission."""
import datetime as dt
from . import config, store
from .brokers.demo import DemoBroker

DEFAULT = [
    dict(id="CHILD-1", name="Family account 1", multiplier=1.0, commission_pct=10, capital=500000, active=True),
    dict(id="CHILD-2", name="Friend account 1", multiplier=0.5, commission_pct=20, capital=300000, active=True),
    dict(id="CHILD-3", name="Friend account 2", multiplier=2.0, commission_pct=30, capital=1000000, active=True),
]

class CopyTrading:
    def __init__(self, market, router):
        self.m, self.router = market, router
        self.users = config.load_json("copy_users.json", DEFAULT)
        self.books = {}
        self.rebuild()
        router.copy = self

    def rebuild(self):
        for u in self.users:
            if u["id"] not in self.books:
                self.books[u["id"]] = DemoBroker(self.m, account=u["id"], label=u["name"], capital=float(u["capital"]))
        for k in list(self.books):
            if k not in {u["id"] for u in self.users}: self.books.pop(k)

    def save(self, users):
        self.users = users; config.save_json("copy_users.json", users); self.rebuild()

    def replicate(self, sym, side, qty, otype, price, trigger, tag):
        done = []
        lot = self.m.inst[sym]["lot"] or 1
        for u in self.users:
            if not u.get("active"): continue
            q = int(round(qty * float(u["multiplier"]) / lot)) * lot
            if q <= 0: continue
            r = self.books[u["id"]].place_order(sym, side, q, otype, price, trigger, tag="copy:" + tag)
            done.append(dict(user=u["id"], qty=q, status=r["status"]))
        return done

    def user_summary(self, uid):
        u = next(x for x in self.users if x["id"] == uid)
        rows = store.query("SELECT ts,pnl FROM trades WHERE account=? ORDER BY ts", (uid,))
        today = dt.date.today(); daily, weekly, monthly = {}, {}, {}
        for r in rows:
            d = dt.datetime.strptime(r["ts"], "%Y-%m-%d %H:%M:%S").date()
            daily[str(d)] = daily.get(str(d), 0) + r["pnl"]
            wk = f"{d.isocalendar()[0]}-W{d.isocalendar()[1]:02d}"; weekly[wk] = weekly.get(wk, 0) + r["pnl"]
            monthly[f"{d:%Y-%m}"] = monthly.get(f"{d:%Y-%m}", 0) + r["pnl"]
        pct = float(u["commission_pct"]) / 100
        comm = lambda dct: {k: dict(pnl=round(v, 2), commission=round(max(0, v) * pct, 2)) for k, v in dct.items()}
        pnl = self.books[uid].pnl()
        return dict(user=u, pnl=pnl, daily=comm(daily), weekly=comm(weekly), monthly=comm(monthly),
                    total_commission=round(max(0, sum(monthly.values())) * pct, 2), positions=self.books[uid].positions())

    def overview(self):
        out = []
        for u in self.users:
            s = self.user_summary(u["id"])
            out.append(dict(id=u["id"], name=u["name"], multiplier=u["multiplier"], commission_pct=u["commission_pct"], active=u["active"],
                            realized=s["pnl"]["realized"], unrealized=s["pnl"]["unrealized"], total=s["pnl"]["total"],
                            commission_earned=s["total_commission"], open_positions=len(s["positions"])))
        return out
