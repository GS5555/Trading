"""Demo market simulator: realistic-looking NSE/BSE/MCX/CDS/global data with no broker needed.
Drivers do random walks; futures / MCX / currency instruments are derived from them, so cross-market
comparisons (MCX Crude vs WTI x USDINR) behave like the real thing, with occasional divergences."""
import math, random, zlib, threading, re, time, datetime as dt
from . import config

SESSION_MIN = 375            # 09:15 -> 15:30
TICK = 0.05

# symbol, sector, price, avg minute volume, minute sigma %
EQ = [
    ("RELIANCE", "Energy", 2900, 9000, .045), ("TCS", "IT", 4100, 3000, .04), ("HDFCBANK", "Banks", 1650, 14000, .04),
    ("INFY", "IT", 1850, 8000, .045), ("ICICIBANK", "Banks", 1250, 12000, .045), ("SBIN", "Banks", 820, 20000, .05),
    ("TATAMOTORS", "Auto", 950, 16000, .06), ("ITC", "FMCG", 470, 18000, .035), ("LT", "Infra", 3600, 2500, .045),
    ("BHARTIARTL", "Telecom", 1650, 7000, .04), ("AXISBANK", "Banks", 1180, 9000, .05), ("MARUTI", "Auto", 12500, 600, .05),
    ("SUNPHARMA", "Pharma", 1780, 5000, .045), ("ONGC", "Energy", 270, 25000, .055), ("ADANIENT", "Infra", 2450, 5000, .08),
    ("HINDUNILVR", "FMCG", 2400, 3500, .035), ("TATASTEEL", "Metals", 155, 40000, .06), ("DRREDDY", "Pharma", 6600, 700, .045),
]
SMALL = [  # fictional small caps (to showcase circuit / spoof / pump detection)
    ("ZENITHLITE", "Industrials", 64, 30000, .14), ("PRAGATIFAB", "Textiles", 38, 45000, .16),
    ("RAJWADATEX", "Textiles", 22, 60000, .18), ("KESARPOWER", "Power", 91, 25000, .15),
]
IDX = [("NIFTY", 24500, .03), ("BANKNIFTY", 52000, .04), ("SENSEX", 80500, .03), ("INDIAVIX", 14.5, .12)]
GLOBAL = [  # symbol, price, minute sigma %
    ("WTI_SIM", 72.0, .05), ("BRENT_SIM", 76.0, .05), ("XAUUSD_SIM", 2650.0, .03), ("XAGUSD_SIM", 31.0, .06),
    ("USDINR_G", 84.5, .008), ("NATGAS_US", 3.1, .10), ("EURUSD_SIM", 1.08, .012), ("SPX_SIM", 5900.0, .03),
    ("COPPER_US", 4.05, .05), ("GBPUSD_SIM", 1.30, .012),
]
LOT = dict(NIFTY=75, BANKNIFTY=35, SENSEX=20, RELIANCE=500, TCS=175, HDFCBANK=550, SBIN=750, TATAMOTORS=1425, INFY=400,
           ICICIBANK=700, ITC=3200, LT=175, BHARTIARTL=475, AXISBANK=625, MARUTI=50, SUNPHARMA=350, ONGC=2250, ADANIENT=300,
           HINDUNILVR=300, TATASTEEL=5500, DRREDDY=125, CRUDEOIL=100, SILVER=30, GOLD=100, NATURALGAS=1250, COPPER=2500,
           USDINR=1000, EURINR=1000, GBPINR=1000)
FNO_EQ = ["NIFTY", "BANKNIFTY", "SENSEX"] + [e[0] for e in EQ]
CUR = {"USDINR": ([("USDINR_G", 1)], 84.55), "EURINR": ([("EURUSD_SIM", 1), ("USDINR_G", 1)], 91.26), "GBPINR": ([("GBPUSD_SIM", 1), ("USDINR_G", 1)], 109.85)}
_OPT = re.compile(r"^([A-Z&]+?)(\d{2})([A-Z]{3})(\d{2})(\d+(?:\.\d+)?)(CE|PE)$")
MCX = {  # symbol: (parents with powers, base price, sector)
    "CRUDEOIL": ([("WTI_SIM", 1), ("USDINR_G", 1)], 6084.0), "SILVER": ([("XAGUSD_SIM", 1), ("USDINR_G", 1)], 84200.0),
    "GOLD": ([("XAUUSD_SIM", 1), ("USDINR_G", 1)], 72000.0), "NATURALGAS": ([("NATGAS_US", 1), ("USDINR_G", 1)], 262.0),
    "COPPER": ([("COPPER_US", 1), ("USDINR_G", 1)], 745.0),
}

def _rng(*parts):
    return random.Random(zlib.crc32("|".join(map(str, parts)).encode()))

def _weekday_back(d, n=0):
    while d.weekday() >= 5: d -= dt.timedelta(days=1)
    while n > 0:
        d -= dt.timedelta(days=1)
        if d.weekday() < 5: n -= 1
    return d

def _next_weekday(d):
    d += dt.timedelta(days=1)
    while d.weekday() >= 5: d += dt.timedelta(days=1)
    return d

def last_weekday_of_month(y, m, wd):
    d = dt.date(y + (m == 12), (m % 12) + 1, 1) - dt.timedelta(days=1)
    while d.weekday() != wd: d -= dt.timedelta(days=1)
    return d

def expiry_for(kind, y, m):
    """DEMO expiry rules (check exchange circulars in live mode)."""
    if kind == "MCX":
        d = dt.date(y, m, 19)
        while d.weekday() >= 5: d -= dt.timedelta(days=1)
        return d
    if kind == "CDS":
        d = dt.date(y + (m == 12), (m % 12) + 1, 1) - dt.timedelta(days=1)
        while d.weekday() >= 5: d -= dt.timedelta(days=1)
        return d
    return last_weekday_of_month(y, m, 1)  # NSE: last Tuesday

def contract_months(kind, today=None, n=3):
    today = today or dt.date.today()
    y, m, out = today.year, today.month, []
    while len(out) < n:
        e = expiry_for(kind, y, m)
        if e >= today: out.append(e)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out

def fut_symbol(u, exp):
    return f"{u}{exp:%y%b}FUT".upper()

class Market:
    def __init__(self, days=10, speed=None):
        self.lock = threading.RLock()
        self.speed = speed or config.DEMO_SPEED
        self.ticks_per_min = max(1, round(60 / self.speed))
        self.inst, self.st, self.candles, self.order = {}, {}, {}, []
        self.rng = random.Random(11)
        self.today = dt.date.today()
        self.bhav = {}           # date -> {sym: dict}
        self.opts = set(); self._dv = {}; self.ext = {}; self.ext_daily = {}
        self._build()
        self._history(days)
        self.tick_i = 0
        self._plan_minute()

    # ---------- instruments ----------
    def _add(self, sym, exch, seg, kind, sector, price, vol, sig, **kw):
        self.inst[sym] = dict(symbol=sym, exch=exch, segment=seg, kind=kind, sector=sector, base=price,
                              vol=vol, sigma=sig, lot=kw.pop("lot", 1), **kw)
        self.st[sym] = dict(price=price, prev_close=price, day_open=price, day_high=price, day_low=price, day_vol=0,
                            oi=0, prev_oi=0, buy=1.0, sell=1.0, reg=None, k=1.0, dev=0.0)
        self.candles[sym] = []
        self.order.append(sym)

    def _build(self):
        for s, p, sg in GLOBAL: self._add(s, "GLOBAL", "GLOBAL", "GLOBAL", "Global", p, 0, sg)
        for s, sec, p, v, sg in EQ: self._add(s, "NSE", "NSE_EQ", "EQ", sec, p, v, sg, lot=1, band=.10)
        for s, sec, p, v, sg in SMALL: self._add(s, "NSE", "NSE_EQ", "EQ", sec, p, v, sg, lot=1, band=.05, small=True)
        for s, p, sg in IDX: self._add(s, "NSE" if s != "SENSEX" else "BSE", "INDEX", "IDX", "Index", p, 0, sg)
        # derived: MCX commodities, NSE currency
        for s, (par, base) in MCX.items():
            self._add(s, "MCX", "MCX", "COM", "Commodity", base, 800, .02, parents=par, devsig=.0003, lot=LOT[s])
            self._calibrate(s)
        for s_, (par, base) in CUR.items():
            self._add(s_, "CDS", "CDS", "CUR", "Currency", base, 3000, .01, parents=par, devsig=.00004, lot=LOT[s_])
            self._calibrate(s_)
        # futures: current / next / next-next month
        for u in FNO_EQ + list(MCX) + list(CUR):
            kind = "MCX" if u in MCX else "CDS" if u in CUR else "NSE"
            for i, exp in enumerate(contract_months(kind, self.today)):
                sym = fut_symbol(u, exp)
                base = self.inst[u]["base"] * (1 + (.0035 if kind != "MCX" else .002) * (i + 1))
                bse = u == "SENSEX"
                seg = {"NSE": "BSE_FO" if bse else "NSE_FO", "MCX": "MCX", "CDS": "CDS"}[kind]
                self._add(sym, {"NSE": "BFO" if bse else "NFO", "MCX": "MCX", "CDS": "CDS"}[kind], seg, "FUT", self.inst[u]["sector"], base,
                          max(300, self.inst[u]["vol"] * .3), .01, parents=[(u, 1)], devsig=.0004, lot=LOT.get(u, 1),
                          underlying=u, expiry=str(exp), tag=["CUR", "NEXT", "NEXT2"][i])
                self._calibrate(sym)
                self.st[sym]["oi"] = self.st[sym]["prev_oi"] = self.rng.randint(80, 400) * 10000 // 10

    def _calibrate(self, sym):
        m = self.inst[sym]; v = 1.0
        for p, pw in m["parents"]: v *= self.st[p]["price"] ** pw
        self.st[sym]["k"] = m["base"] / v

    # ---------- minute engine ----------
    def _minute_price(self, sym, first_of_day, new):
        m, s, r = self.inst[sym], self.st[sym], self.rng
        if "parents" in m:
            v = s["k"]
            for p, pw in m["parents"]: v *= new[p] ** pw
            s["dev"] += -.08 * s["dev"] + r.gauss(0, m["devsig"])
            if m["kind"] == "COM" and r.random() < .0025: s["dev"] += r.choice([-1, 1]) * r.uniform(.002, .005)  # divergence shock
            return v * (1 + s["dev"])
        sg = m["sigma"] / 100
        ret = r.gauss(0, sg) - .0009 * math.log(s["price"] / m["base"])
        if first_of_day: ret += r.gauss(0, sg * 6)
        if s["reg"]:
            g = s["reg"]
            if g["type"] == "pump": ret += g["dir"] * sg * .9
            if g["type"] == "circuit": ret += g["dir"] * sg * 2
        p = s["price"] * (1 + ret)
        if "band" in m:
            hi, lo = s["prev_close"] * (1 + m["band"]), s["prev_close"] * (1 - m["band"])
            p = min(max(p, lo), hi)
        return p

    def _regimes(self):
        r = self.rng
        for sym, s in self.st.items():
            g = s["reg"]
            if g:
                g["left"] -= 1
                if g["left"] <= 0: s["reg"] = None
        if r.random() < .05:
            c = [x for x in self.order if self.inst[x]["kind"] == "EQ" and not self.st[x]["reg"]]
            if c:
                sym = r.choice(c); small = self.inst[sym].get("small")
                t = r.choices(["pump", "spoof", "circuit"], [5, 3, 2 if small else 0])[0]
                if t == "circuit" and not small: t = "pump"
                self.st[sym]["reg"] = dict(type=t, dir=r.choice([1, 1, -1]), left=r.randint(30, 80) if t == "circuit" else r.randint(5, 16),
                                           mult=r.uniform(4, 12), imb=r.uniform(2.5, 8))

    def _frac(self, idx):
        x = idx / SESSION_MIN
        return .55 + 1.7 * (x - .5) ** 2 * 2.2 + (.8 if idx < 20 else 0)  # U-shape

    def _plan(self, ts, idx, first):
        """Plan the next minute candle for every instrument (open, close, wick, volume)."""
        new, plan = {}, {}
        drivers = [x for x in self.order if "parents" not in self.inst[x]]
        derived = [x for x in self.order if "parents" in self.inst[x]]
        for sym in drivers: new[sym] = self._minute_price(sym, first, new)
        for sym in derived: new[sym] = self._minute_price(sym, first, new)
        for sym in self.order:
            m, s, r = self.inst[sym], self.st[sym], self.rng
            o = s["price"]; c = new[sym]
            if first:
                s["prev_close"] = s["price"]; s["day_open"] = o = c; s["day_high"] = s["day_low"] = c
                s["day_vol"] = 0; s["prev_oi"] = s["oi"]
            wick = (m["sigma"] if "sigma" in m else .02) / 100 * .6
            h = max(o, c) * (1 + abs(r.gauss(0, wick))); l = min(o, c) * (1 - abs(r.gauss(0, wick)))
            vol = 0
            if m["vol"]:
                vol = m["vol"] * self._frac(idx) * math.exp(r.gauss(0, .45))
                g = s["reg"]
                if g and g["type"] in ("pump", "circuit"): vol *= g["mult"]
                vol = int(vol)
            plan[sym] = [ts, o, h, l, c, vol, s["oi"]]
        return plan

    def _depth_totals(self, sym):
        """Update total buy / sell quantities (random walk around a regime-driven ratio)."""
        m, s, r = self.inst[sym], self.st[sym], self.rng
        if not m["vol"]: return
        base = m["vol"] * 9
        ratio = 1.0
        g = s["reg"]
        if g:
            if g["type"] == "pump": ratio = g["imb"] if g["dir"] > 0 else 1 / g["imb"]
            if g["type"] == "spoof": ratio = g["imb"] * 1.3
            if g["type"] == "circuit": ratio = 40 if g["dir"] > 0 else 1 / 40
        lr = math.log(max(s["buy"], 1) / max(s["sell"], 1))
        lr += .35 * (math.log(ratio) - lr) + r.gauss(0, .12)
        tot = base * math.exp(r.gauss(0, .15))
        e = math.exp(lr)
        s["buy"], s["sell"] = tot * e / (1 + e) * 2, tot / (1 + e) * 2
        if g and g["type"] == "circuit": s["sell" if g["dir"] > 0 else "buy"] = 0.0

    def _history(self, days):
        d = _weekday_back(self.today - dt.timedelta(days=1), days)
        day_n = 0
        for _ in range(days):
            self._run_day(d, SESSION_MIN)
            d = _next_weekday(d); day_n += 1
        # today (partial) - only a few minutes to start with, then live
        self.vdate = d
        self.vidx = 0
        self._run_day(d, 60)
        self.vidx = 60
        self._persist_vault()

    def _run_day(self, d, minutes):
        # bhavcopy bookkeeping at end of day
        start = dt.datetime.combine(d, dt.time(9, 15))
        for i in range(minutes):
            ts = start + dt.timedelta(minutes=i)
            self._regimes()
            plan = self._plan(ts, i, i == 0)
            for sym, cd in plan.items(): self._commit(sym, cd, plan_final=True)
            for sym in self.order: self._depth_totals(sym)
        if minutes == SESSION_MIN: self._eod(d)

    def _commit(self, sym, cd, plan_final=True):
        s = self.st[sym]
        s["price"] = cd[4]; s["day_high"] = max(s["day_high"], cd[2]); s["day_low"] = min(s["day_low"], cd[3])
        s["day_vol"] += cd[5]
        if self.inst[sym]["kind"] == "FUT":
            ch = self.rng.gauss(0, .003) + (.0015 if cd[4] > cd[1] else -.0015) * (1 if self.rng.random() < .65 else -1)
            s["oi"] = max(1000, int(s["oi"] * (1 + ch)))
            cd[6] = s["oi"]
        self.candles[sym].append(cd)

    def _eod(self, d):
        rows = {}
        for sym in self.order:
            m = self.inst[sym]
            if m["kind"] != "EQ": continue
            r = _rng("bhav", sym, d)
            tq = self.st[sym]["day_vol"]; dq = int(tq * r.uniform(.22, .72))
            rows[sym] = dict(symbol=sym, close=round(self.st[sym]["price"], 2), traded_qty=tq, delivered_qty=dq, delivery_pct=round(dq / tq * 100, 2) if tq else 0)
        self.bhav[str(d)] = rows

    def _persist_vault(self):
        import csv
        for sym, cd in self.candles.items():
            with open(config.VAULT / "ohlc_1m" / f"{sym}.csv", "w", newline="") as f:
                w = csv.writer(f); w.writerow(["datetime", "open", "high", "low", "close", "volume", "oi"])
                for c in cd[:-1]: w.writerow([dt.datetime.fromtimestamp(c[0]).isoformat() if isinstance(c[0], (int, float)) else c[0].isoformat()] + [round(x, 2) for x in c[1:]])
        for d, rows in self.bhav.items():
            with open(config.VAULT / "bhavcopy" / f"{d}.csv", "w", newline="") as f:
                w = csv.writer(f); w.writerow(["symbol", "close", "traded_qty", "delivered_qty", "delivery_pct"])
                for r in rows.values(): w.writerow([r["symbol"], r["close"], r["traded_qty"], r["delivered_qty"], r["delivery_pct"]])

    # ---------- live ticking ----------
    def _plan_minute(self):
        d = self.vdate
        ts = dt.datetime.combine(d, dt.time(9, 15)) + dt.timedelta(minutes=self.vidx)
        self._regimes()
        self.plan = self._plan(ts, self.vidx, self.vidx == 0)
        for sym, cd in self.plan.items():
            live = [ts, cd[1], cd[1], cd[1], cd[1], 0, cd[6]]
            self.candles[sym].append(live)
        self.tick_i = 0

    def step(self):
        """Advance one real second."""
        with self.lock:
            self.tick_i += 1
            n, r = self.ticks_per_min, self.rng
            frac = min(1.0, self.tick_i / n)
            for sym in self.order:
                p = self.plan[sym]; live = self.candles[sym][-1]; s = self.st[sym]
                if frac >= 1: price = p[4]; live[2], live[3] = p[2], p[3]
                else:
                    wick = (p[2] - p[3]) * .35
                    price = min(max(p[1] + (p[4] - p[1]) * frac + r.gauss(0, wick), p[3]), p[2])
                live[4] = price; live[2] = max(live[2], price); live[3] = min(live[3], price)
                dv = int(p[5] * frac) - live[5]; live[5] += dv
                s["price"] = price; s["day_high"] = max(s["day_high"], price); s["day_low"] = min(s["day_low"], price)
                s["day_vol"] += max(0, dv)
                if self.inst[sym]["kind"] == "FUT" and frac >= 1: s["oi"] = max(1000, int(s["oi"] * (1 + r.gauss(0, .003) + (.0015 if p[4] > p[1] else -.0015)))); live[6] = s["oi"]
                self._depth_totals(sym)
            if frac >= 1:
                self.vidx += 1
                if self.vidx >= SESSION_MIN:
                    self._eod(self.vdate); self.vdate = _next_weekday(self.vdate); self.vidx = 0
                self._plan_minute()
            if self.opts:
                from . import options as _o
                for osym in list(self.opts):
                    try:
                        px = _o.price_for(self, osym); st_ = self.st[osym]
                        st_["price"] = px; st_["day_high"] = max(st_["day_high"], px); st_["day_low"] = min(st_["day_low"], px)
                    except Exception: pass
            return self.now()

    def now(self):
        return dt.datetime.combine(self.vdate, dt.time(9, 15)) + dt.timedelta(minutes=self.vidx)

    # ---------- queries ----------
    def resolve(self, token, create=False):
        """'NIFTY:CUR' / 'CRUDEOIL:NEXT' -> actual contract symbol. Option symbols register themselves. create=True builds unknown stocks."""
        token = token.strip().upper() if isinstance(token, str) else token
        if token not in self.inst and _OPT.match(token or ""):
            return self.register_option(token)
        from . import extfeed
        if token not in self.inst and extfeed.is_ext_token(token or "") and config.env("EXTDATA", "ON").upper() != "OFF": return self.register_ext(token)
        if create and token not in self.inst and ":" not in token:
            return self.ensure(token)
        if ":" in token:
            u, tag = token.split(":", 1)
            for s, m in self.inst.items():
                if m.get("underlying") == u and m.get("tag") == tag.upper().replace("NN", "NEXT2"): return s
            raise KeyError(token)
        if token not in self.inst: raise KeyError(token)
        return token

    def register_ext(self, token):
        """Instrument whose prices come from Yahoo Finance / Fyers / Flattrade (real data; charts, watchlists, backtests, paper trading)."""
        from . import extfeed
        prov, spec, disp = extfeed.split(token); key = disp
        if key in self.inst: return key
        with self.lock:
            if key in self.inst: return key
            hist = extfeed.history(prov, spec, "1m", 5)
            if len(hist) < 5: raise KeyError(token)
            try: daily = extfeed.history(prov, spec, "1d", 400, daily=True)
            except Exception: daily = []
            px = hist[-1][4]
            self.inst[key] = dict(symbol=key, exch=prov.upper(), segment="GLOBAL", kind="GLOBAL", sector="Global (" + prov + ")", base=px, vol=1, sigma=0, lot=1, ext=dict(provider=prov, spec=spec, last=0.0, note=extfeed.NOTE.get(key, "")))
            self.st[key] = dict(price=px, prev_close=hist[0][1], day_open=hist[0][1], day_high=px, day_low=px, day_vol=0, oi=0, prev_oi=0, buy=1.0, sell=1.0, reg=None, k=1.0, dev=0.0)
            self.candles[key] = hist; self.ext_daily[key] = daily; self.ext[key] = key; self._ext_state(key, None)
        return key

    def _ext_state(self, key, info):
        """Refresh quote state from the candles (and the provider's quote if given)."""
        c = self.candles[key]; s = self.st[key]; last = c[-1]; today = [x for x in c if x[0].date() == last[0].date()]
        s["price"] = (info or {}).get("price") or last[4]; s["day_open"] = today[0][1]; s["day_high"] = max(x[2] for x in today); s["day_low"] = min(x[3] for x in today); s["day_vol"] = sum(x[5] for x in today)
        prev = [x for x in c if x[0].date() < last[0].date()]
        s["prev_close"] = (info or {}).get("prev_close") or (prev[-1][4] if prev else today[0][1])

    def refresh_ext(self, key):
        from . import extfeed
        m = self.inst[key]["ext"]
        try:
            new, info = extfeed.recent(m["provider"], m["spec"])
        except Exception as e: m["error"] = str(e)[:120]; return False
        with self.lock:
            c = self.candles[key]; have = {x[0]: i for i, x in enumerate(c)}
            for x in new:
                if x[0] in have: c[have[x[0]]] = x
                elif x[0] > c[-1][0]: c.append(x)
            if len(c) > 12000: del c[:len(c) - 12000]
            self._ext_state(key, info); m["error"] = ""; m["last"] = time.time()
        return True

    def register_option(self, sym):
        mt = _OPT.match(sym)
        if not mt: raise KeyError(sym)
        u, dd, mon, yy, k, typ = mt.groups()
        if u not in self.inst: raise KeyError(sym)
        exp = dt.datetime.strptime(f"{dd}{mon}{yy}", "%d%b%y").date()
        um = self.inst[u]
        seg = "MCX" if u in MCX else "CDS" if u in CUR else "BSE_FO" if u == "SENSEX" else "NSE_FO"
        with self.lock:
            if sym in self.inst: return sym
            self.inst[sym] = dict(symbol=sym, exch={"MCX": "MCX", "CDS": "CDS", "BSE_FO": "BFO"}.get(seg, "NFO"), segment=seg, kind="OPT", sector=um["sector"], base=0, vol=0,
                                  sigma=0, lot=LOT.get(u, 1), underlying=u, strike=float(k), otype=typ, expiry=str(exp), tag="")
            from . import options as _o
            px = _o.price_for(self, sym)
            self.st[sym] = dict(price=px, prev_close=px, day_open=px, day_high=px, day_low=px, day_vol=0, oi=0, prev_oi=0, buy=1.0, sell=1.0, reg=None, k=1.0, dev=0.0)
            self.opts.add(sym)
        return sym

    def ensure(self, sym, hint=None):
        """Create a simulated instrument on the fly (any stock / commodity / currency name) so watchlists have no symbol limit."""
        sym = sym.strip().upper()
        if sym in self.inst: return sym
        if not re.fullmatch(r"[A-Z0-9&\-_.]{1,30}", sym): raise KeyError(sym)
        from . import catalog
        meta = catalog.META.get(sym, {})
        with self.lock:
            if sym in self.inst: return sym
            r = _rng("dyn", sym)
            seg = meta.get("segment", "NSE_EQ")
            price = meta.get("price") or round(math.exp(r.uniform(math.log(30), math.log(6000))), 2)
            vol = meta.get("vol") or int(max(150, 9e5 / price * r.uniform(.5, 1.5)))
            sig = meta.get("sigma") or round(r.uniform(.04, .10), 3)
            kind = {"NSE_EQ": "EQ", "MCX": "COM", "CDS": "CUR"}.get(seg, "EQ")
            self._add(sym, {"NSE_EQ": "NSE", "MCX": "MCX", "CDS": "CDS"}.get(seg, "NSE"), seg, kind, meta.get("sector", "Unlisted (demo)"), price, vol, sig,
                      lot=meta.get("lot", 1), **({"band": .10} if kind == "EQ" else {}))
            self._backfill(sym)
        return sym

    def _backfill(self, sym, days=6):
        """Simulated history for a late-added instrument, aligned to the market's existing timestamps."""
        m, s, r = self.inst[sym], self.st[sym], self.rng
        ts_all = [c[0] for c in self.candles["NIFTY"]][:-1]            # committed minutes (live minute excluded)
        dates = sorted({t.date() for t in ts_all})[-days:]
        sg = m["sigma"] / 100; p = m["base"]; cd = self.candles[sym]; prev = None; dayv = 0
        for t in ts_all:
            d = t.date()
            if d not in dates: continue
            if prev != d:
                if prev is not None and prev < self.vdate and m["kind"] == "EQ":
                    tq = dayv; dq = int(tq * _rng("bhav", sym, prev).uniform(.22, .72))
                    self.bhav.setdefault(str(prev), {})[sym] = dict(symbol=sym, close=round(p, 2), traded_qty=tq, delivered_qty=dq, delivery_pct=round(dq / tq * 100, 2) if tq else 0)
                if prev is not None: s["prev_close"] = p
                prev, dayv = d, 0; s["day_open"] = s["day_high"] = s["day_low"] = p * (1 + r.gauss(0, sg * 6)); p = s["day_open"]; s["day_vol"] = 0
            o = p; p = max(.05, p * (1 + r.gauss(0, sg) - .0009 * math.log(p / m["base"])))
            h = max(o, p) * (1 + abs(r.gauss(0, sg * .6))); l = min(o, p) * (1 - abs(r.gauss(0, sg * .6)))
            v = int(m["vol"] * self._frac(len(cd) % SESSION_MIN) * math.exp(r.gauss(0, .45))) if m["vol"] else 0
            cd.append([t, o, h, l, p, v, 0]); dayv += v
            s["day_high"] = max(s["day_high"], h); s["day_low"] = min(s["day_low"], l); s["day_vol"] += v
        s["price"] = p
        if prev == self.vdate:   # today partial
            pass
        # live minute
        lt = self.candles["NIFTY"][-1][0]; c1 = p * (1 + r.gauss(0, sg))
        self.plan[sym] = [lt, p, max(p, c1) * 1.0005, min(p, c1) * .9995, c1, int(m["vol"] * .8) if m["vol"] else 0, 0]
        cd.append([lt, p, p, p, p, 0, 0])

    def day_ohlc(self, sym):
        """Previous day and current day OHLC from the minute history."""
        sym = self.resolve(sym); days = {}
        with self.lock:
            for c in self.candles.get(sym, []):
                d = c[0].date(); x = days.get(d)
                if not x: days[d] = [c[1], c[2], c[3], c[4], c[5]]
                else: x[1] = max(x[1], c[2]); x[2] = min(x[2], c[3]); x[3] = c[4]; x[4] += c[5]
        ks = sorted(days); cur = days.get(self.vdate); prev = days.get(ks[-2]) if cur and len(ks) > 1 else (days.get(ks[-1]) if ks and not cur else None)
        f = lambda x: dict(open=round(x[0], 2), high=round(x[1], 2), low=round(x[2], 2), close=round(x[3], 2), volume=int(x[4])) if x else None
        return dict(prev=f(prev), today=f(cur))

    def quote(self, sym):
        sym = self.resolve(sym)
        m, s = self.inst[sym], self.st[sym]
        ltp = s["price"]; pc = s["prev_close"]
        up = pc * (1 + m["band"]) if "band" in m else None
        lo = pc * (1 - m["band"]) if "band" in m else None
        circuit = "UPPER" if up and ltp >= up * .9995 else "LOWER" if lo and ltp <= lo * 1.0005 else ""
        buy, sell = s["buy"], s["sell"]
        imb = 0.0
        if min(buy, sell) > 0: imb = (max(buy, sell) / min(buy, sell) - 1) * 100
        elif max(buy, sell) > 0: imb = 9999.0
        return dict(symbol=sym, exch=m["exch"], segment=m["segment"], kind=m["kind"], sector=m["sector"], lot=m["lot"],
                    ltp=round(ltp, 2), open=round(s["day_open"], 2), high=round(s["day_high"], 2), low=round(s["day_low"], 2),
                    prev_close=round(pc, 2), chg=round(ltp - pc, 2), chg_pct=round((ltp / pc - 1) * 100, 2), volume=int(s["day_vol"]),
                    buy_qty=int(buy), sell_qty=int(sell), imbalance_pct=round(imb, 1),
                    imbalance_dir="BUY" if buy > sell else "SELL", oi=int(s["oi"]), prev_oi=int(s["prev_oi"]),
                    oi_chg_pct=round((s["oi"] / s["prev_oi"] - 1) * 100, 2) if s["prev_oi"] else 0.0,
                    circuit=circuit, expiry=m.get("expiry", ""), underlying=m.get("underlying", ""), tag=m.get("tag", ""),
                    upper_band=round(up, 2) if up else None, lower_band=round(lo, 2) if lo else None)

    def depth(self, sym):
        sym = self.resolve(sym); s, m = self.st[sym], self.inst[sym]
        r = _rng("depth", sym, self.vidx, self.tick_i)
        ltp = s["price"]; step = max(TICK, round(ltp * .0003 / TICK) * TICK)
        buy, sell = s["buy"], s["sell"]
        reg = s["reg"] or {}
        def side(total, sign, spoof=False):
            out, w = [], [r.uniform(.5, 1.5) for _ in range(5)]
            vis = total * .4; sw = sum(w)
            for i in range(5):
                p = ltp + sign * step * (i + 1)
                q = vis * w[i] / sw
                if spoof and i == 4:
                    p = ltp * (1 - .012); q = total * .6
                out.append(dict(price=round(p, 2), qty=int(q), orders=r.randint(1, 40)))
            return out
        spoof = reg.get("type") == "spoof"
        return dict(symbol=sym, ltp=round(ltp, 2), bids=side(buy, -1, spoof), asks=side(sell, 1),
                    total_buy=int(buy), total_sell=int(sell), spoof_wall=spoof)

    def buildup(self, sym):
        """Long/Short buildup etc. from price change vs OI change (futures)."""
        q = self.quote(sym)
        if q["kind"] != "FUT" and q["oi"] == 0:
            u = q["symbol"]
            fut = next((s for s, m in self.inst.items() if m.get("underlying") == u and m.get("tag") == "CUR"), None)
            if fut: q = self.quote(fut)
            else: return dict(symbol=sym, state="N/A", price_chg_pct=q["chg_pct"], oi_chg_pct=0)
        p, o = q["chg_pct"], q["oi_chg_pct"]
        state = ("Long Buildup" if p >= 0 and o >= 0 else "Short Buildup" if p < 0 and o >= 0 else
                 "Short Covering" if p >= 0 and o < 0 else "Long Unwinding")
        return dict(symbol=q["symbol"], state=state, price_chg_pct=p, oi_chg_pct=o)

    TF = {"1m": 1, "3m": 3, "5m": 5, "15m": 15, "30m": 30, "60m": 60, "1D": None}

    def candles_tf(self, sym, tf="5m", limit=300):
        sym = self.resolve(sym)
        with self.lock: raw = [list(c) for c in (self.ext_daily.get(sym) if tf == "1D" and self.ext_daily.get(sym) else self.candles[sym])]
        if tf == "1m": out = raw
        else:
            out, cur, key = [], None, None
            n = self.TF[tf]
            for c in raw:
                t = c[0]
                if n is None: k = t.date()
                else:
                    mins = (t.hour * 60 + t.minute) - (9 * 60 + 15)
                    k = (t.date(), mins // n)
                if k != key:
                    if cur: out.append(cur)
                    cur, key = list(c), k
                else:
                    cur[2] = max(cur[2], c[2]); cur[3] = min(cur[3], c[3]); cur[4] = c[4]; cur[5] += c[5]; cur[6] = c[6]
            if cur: out.append(cur)
        return [dict(t=c[0].isoformat(), o=round(c[1], 2), h=round(c[2], 2), l=round(c[3], 2), c=round(c[4], 2), v=int(c[5]), oi=int(c[6])) for c in out[-limit:]]

    def raw_candles(self, sym, tf="5m", limit=5000):
        return self.candles_tf(sym, tf, limit)

    def daily_volumes(self, sym, n=5):
        """Completed-day volumes (most recent last), excluding today."""
        sym = self.resolve(sym); key = (sym, self.vdate)
        vols = self._dv.get(key)
        if vols is None:
            days = {}
            with self.lock:
                for c in self.candles[sym]: days[c[0].date()] = days.get(c[0].date(), 0) + c[5]
            vols = [v for d, v in sorted(days.items()) if d < self.vdate]; self._dv[key] = vols
        return vols[-n:]

    def latest_bhav(self, sym):
        ds = sorted(d for d in self.bhav if d < str(self.vdate))
        return self.bhav[ds[-1]].get(sym) if ds else None

    def session_fraction(self):
        return max(.02, min(1.0, (self.vidx + 1) / SESSION_MIN))

    def symbols(self, kinds=None):
        return [s for s in self.order if not kinds or self.inst[s]["kind"] in kinds]
