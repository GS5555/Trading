"""Multi-agent organisation: Tier 3 specialist bots -> Tier 2 department heads -> Tier 1 CEO.
Agents only ADVISE. Orders always pass through the Router's hard-coded RiskGuard (daily loss, order size, kill switch)."""
import math, time, json, collections, datetime as dt, traceback
from . import indicators as I, feeds, options, config, store
from . import strategy as ST

def _verdict(score): return "BULLISH" if score >= 15 else "BEARISH" if score <= -15 else "NEUTRAL"
def rep(agent, tier, score, conf, reasons, data=None, **extra):
    score = max(-100, min(100, round(score, 1)))
    return dict(agent=agent, tier=tier, score=score, confidence=int(max(0, min(100, conf))), verdict=_verdict(score), reasons=reasons, data=data or {}, **extra)

class Brain:
    HEADS = ["technical", "news_event", "sentiment_flow", "rnd"]
    def __init__(self, market, router, watch, runner):
        self.m, self.router, self.w, self.runner = market, router, watch, runner
        self.rules = config.load_json("agent_rules.json", dict(weights=dict(technical=1.0, news_event=.8, sentiment_flow=1.0, rnd=.6), min_score=25, min_agree=2,
                                                               risk_per_trade_pct=1.0, rr=2.0, manipulation_block=55))
        self.status = {}
        self._cache = {}
        self._last_review_id = 0
        self.autopilot = dict(on=False, max_trades=5, done=0, day=None, log=[])
        self.activity = collections.defaultdict(lambda: collections.deque(maxlen=40))
        self.focus = ["NIFTY", "BANKNIFTY", "RELIANCE"]
        self.kit = None; self.eia = None; self.xmon = None

    def _run(self, name, fn, *a, **k):
        if not self.kit.is_enabled_sk(name):
            self.status[name] = dict(ok=None, last=store.now(), msg="Disabled by you"); return None
        t = time.time()
        try:
            r = fn(*a, **k); ms = int((time.time() - t) * 1000); self.status[name] = dict(ok=True, last=store.now(), ms=ms, msg="OK")
            self.activity[name].appendleft(dict(time=store.now(), msg=f"Ran OK in {ms} ms" + (f" on {a[0]}" if a and isinstance(a[0], str) else "") + self._sum(r))); return r
        except Exception as e:
            self.status[name] = dict(ok=False, last=store.now(), msg=str(e)[:150]); self.activity[name].appendleft(dict(time=store.now(), msg="ERROR: " + str(e)[:120]))
            store.add_journal(name, f"Bot crashed: {type(e).__name__}", str(e)[:200], "Skipped this bot for the current decision; the other bots carried on. Check the data feed for this symbol.")
            return None

    @staticmethod
    def _sum(r):
        if isinstance(r, list): return f" -> {len(r)} item(s)"
        if isinstance(r, dict):
            if "score" in r and "verdict" in r: return f" -> {r['verdict']} ({r['score']})"
            if "suggestion" in r: return f" -> {r['suggestion']}"
            if "action" in r: return f" -> {r['action']}"
        return ""

    def heartbeat(self):
        """Runs every bot on a schedule so every agent page shows live activity."""
        self._run("Scanner", self.scanner)
        for u in ("NIFTY", "BANKNIFTY"): self._run("Option Chain & Greeks Strike-Selector", self.strike_selector, u, 1)
        for sym in self.focus:
            for nm, fn in (("Order-Book & Buildup Bot", self.orderbook), ("News Reader Bot", self.news_bot), ("X & Institutional Tracker Bot", self.tweet_bot), ("Event Calendar Bot", self.event_bot),
                           ("Stock Insight Bot", self.stock_insight), ("Derivatives & Technical Head", self.technical_head), ("News/Event Head", self.news_event_head), ("Sentiment & Order-Flow Head", self.sentiment_head), ("R&D Head", self.rnd_head)):
                self._run(nm, fn, sym)
        self._run("EIA Agent", self.eia_agent); self._run("X Agent", self.x_agent)
        self._run("US Bot", self.us_bot); self._run("India Bot", self.india_bot); self._run("Cross-Market Comparator Bot", self.comparator)
        for r in self.w.filtered()[:3]: self._run("Auditor", self.auditor, r["symbol"])
        n = self._run("Mistake Bot", self.review_mistakes)

    # ================= TIER 3 =================
    def _bars(self, sym, tf="5m", n=200): return self.m.candles_tf(sym, tf, n)

    def stats(self, sym, tf="5m"):
        b = self._bars(sym, tf, 300)
        c = [x["c"] for x in b]; h = [x["h"] for x in b]; l = [x["l"] for x in b]; v = [x["v"] for x in b]
        s20, s50, r = I.sma(c, 20), I.sma(c, 50), I.rsi(c, 14)
        a = I.atr(h, l, c, 14)
        return dict(close=c[-1], sma20=s20[-1], sma50=s50[-1], rsi=r[-1], atr=a[-1] or c[-1] * .004, hi20=max(h[-21:-1]) if len(h) > 21 else h[-1],
                    lo20=min(l[-21:-1]) if len(l) > 21 else l[-1], vwap=I.vwap(h, l, c, v)[-1] if sum(v) else c[-1], n=len(c))

    def scanner(self, kinds=("EQ", "FUT"), min_rel=0.0, limit=15):
        out = []
        for sym in self.m.symbols(kinds):
            q = self.m.quote(sym)
            try: s = self.stats(sym)
            except Exception: continue
            if s["sma50"] is None or s["rsi"] is None: continue
            score, tags = 0, []
            if s["close"] > s["sma20"] > s["sma50"]: score += 25; tags.append("uptrend")
            elif s["close"] < s["sma20"] < s["sma50"]: score -= 25; tags.append("downtrend")
            if s["close"] > s["hi20"]: score += 20; tags.append("20-bar breakout")
            if s["close"] < s["lo20"]: score -= 20; tags.append("20-bar breakdown")
            if s["rsi"] > 70: tags.append("RSI overbought")
            if s["rsi"] < 30: tags.append("RSI oversold")
            rel = self.w.variables(sym)[1]["vol_rel"] if q["kind"] == "EQ" else 0
            if rel >= 3: tags.append(f"volume {rel}x normal"); score += 10 if score >= 0 else -10
            if q["imbalance_pct"] >= 100: tags.append(f"{q['imbalance_dir'].lower()} imbalance {q['imbalance_pct']:.0f}%")
            if tags and rel >= min_rel: out.append(dict(symbol=sym, ltp=q["ltp"], chg_pct=q["chg_pct"], rsi=round(s["rsi"], 1), score=score, vol_rel=rel, tags=tags))
        return sorted(out, key=lambda r: -abs(r["score"]))[:limit]

    def strike_selector(self, underlying, bias):
        ch = options.chain(self.m, underlying); spot = ch["spot"]; rows = {r["strike"]: r for r in ch["rows"]}
        want_call = bias >= 0
        side = "CE" if want_call else "PE"
        # prefer delta ~0.45 (ATM / 1 strike OTM), with OI wall on the opposite side as the stop reference
        best = min(ch["rows"], key=lambda r: abs(abs(r[side.lower()]["delta"]) - .45))
        g = best[side.lower()]
        support = ch["highest_pe_oi"] if want_call else ch["highest_ce_oi"]
        iv_itm = [r[side.lower()]["iv"] for r in ch["rows"] if r["moneyness"] == "ITM"]; iv_otm = [r[side.lower()]["iv"] for r in ch["rows"] if r["moneyness"] == "OTM"]
        reasons = [f"PCR {ch['pcr']} ({'bullish' if ch['pcr'] > 1.1 else 'bearish' if ch['pcr'] < .9 else 'balanced'}), max pain {ch['max_pain']}",
                   f"Highest PUT OI (support) at {ch['highest_pe_oi']}, highest CALL OI (resistance) at {ch['highest_ce_oi']}",
                   f"Largest fresh OI addition: calls at {ch['max_ce_oi_add']}, puts at {ch['max_pe_oi_add']}",
                   f"IV: ITM ~{sum(iv_itm) / max(1, len(iv_itm)):.1f}%, ATM {rows[ch['atm']][side.lower()]['iv']}%, OTM ~{sum(iv_otm) / max(1, len(iv_otm)):.1f}%",
                   f"Chosen {best['strike']} {side}: delta {g['delta']}, gamma {g['gamma']}, theta {g['theta']}/day, vega {g['vega']}"]
        bonus = 12 if (want_call and ch["pcr"] > 1.1) or (not want_call and ch["pcr"] < .9) else -8 if abs(ch["pcr"] - 1) > .1 else 0
        return dict(underlying=ch["underlying"], expiry=ch["expiry"], suggestion=f"{ch['underlying']} {best['strike']} {side}", strike=best["strike"], type=side,
                    premium=g["ltp"], stop_reference=support, pcr=ch["pcr"], reasons=reasons, alignment=bonus, futures_alt=f"{ch['underlying']} current-month future")

    def orderbook(self, sym):
        q = self.m.quote(sym); d = self.m.depth(sym); bu = self.m.buildup(sym)
        score, reasons = 0, [f"Total buyers {q['buy_qty']:,} vs sellers {q['sell_qty']:,} (imbalance {q['imbalance_pct']:.0f}% {q['imbalance_dir'].lower()}-heavy)"]
        if q["kind"] != "IDX" and q["buy_qty"] + q["sell_qty"] > 2:
            sgn = 1 if q["imbalance_dir"] == "BUY" else -1
            score += sgn * min(40, math.log1p(q["imbalance_pct"] / 25) * 14)
        st = bu["state"]
        if st != "N/A":
            reasons.append(f"{st}: price {bu['price_chg_pct']:+.2f}%, open interest {bu['oi_chg_pct']:+.2f}%")
            score += dict({"Long Buildup": 30, "Short Covering": 15, "Short Buildup": -30, "Long Unwinding": -15}).get(st, 0)
        return rep("Order-Book & Buildup Bot", 3, score, 60, reasons, dict(buildup=bu, depth=d))

    def news_bot(self, sym):
        sec = self.m.inst[self.m.resolve(sym)]["sector"]
        items = [n for n in feeds.news(self.m.now()) if n["sector"] in (sec, "Index", "Global")]
        sc = sum(n["sentiment"] * (1 if n["sector"] == sec else .5) for n in items)
        return rep("News Reader Bot", 3, sc * 12, 40 + 6 * len(items), [f"{n['time']} {n['headline']} ({n['source']})" for n in items[:4]] or ["No relevant headlines."])

    def tweet_bot(self, sym):
        sec = self.m.inst[self.m.resolve(sym)]["sector"]
        items = [t for t in feeds.tweets(self.m.now()) if t["sector"] in (sec, "Index", "Global")]
        sc = sum(t["sentiment"] * (1.5 if t["important"] else 1) for t in items) * 10
        lines = [f"{t['handle']}: {t['text']}" for t in items[:3]]
        if self.xmon:
            for p in self.xmon.snapshot()["feed"][:3]:
                a = p["analysis"]
                if a["tags"]: sc += a["score"] * .3; lines.append(f"@{p['handle']} ({a['impact']} impact): {a['summary']} -> {a['level']}")
        return rep("X & Institutional Tracker Bot", 3, sc, 35 + 6 * len(items), lines or ["No relevant posts."], dict(highlights=[t for t in items if t["important"]]))

    def event_bot(self, sym):
        sec = self.m.inst[self.m.resolve(sym)]["sector"]; ev = [e for e in feeds.events(self.m.now()) if sec in e["sectors"] and e["hours_away"] > -2][:3]
        veto = any(e["severity"] == "High" and -.5 <= e["hours_away"] <= 1 for e in ev)
        reasons = [f"{e['datetime']} [{e['severity']}] {e['title']} -> {e['advice']['action']}: {e['advice']['text']}" for e in ev] or ["No relevant events soon."]
        return rep("Event Calendar Bot", 3, 0, 70, reasons, dict(events=ev), veto=veto)

    def global_snapshot(self, syms, tf="60m"):
        out = []
        for s in syms:
            b = self.m.candles_tf(s, tf, 40); c = [x["c"] for x in b]
            tr = "UP" if c[-1] > (I.sma(c, 10)[-1] or c[-1]) else "DOWN"
            q = self.m.quote(s); out.append(dict(symbol=s, ltp=q["ltp"], chg_pct=q["chg_pct"], trend=tr))
        return out
    def us_bot(self): return self.global_snapshot(["WTI_SIM", "BRENT_SIM", "XAUUSD_SIM", "XAGUSD_SIM", "NATGAS_US", "EURUSD_SIM", "USDINR_G"])
    def india_bot(self): return self.global_snapshot(["CRUDEOIL:CUR", "GOLD:CUR", "SILVER:CUR", "NATURALGAS:CUR", "USDINR:CUR"])

    PAIRS = [("CRUDEOIL:CUR", "WTI_SIM", "USDINR_G"), ("GOLD:CUR", "XAUUSD_SIM", "USDINR_G"), ("SILVER:CUR", "XAGUSD_SIM", "USDINR_G"), ("NATURALGAS:CUR", "NATGAS_US", "USDINR_G")]
    def comparator(self):
        out = []
        for mcx, g, fx in self.PAIRS:
            a = {c["t"]: c["c"] for c in self.m.candles_tf(mcx, "15m", 600)}; b = {c["t"]: c["c"] for c in self.m.candles_tf(g, "15m", 600)}
            f = {c["t"]: c["c"] for c in self.m.candles_tf(fx, "15m", 600)}
            ts = sorted(set(a) & set(b) & set(f)); ratio = [a[t] / (b[t] * f[t]) for t in ts]
            mean = sum(ratio) / len(ratio); sd = math.sqrt(sum((x - mean) ** 2 for x in ratio) / len(ratio)) or 1e-9
            z = (ratio[-1] - mean) / sd
            mv_m = a[ts[-1]] / a[ts[-5]] - 1; mv_g = b[ts[-1]] * f[ts[-1]] / (b[ts[-5]] * f[ts[-5]]) - 1
            state = "DIVERGENCE" if abs(z) > 2 else "CONFIRMATION" if mv_m * mv_g > 0 and abs(mv_g) > .001 else "NEUTRAL"
            rec = ("MCX is rich vs global: avoid chasing longs; spread may mean-revert (look for short bias)" if z > 2 else
                   "MCX is cheap vs global: dips may be bought; spread may mean-revert (look for long bias)" if z < -2 else
                   f"Global {'up' if mv_g > 0 else 'down'} move is being confirmed by MCX: trade with the trend" if state == "CONFIRMATION" else "No edge from the comparison.")
            out.append(dict(mcx=mcx.split(":")[0], global_symbol=g, zscore=round(z, 2), mcx_move_pct=round(mv_m * 100, 2), global_inr_move_pct=round(mv_g * 100, 2), state=state, recommendation=rec,
                            bias=-1 if z > 2 else 1 if z < -2 else (1 if mv_g > 0 and state == "CONFIRMATION" else -1 if state == "CONFIRMATION" else 0)))
        return out

    def auditor(self, sym):
        """Watchlist Signal & Manipulation Auditor: BUY / DO NOT BUY / WATCH."""
        q = self.m.quote(sym); sym = q["symbol"]; d = self.m.depth(sym); env = self.w.variables(sym)[1]
        risk, why = 0, []
        if q["circuit"]:
            risk += 60; why.append(f"Locked in {q['circuit'].lower()} circuit - orders may not fill and the move is exchange-capped, not demand-driven.")
        side = d["bids"] if q["imbalance_dir"] == "BUY" else d["asks"]; tot = d["total_buy"] if q["imbalance_dir"] == "BUY" else d["total_sell"]
        far = max(side, key=lambda x: x["qty"]); dist = abs(far["price"] / q["ltp"] - 1) * 100
        if dist > 0.8 and far["qty"] > .4 * tot: risk += 45; why.append(f"One big order of {far['qty']:,} sits {dist:.1f}% away from the price - looks like a depth wall (possible spoofing), not real buying.")
        if env["vol_rel"] < 1.5: risk += 20; why.append(f"Volume is only {env['vol_rel']}x of normal for this time - imbalance without volume is weak.")
        else: why.append(f"Volume is {env['vol_rel']}x normal - real participation.")
        follow = (q["chg_pct"] > .3 and q["imbalance_dir"] == "BUY") or (q["chg_pct"] < -.3 and q["imbalance_dir"] == "SELL")
        if not follow and q["kind"] == "EQ": risk += 15; why.append("Price is not moving in the direction of the imbalance.")
        if env["y_deliv_pct"] >= 45: why.append(f"Yesterday's delivery was {env['y_deliv_pct']}% - decent investor interest.")
        elif env["y_deliv_pct"]: risk += 8; why.append(f"Yesterday's delivery only {env['y_deliv_pct']}% - mostly intraday churn.")
        seen = sum(1 for h in self.w.history if h["symbol"] == sym and h["move_at_drop_pct"] < 0.2)
        if seen >= 2: risk += 12; why.append(f"This symbol dropped out of the filtered list {seen} times earlier with no follow-through.")
        risk = min(100, risk)
        if q["imbalance_dir"] == "SELL": action = "DO NOT BUY"; why.insert(0, "Sell-side is heavier than buy-side.")
        elif risk >= self.rules["manipulation_block"]: action = "DO NOT BUY"
        elif risk >= 30: action = "WATCH"
        else: action = "BUY"
        genuine = "Looks like genuine institutional participation." if risk < 30 and action == "BUY" else "Possible operator / broker-driven move." if risk >= 55 else "Unclear - wait for confirmation."
        return dict(symbol=sym, action=action, manipulation_risk=risk, verdict_text=genuine, reasons=why, ltp=q["ltp"], imbalance_pct=q["imbalance_pct"], dir=q["imbalance_dir"])

    # ================= TIER 2 =================
    def technical_head(self, sym):
        sym = self.m.resolve(sym); q = self.m.quote(sym); st = self.stats(sym); st15 = self.stats(sym, "15m")
        sc, reasons = 0, []
        if st["sma50"] and st15["sma50"]:
            for nm, s in (("5-min", st), ("15-min", st15)):
                if s["close"] > s["sma20"] > s["sma50"]: sc += 22; reasons.append(f"{nm}: price above 20 & 50 averages (uptrend)")
                elif s["close"] < s["sma20"] < s["sma50"]: sc -= 22; reasons.append(f"{nm}: price below 20 & 50 averages (downtrend)")
                else: reasons.append(f"{nm}: averages mixed (no clear trend)")
        if st["rsi"]:
            if st["rsi"] > 70: sc -= 10; reasons.append(f"RSI {st['rsi']:.0f}: overbought, chasing is risky")
            elif st["rsi"] < 30: sc += 10; reasons.append(f"RSI {st['rsi']:.0f}: oversold, bounce possible")
            else: sc += (st["rsi"] - 50) * .4; reasons.append(f"RSI {st['rsi']:.0f}")
        if st["close"] > st["hi20"]: sc += 15; reasons.append("Breaking above the last 20-bar high")
        if st["close"] < st["lo20"]: sc -= 15; reasons.append("Breaking below the last 20-bar low")
        reasons.append("Above VWAP" if st["close"] > st["vwap"] else "Below VWAP"); sc += 8 if st["close"] > st["vwap"] else -8
        opt = None
        u = q.get("underlying") or (sym if sym in ("NIFTY", "BANKNIFTY") or any(self.m.inst[s].get("underlying") == sym for s in self.m.order) else None)
        if u:
            opt = self._run("Option Chain & Greeks Strike-Selector", self.strike_selector, u, sc)
            if opt: sc += opt["alignment"]; reasons.append("Option chain: " + opt["reasons"][0])
        return rep("Derivatives & Technical Analysis Head", 2, sc, 55 + min(30, abs(sc) / 3), reasons, dict(stats=st, option=opt))

    def news_event_head(self, sym):
        n = self._run("News Reader Bot", self.news_bot, sym); t = self._run("X & Institutional Tracker Bot", self.tweet_bot, sym); e = self._run("Event Calendar Bot", self.event_bot, sym)
        parts = [p for p in (n, t, e) if p]
        sc = sum(p["score"] for p in parts) / max(1, len(parts)); reasons = [r for p in parts for r in p["reasons"][:2]]
        return rep("News, Tweets & Event Intelligence Head", 2, sc, 50, reasons, dict(news=n, tweets=t, events=e), veto=bool(e and e.get("veto")))

    def sentiment_head(self, sym):
        sym = self.m.resolve(sym); ob = self._run("Order-Book & Buildup Bot", self.orderbook, sym)
        sc, reasons = (ob["score"] if ob else 0), list(ob["reasons"]) if ob else []
        cmp_ = None
        base = sym.split(":")[0]; m = self.m.inst[sym]; base = m.get("underlying", sym)
        if base in ("CRUDEOIL", "GOLD", "SILVER", "NATURALGAS"):
            cmp_ = next((c for c in (self._run("Cross-Market Comparator Bot", self.comparator) or []) if c["mcx"] == base), None)
            if cmp_: sc += cmp_["bias"] * 25; reasons.append(f"Global vs MCX: {cmp_['recommendation']}")
        if base in ("CRUDEOIL", "WTI_SIM", "BRENT_SIM", "CRUDEOILM", "USOIL", "WTIOIL", "BRENTOIL") and self.eia:
            try:
                sg_ = self.eia.snapshot()["signal"]; sc += sg_["score"] * .5; reasons.append(f"EIA inventory: {sg_['level']} ({sg_['headline']})")
            except Exception: pass
        aud = self.auditor(sym) if m["kind"] == "EQ" else None
        if aud and aud["action"] == "DO NOT BUY": reasons.append(f"Auditor: manipulation risk {aud['manipulation_risk']}% - {aud['verdict_text']}")
        return rep("Market Sentiment & Order-Flow Head", 2, sc, 55, reasons, dict(orderbook=ob, comparator=cmp_, auditor=aud), manip=aud["manipulation_risk"] if aud else 0)

    def rnd_head(self, sym):
        sym = self.m.resolve(sym); key = (sym, self.m.vdate, self.m.vidx // 30)
        if key in self._cache: return self._cache[key]
        bars = self.m.candles_tf(sym, "5m", 3000); res = []
        for name, st in ST.PREBUILT.items():
            r = ST.backtest(bars, st, qty=1)
            if "metrics" in r and r["metrics"]["trades"] >= 5: res.append((r["metrics"]["expectancy"] / max(1e-9, bars[-1]["c"]) * 100, name, r["metrics"], st))
        if not res: out = rep("R&D & Strategy Lab Head", 2, 0, 20, ["Not enough data for a reliable backtest."])
        else:
            res.sort(reverse=True); sc, name, mt, st = res[0]
            env = ST._Env(bars[:-1]); vv = {}
            for k, e in (st.get("vars") or {}).items(): vv[k] = ST.eval_expr(str(e), env, vv)
            now_long = bool(ST.eval_expr(st["long_entry"], env, vv).v[-1]) if st.get("long_entry") else False
            now_short = bool(ST.eval_expr(st["short_entry"], env, vv).v[-1]) if st.get("short_entry") else False
            sig = 40 if now_long else -40 if now_short else 0
            if sc <= 0: sig = 0
            out = rep("R&D & Strategy Lab Head", 2, sig, 45, [f"Best recent strategy on {sym}: '{name}' (win rate {mt['win_rate']}%, profit factor {mt['profit_factor']}, {mt['trades']} trades)",
                                                             "Strategy is signalling LONG now" if now_long else "Strategy is signalling SHORT now" if now_short else "Strategy is flat (no signal) now",
                                                             "Caution: past results on demo/limited data are not a promise." if sc <= 0 else "Backtest edge is positive but small sample."],
                      dict(best=name, metrics=mt, ranking=[dict(name=n, expectancy=m_["expectancy"], win_rate=m_["win_rate"], pf=m_["profit_factor"]) for _, n, m_, _s in res]))
        self._cache[key] = out; return out

    # ================= TIER 1: CEO =================
    def ceo(self, sym, execute=False, capital=None):
        sym = self.m.resolve(sym); q = self.m.quote(sym); R = self.rules
        heads = dict(technical=self._run("Derivatives & Technical Head", self.technical_head, sym), news_event=self._run("News/Event Head", self.news_event_head, sym),
                     sentiment_flow=self._run("Sentiment & Order-Flow Head", self.sentiment_head, sym), rnd=self._run("R&D Head", self.rnd_head, sym))
        heads = {k: v for k, v in heads.items() if v}
        for c in self.kit.custom_heads():
            rp = self.kit.report(c, sym)
            if rp: heads["custom:" + c["id"]] = rp
        W = lambda k: R["weights"].get(k, self.kit.weight(k))
        wsum = sum(W(k) for k in heads) or 1
        score = sum(W(k) * v["score"] for k, v in heads.items()) / wsum
        side_sgn = 1 if score > 0 else -1
        agree = sum(1 for v in heads.values() if v["score"] * side_sgn >= 10)
        vetoes = []
        if heads.get("news_event", {}).get("veto"): vetoes.append("A High-impact event is within 1 hour - no fresh entries.")
        if q["circuit"] and side_sgn > 0: vetoes.append("Stock is in circuit - cannot enter reliably.")
        if heads.get("sentiment_flow", {}).get("manip", 0) >= R["manipulation_block"] and side_sgn > 0: vetoes.append("High manipulation risk on the buy-side signal.")
        if self.router.risk.cfg["kill_switch"]: vetoes.append("Kill switch is ON.")
        acct = self.router.pick(sym); pos = 0
        if acct and hasattr(acct, "positions"):
            try: pos = next((p["qty"] for p in acct.positions() if p["symbol"] == sym), 0)
            except Exception: pos = 0
        capital = capital or (acct.margin()["capital"] if acct and hasattr(acct, "margin") and not acct.live else 1_000_000)
        reasons = []
        if pos and pos * side_sgn < 0 and abs(score) >= 15: decision = "EXIT"; reasons.append("Signals have turned against the open position.")
        elif pos and pos * side_sgn > 0: decision = "HOLD"; reasons.append("Signals still support the open position.")
        elif vetoes: decision = "SKIP"; reasons += vetoes
        elif abs(score) >= R["min_score"] and agree >= R["min_agree"]: decision = "BUY" if score > 0 else "SELL"
        else: decision = "SKIP"; reasons.append(f"Not enough agreement (score {score:.0f}, {agree} of {len(heads)} departments agree).")
        plan = None
        if decision in ("BUY", "SELL"):
            atr = heads["technical"]["data"]["stats"]["atr"] if "technical" in heads else q["ltp"] * .004
            stop_d = max(atr * 1.5, q["ltp"] * .004); lot = q["lot"] or 1
            qty = int((capital * R["risk_per_trade_pct"] / 100) / stop_d // lot) * lot
            qty = min(qty, int(self.router.risk.cfg["max_order_value"] / q["ltp"] // lot) * lot)
            if qty < lot: decision = "SKIP"; reasons.append(f"Position size comes to less than 1 lot at {R['risk_per_trade_pct']}% risk; skipped to stay within risk.")
            else:
                sg = 1 if decision == "BUY" else -1
                plan = dict(side=decision, qty=qty, entry=q["ltp"], stop=round(q["ltp"] - sg * stop_d, 2), target=round(q["ltp"] + sg * stop_d * R["rr"], 2), risk_amount=round(stop_d * qty, 2),
                            reward_amount=round(stop_d * qty * R["rr"], 2))
                reasons.append(f"{decision}: score {score:.0f}, {agree} departments agree; risking {R['risk_per_trade_pct']}% of capital with stop {plan['stop']}.")
        out = dict(symbol=sym, decision=decision, score=round(score, 1), agree=agree, plan=plan, reasons=reasons, heads=heads, vetoes=vetoes, ltp=q["ltp"], time=str(self.m.now()))
        did = store.add_decision(sym, decision, dict(score=out["score"], agree=agree, plan=plan, heads={k: dict(score=v["score"], reasons=v["reasons"][:3]) for k, v in heads.items()}, vetoes=vetoes))
        out["decision_id"] = did
        self.status["CEO"] = dict(ok=True, last=store.now(), ms=0, msg="OK"); self.activity["CEO"].appendleft(dict(time=store.now(), msg=f"{sym}: {decision} (score {out['score']}, {agree} agree)"))
        if execute and plan:
            r = self.router.place(sym, plan["side"], plan["qty"], "MKT", tag=f"ceo#{did}")
            out["order"] = r
            if r.get("status") == "COMPLETE":
                opp = "SELL" if plan["side"] == "BUY" else "BUY"
                out["stop_order"] = self.router.place(sym, opp, plan["qty"], "SL-MKT", trigger=plan["stop"], tag=f"ceo#{did}-stop", replicate=False, is_exit=True)
        return out

    # ================= Learning =================
    def review_mistakes(self):
        """Mistake-Learning & Self-Evolution Bot: reads losing trades, writes plain-language lessons and adjusts weights."""
        rows = store.query("SELECT * FROM trades WHERE id>? ORDER BY id", (self._last_review_id,)); new = 0
        for t in rows:
            self._last_review_id = max(self._last_review_id, t["id"])
            if t["pnl"] >= 0 or str(t["account"]).startswith("CHILD"): continue
            tag = t.get("strategy") or ""
            d = None
            if tag.startswith("ceo#") or "ceo#" in tag:
                did = int(tag.split("ceo#")[1].split("-")[0]); r = store.query("SELECT detail FROM decisions WHERE id=?", (did,))
                if r: d = json.loads(r[0]["detail"])
            if d:
                wrong = [k for k, v in d["heads"].items() if (v["score"] > 0) == (t["side"] == "SHORT")]
                for k in wrong:
                    if k in self.rules["weights"]: self.rules["weights"][k] = round(max(.2, self.rules["weights"][k] - .05), 2)
                if d["agree"] <= 2: self.rules["min_agree"] = min(4, max(self.rules["min_agree"], 3)); fix = "Now needs 3 departments to agree before entering."
                else: self.rules["min_score"] = min(60, self.rules["min_score"] + 3); fix = f"Raised the minimum score to {self.rules['min_score']}."
                if wrong: fix += " Reduced trust (weight) in: " + ", ".join(wrong) + "."
                store.add_journal("CEO Agent", f"Lost Rs {abs(t['pnl']):,.0f} on {t['symbol']} ({t['side']}).", f"Entry score was {d['score']} with only {d['agree']} departments agreeing; departments that were wrong: {', '.join(wrong) or 'none clearly'}.", fix)
            else:
                store.add_journal("Manual / Strategy trade", f"Lost Rs {abs(t['pnl']):,.0f} on {t['symbol']} ({t['side']}) with tag '{tag or 'manual'}'.",
                                  "This trade did not go through the CEO check, so none of the bots validated it.", "Run the symbol through the CEO check before entering, and keep stop-loss orders on every trade.")
            new += 1
        if new: config.save_json("agent_rules.json", self.rules)
        return new

    # ================= Org tree & autopilot =================
    def tree(self):
        def n(name, tier, desc, key=None, children=None): return dict(name=name, tier=tier, desc=desc, status=self.status.get(key or name, dict(ok=None, msg="not run yet")), children=children or [])
        return n("CEO Decision-Maker Agent", 1, "Weighs all departments, applies risk limits, sizes the trade, decides BUY / SELL / HOLD / SKIP / EXIT", "CEO", [
            n("Derivatives & Technical Analysis Head", 2, "Price structure, indicators, option chain, Greeks", "Derivatives & Technical Head", [
                n("Stock & Options Scanner Agent", 3, "Scans for trade candidates", "Scanner"), n("Option Chain & Greeks Strike-Selector", 3, "OI, change in OI, IV, delta/gamma/theta/vega -> best strike")]),
            n("News, Tweets & Event Intelligence Head", 2, "Headlines, official posts, scheduled events", "News/Event Head", [
                n("News Reader Bot", 3, ""), n("X & Institutional Tracker Bot", 3, "OPEC, regulators, governments, brokers"), n("Event Calendar Bot", 3, "India + global events with severity")]),
            n("Market Sentiment & Order-Flow Head", 2, "Buyers vs sellers, buildups, cross-market", "Sentiment & Order-Flow Head", [
                n("Order-Book & Buildup Bot", 3, "Long/short buildup, unwinding, covering"), n("US Commodities / Forex / CFD Bot", 3, "", "US Bot"), n("MCX / NSE Commodity & Currency Bot", 3, "", "India Bot"),
                n("Cross-Market Comparator Bot", 3, "Global vs India divergence"), n("Watchlist Signal & Manipulation Auditor", 3, "BUY / DO NOT BUY / WATCH", "Auditor")]),
            n("R&D & Strategy Lab Head", 2, "Backtests ideas and proposes strategies", "R&D Head"),
            n("Mistake-Learning & Self-Evolution Bot", 3, "Learns from losses, updates rules, writes the journal", "Mistake Bot")])

    def autopilot_tick(self):
        a = self.autopilot; today = str(self.m.vdate)
        if a["day"] != today: a.update(day=today, done=0)
        if not a["on"] or a["done"] >= a["max_trades"] or self.m.vidx % 5 != 0: return
        key = (today, self.m.vidx)
        if a.get("_k") == key: return
        a["_k"] = key
        for c in self._run("Scanner", self.scanner, ("EQ",), 0.0, 5) or []:
            if a["done"] >= a["max_trades"]: break
            r = self.ceo(c["symbol"], execute=True)
            a["log"].append(f"{self.m.now():%H:%M} {c['symbol']}: {r['decision']} (score {r['score']})"); a["log"] = a["log"][-40:]
            if r.get("order", {}).get("status") == "COMPLETE": a["done"] += 1

# ================= Agent sections (one page per agent) =================
DEFS = {
 "ceo": dict(name="CEO Decision-Maker Agent", tier=1, sk="CEO", purpose="Collects the four department reports, weighs them, applies deterministic risk limits and decides BUY / SELL / HOLD / SKIP / EXIT with position size, stop and target.", inputs="4 department heads, risk limits, open positions", symbol=True),
 "tech": dict(name="Derivatives & Technical Analysis Head", tier=2, sk="Derivatives & Technical Head", purpose="Reads trend (5-min and 15-min averages), RSI, breakouts, VWAP and the option chain, and converts them into one technical score.", inputs="Candles, option chain", symbol=True),
 "newshead": dict(name="News, Tweets & Event Intelligence Head", tier=2, sk="News/Event Head", purpose="Combines news tone, official posts and scheduled events. It can VETO fresh entries before a high-impact event.", inputs="News bot, X bot, Event bot", symbol=True),
 "flow": dict(name="Market Sentiment & Order-Flow Head", tier=2, sk="Sentiment & Order-Flow Head", purpose="Combines buyers-vs-sellers, buildup, the cross-market comparator and the manipulation auditor.", inputs="Order-book bot, comparator, auditor", symbol=True),
 "rnd": dict(name="R&D & Strategy Lab Head", tier=2, sk="R&D Head", purpose="Back-tests every ready-made strategy on the symbol, ranks them and reports the best one and whether it is signalling now.", inputs="Candles, strategy library", symbol=True),
 "scanner": dict(name="Stock & Options Scanner Agent", tier=3, sk="Scanner", purpose="Scans every stock and future for trend, breakouts, RSI extremes, volume surges and order imbalance.", inputs="All instruments", symbol=False),
 "strike": dict(name="Option Chain & Greeks Strike-Selector", tier=3, sk="Option Chain & Greeks Strike-Selector", purpose="Studies OI, change in OI, highest/lowest OI strikes, IV at ITM/ATM/OTM and Greeks, then recommends a strike.", inputs="Option chain", symbol=True),
 "orderbook": dict(name="Order-Book & Buildup Bot", tier=3, sk="Order-Book & Buildup Bot", purpose="Tracks total buyers vs sellers and classifies Long Buildup, Short Buildup, Long Unwinding and Short Covering.", inputs="Depth, price and OI change", symbol=True),
 "news": dict(name="News Reader Bot", tier=3, sk="News Reader Bot", purpose="Reads headlines relevant to the symbol's sector and scores their tone.", inputs="News feed", symbol=True),
 "tweets": dict(name="X & Institutional Tracker Bot", tier=3, sk="X & Institutional Tracker Bot", purpose="Follows OPEC, regulators, governments, central banks, exchanges and brokers and highlights important posts.", inputs="X / social feed", symbol=True),
 "events": dict(name="International & Indian Event Calendar Bot", tier=3, sk="Event Calendar Bot", purpose="Tracks scheduled events with severity and tells you to enter, avoid, hold or exit around them.", inputs="Event calendar", symbol=True),
 "us": dict(name="US Commodities / Forex / CFD Bot", tier=3, sk="US Bot", purpose="Watches US/global benchmarks: WTI, Brent, gold, silver, natural gas, EURUSD, USDINR global.", inputs="Global feeds", symbol=False),
 "india": dict(name="MCX & NSE Commodity / Currency Bot", tier=3, sk="India Bot", purpose="Watches MCX commodities and NSE currency futures.", inputs="MCX / CDS feeds", symbol=False),
 "compare": dict(name="Cross-Market Comparator Bot", tier=3, sk="Cross-Market Comparator Bot", purpose="Compares MCX prices with global price x USDINR; flags divergences and confirmations and sends its bias upward.", inputs="US bot + India bot data", symbol=False),
 "auditor": dict(name="Watchlist Signal & Manipulation Auditor", tier=3, sk="Auditor", purpose="Judges every filtered watchlist signal: BUY / DO NOT BUY / WATCH, checking circuit locks, far-away depth walls, volume and follow-through.", inputs="Action list, depth, volume, delivery", symbol=True),
 "stockbot": dict(name="Stock Insight Bot (one per chart)", tier=3, sk="Stock Insight Bot", purpose="Assigned to every chart. Reads the chart on intraday and daily timeframes, the option chain, OI and change in OI, and gives one recommendation: Extremely Bullish, Bullish, Neutral, Bearish or Extremely Bearish.", inputs="Candles, option chain, futures OI", symbol=True),
 "eia": dict(name="EIA Crude Inventory Agent", tier=3, sk="EIA Agent", purpose="Compares EIA actual vs forecast, adds TankerTrackers and Kayrros, and gives a crude oil bias. Auto-syncs on the release schedule.", inputs="EIA, TankerTrackers, Kayrros", symbol=False),
 "xmon": dict(name="X Sentiment Agent (@realDonaldTrump + your handles)", tier=3, sk="X Agent", purpose="Monitors the default handle and your custom handles and estimates impact on equities, crude, gold and the US dollar.", inputs="X handles", symbol=False),
 "mistake": dict(name="Mistake-Learning & Self-Evolution Bot", tier=3, sk="Mistake Bot", purpose="Reviews losing trades and bot errors, writes plain-language lessons, tightens rules and reduces trust in departments that were wrong.", inputs="Trades, decisions, errors", symbol=False),
}

def _tbl(h, r): return dict(t="table", h=h, r=r)
def _txt(v): return dict(t="text", v=v)
def _lst(v): return dict(t="list", v=v)
def _kv(items): return dict(t="kv", items=items)
def _rep(r):
    return [dict(t="score", score=r["score"], verdict=r["verdict"], conf=r["confidence"]), _lst(r["reasons"])]

def custom_section(brain, key, symbol):
    cid = key.split(":", 1)[1]; c = brain.kit.get(cid)
    if not c: return dict(key=key, name="Unknown agent", tier=3, purpose="", inputs="", needs_symbol=False, symbol=symbol, status={}, activity=[], blocks=[_txt("This agent was deleted.")])
    r = brain.kit.results.get(cid, {}); sk = "custom:" + cid
    bl = [_kv([["Mode", c.get("mode", "skills")], ["Skills", ", ".join(c.get("skills", [])) or "custom code"], ["Runs every", f"{c.get('schedule_seconds', 60)} s"], ["Focus symbols", ", ".join(c.get("focus_symbols", [])) or "NIFTY"], ["Weight in CEO decision", c.get("weight", 0)], ["Enabled", "yes" if c.get("enabled") else "no"]]),
          _txt("Role: " + c.get("role", "")), _txt("Goal: " + c.get("goal", "")), _lst(c.get("tasks", []))]
    if r.get("per"): bl.append(_tbl(["Symbol", "Verdict", "Score", "Why"], [[p["symbol"], p["verdict"], p["score"], "; ".join(p["reasons"][:3])] for p in r["per"]]))
    return dict(key=key, name=c["name"] + " (custom)", tier=c.get("tier", 3), purpose=c.get("goal", ""), inputs="skills / code", needs_symbol=False, symbol=symbol, status=brain.status.get(sk, dict(ok=None, msg="not run yet")), activity=list(brain.activity[sk])[:25], blocks=bl)

def section(brain, key, symbol="NIFTY"):
    if key.startswith("custom:"): return custom_section(brain, key, symbol)
    d = DEFS[key]; B = brain; sym = symbol or "NIFTY"; blocks = []
    st = B.status.get(d["sk"], dict(ok=None, msg="has not run yet", last=""))
    try:
        if key == "ceo":
            rows = store.query("SELECT * FROM decisions ORDER BY id DESC LIMIT 15")
            a = B.autopilot
            blocks = [_kv([["Autopilot", "ON (paper)" if a["on"] else "off"], ["Trades today", f"{a['done']} / {a['max_trades']}"], ["Min score", B.rules["min_score"]], ["Departments needed", B.rules["min_agree"]], ["Risk per trade", f"{B.rules['risk_per_trade_pct']}%"], ["Reward:risk", B.rules["rr"]]]),
                      dict(t="text", v="Department weights (learned): " + ", ".join(f"{k} {v}" for k, v in B.rules["weights"].items())),
                      _tbl(["Time", "Symbol", "Decision", "Score", "Agree"], [[r["ts"], r["symbol"], r["decision"], json.loads(r["detail"]).get("score", ""), json.loads(r["detail"]).get("agree", "")] for r in rows]),
                      _txt("Autopilot log: " + (" | ".join(a["log"][-4:]) or "nothing yet"))]
        elif key in ("tech", "newshead", "flow", "rnd"):
            fn = dict(tech=B.technical_head, newshead=B.news_event_head, flow=B.sentiment_head, rnd=B.rnd_head)[key]; r = fn(sym); blocks = _rep(r)
            if key == "tech" and r["data"].get("option"): o = r["data"]["option"]; blocks.append(_kv([["Suggested option", o["suggestion"]], ["Premium", o["premium"]], ["Stop reference strike", o["stop_reference"]], ["PCR", o["pcr"]]]))
            if key == "tech": s_ = r["data"]["stats"]; blocks.append(_kv([["Close", round(s_["close"], 2)], ["SMA 20", round(s_["sma20"] or 0, 2)], ["SMA 50", round(s_["sma50"] or 0, 2)], ["RSI", round(s_["rsi"] or 0, 1)], ["ATR", round(s_["atr"], 2)], ["VWAP", round(s_["vwap"], 2)]]))
            if key == "rnd" and r["data"].get("ranking"): blocks.append(_tbl(["Strategy", "Expectancy", "Win rate %", "Profit factor"], [[x["name"], x["expectancy"], x["win_rate"], x["pf"]] for x in r["data"]["ranking"]]))
            if key == "newshead": blocks.append(_txt("Veto on fresh entries: " + ("YES - high-impact event within 1 hour" if r.get("veto") else "no")))
            if key == "flow": blocks.append(_txt(f"Manipulation risk: {r.get('manip', 0)}%"))
        elif key == "scanner":
            blocks = [_tbl(["Symbol", "Price", "Chg %", "RSI", "Score", "Why"], [[x["symbol"], x["ltp"], x["chg_pct"], x["rsi"], x["score"], ", ".join(x["tags"])] for x in B.scanner(limit=25)])]
        elif key == "strike":
            r = B.strike_selector(sym if sym in ("NIFTY", "BANKNIFTY") or sym in B.m.inst else "NIFTY", 1); r2 = B.strike_selector(r["underlying"], -1)
            blocks = [_kv([["Underlying", r["underlying"]], ["Expiry", r["expiry"]], ["If bullish", r["suggestion"]], ["If bearish", r2["suggestion"]], ["PCR", r["pcr"]], ["Support (put OI)", r["stop_reference"]], ["Resistance (call OI)", r2["stop_reference"]]]), _lst(r["reasons"])]
        elif key == "orderbook":
            r = B.orderbook(sym); blocks = _rep(r) + [_kv([["Buildup", r["data"]["buildup"]["state"]], ["Price chg %", r["data"]["buildup"]["price_chg_pct"]], ["OI chg %", r["data"]["buildup"]["oi_chg_pct"]]]),
                _tbl(["Bid", "Qty", "Ask", "Qty"], [[b["price"], b["qty"], a_["price"], a_["qty"]] for b, a_ in zip(r["data"]["depth"]["bids"], r["data"]["depth"]["asks"])])]
        elif key == "news": r = B.news_bot(sym); blocks = _rep(r)
        elif key == "tweets": r = B.tweet_bot(sym); blocks = _rep(r) + [_txt("Highlighted: " + " | ".join(t["handle"] for t in r["data"]["highlights"]))]
        elif key == "events": r = B.event_bot(sym); blocks = [_txt("Veto on entries: " + ("YES" if r.get("veto") else "no")), _lst(r["reasons"])]
        elif key in ("us", "india"):
            rows = B.us_bot() if key == "us" else B.india_bot(); blocks = [_tbl(["Instrument", "Price", "Chg %", "Trend"], [[x["symbol"], x["ltp"], x["chg_pct"], x["trend"]] for x in rows])]
        elif key == "compare":
            blocks = [_tbl(["MCX", "Global", "Z-score", "MCX move %", "Global INR move %", "State", "Recommendation"], [[c["mcx"], c["global_symbol"], c["zscore"], c["mcx_move_pct"], c["global_inr_move_pct"], c["state"], c["recommendation"]] for c in B.comparator()])]
        elif key == "auditor":
            act = B.w.filtered()[:8] or []; rows = []
            for r in act:
                a = B.auditor(r["symbol"]); rows.append([a["symbol"], a["action"], a["manipulation_risk"], a["dir"], a["imbalance_pct"], "; ".join(a["reasons"][:2])])
            blocks = [_tbl(["Symbol", "Verdict", "Manipulation risk %", "Side", "Imbalance %", "Why"], rows) if rows else _txt("No stock is in the action list right now (lower the imbalance threshold in Watchlists).")]
        elif key == "stockbot":
            r = B.stock_insight(sym); o = r["overall"]
            blocks = [dict(t="score", score=o["score"], verdict=o["level"].upper().replace("EXTREMELY ", "EXTREMELY ") , conf=o["confidence"]), _txt(r["summary"])]
            for nm, k in (("Intraday view", "intraday"), ("Daily view", "daily"), ("Options / OI view", "oi")):
                v = r[k]
                if v.get("available", True): blocks += [_txt(f"{nm}: {v['level']} (score {v['score']})"), _lst(v["reasons"])]
        elif key == "eia":
            e = B.eia.snapshot(); g = e["signal"]
            blocks = [dict(t="score", score=g["score"], verdict=g["level"].upper(), conf=g["confidence"]), _txt(g["headline"]), _lst(g["reasons"]), _txt(g["action"]),
                      _tbl(["Job", "Next run (ET)", "Next run (IST)", "Last run"], [[x["job"], x["when_et"], x["when_ist"], x["last_run"][:16]] for x in e["schedule"]])]
        elif key == "xmon":
            x = B.xmon.snapshot()
            blocks = [_kv([[k, f"{v['level']} ({v['score']})"] for k, v in x["assets"].items()]), _txt(f"Overall sentiment: {x['overall']['level']} ({x['overall']['score']}). Source: {x['status']['note']}"),
                      _tbl(["Time", "Handle", "Post", "Impact", "Equities"], [[p["time"], "@" + p["handle"], p["text"], p["analysis"]["impact"], p["analysis"]["level"]] for p in x["feed"][:12]])]
        elif key == "mistake":
            j = store.query("SELECT * FROM journal ORDER BY id DESC LIMIT 12")
            blocks = [_kv([["Department weights", ", ".join(f"{k} {v}" for k, v in B.rules["weights"].items())], ["Min score", B.rules["min_score"]], ["Min agree", B.rules["min_agree"]]]),
                      _tbl(["Time", "Bot", "What happened", "Why", "Change made"], [[x["ts"], x["bot"], x["what_happened"], x["why"], x["fix"]] for x in j])]
    except Exception as e:
        blocks = [_txt("Could not run right now: " + str(e))]
    st = B.status.get(d["sk"], dict(ok=None, msg="has not run yet", last=""))
    return dict(key=key, name=d["name"], tier=d["tier"], purpose=d["purpose"], inputs=d["inputs"], needs_symbol=d["symbol"], symbol=sym, status=st, activity=list(B.activity[d["sk"]])[:25], blocks=blocks)

def directory(brain):
    out = []
    for c in brain.kit.custom():
        sk = "custom:" + c["id"]; st = brain.status.get(sk, dict(ok=None, msg="not run yet", last="")); act = brain.activity[sk]
        out.append(dict(key=sk, name=c["name"] + " (custom)", tier=c.get("tier", 3), ok=st.get("ok") if c.get("enabled") else None, last=st.get("last", ""), msg=st.get("msg", "") if c.get("enabled") else "Disabled", latest=act[0]["msg"] if act else "",
                        goal=c.get("goal", ""), tasks=c.get("tasks", []), runs=len(act), enabled=bool(c.get("enabled", True))))
    for k, d in DEFS.items():
        st = brain.status.get(d["sk"], dict(ok=None, msg="not run yet", last=""))
        act = brain.activity[d["sk"]]; c = brain.kit.get(k) or {}
        out.append(dict(key=k, name=d["name"], tier=d["tier"], ok=st.get("ok"), last=st.get("last", ""), msg=st.get("msg", ""), latest=act[0]["msg"] if act else "", goal=c.get("goal", d["purpose"]), tasks=c.get("tasks", []), runs=len(act), enabled=bool(c.get("enabled", True))))
    return out

# ================= Stock Insight Bot (one per chart) =================
FIVE = ["Extremely Bearish", "Bearish", "Neutral", "Bullish", "Extremely Bullish"]
def five(s): return FIVE[4] if s >= 60 else FIVE[3] if s >= 20 else FIVE[2] if s > -20 else FIVE[1] if s > -60 else FIVE[0]
def _clamp(x): return max(-100, min(100, x))
def _bu(p, o): return "Long Buildup" if p >= 0 and o >= 0 else "Short Buildup" if p < 0 and o >= 0 else "Short Covering" if p >= 0 else "Long Unwinding"

def stock_insight(self, sym):
    """Reads the chart (intraday + daily), the option chain and OI / change in OI, then gives one of five recommendations."""
    m = self.m; sym = m.resolve(sym); q = m.quote(sym); meta = m.inst[sym]; base = meta.get("underlying") or sym
    out = dict(symbol=sym, ltp=q["ltp"], chg_pct=q["chg_pct"], time=str(m.now()))
    # ---- intraday (5-min and 15-min)
    st5, st15 = self.stats(sym, "5m"), self.stats(sym, "15m"); isc, ir = 0, []
    for nm, s_ in (("5-min", st5), ("15-min", st15)):
        if s_["sma50"]:
            if s_["close"] > s_["sma20"] > s_["sma50"]: isc += 22; ir.append(f"{nm}: price above 20 and 50 averages (uptrend)")
            elif s_["close"] < s_["sma20"] < s_["sma50"]: isc -= 22; ir.append(f"{nm}: price below 20 and 50 averages (downtrend)")
            else: ir.append(f"{nm}: averages mixed, no clear trend")
    if st5["rsi"]:
        r_ = st5["rsi"]; isc += (r_ - 50) * .6 if 30 <= r_ <= 70 else (-12 if r_ > 70 else 12); ir.append(f"RSI {r_:.0f}" + (" (overbought)" if r_ > 70 else " (oversold)" if r_ < 30 else ""))
    isc += 12 if st5["close"] > st5["vwap"] else -12; ir.append("Trading above VWAP" if st5["close"] > st5["vwap"] else "Trading below VWAP")
    if st5["close"] > st5["hi20"]: isc += 15; ir.append("Breaking the last 20-bar high")
    if st5["close"] < st5["lo20"]: isc -= 15; ir.append("Breaking the last 20-bar low")
    if meta["kind"] == "EQ":
        env = self.w.variables(sym)[1]
        if env["vol_rel"] >= 2: isc += 8 if q["chg_pct"] >= 0 else -8; ir.append(f"Volume {env['vol_rel']}x normal for this time")
    ir.append(f"Order flow: {q['imbalance_dir'].lower()}-heavy {q['imbalance_pct']:.0f}%" if q["imbalance_pct"] >= 50 else "Order flow balanced")
    isc += (8 if q["imbalance_dir"] == "BUY" else -8) * min(1, q["imbalance_pct"] / 200)
    out["intraday"] = dict(score=round(_clamp(isc)), level=five(isc), reasons=ir, rsi=round(st5["rsi"] or 0, 1))
    # ---- daily
    bars = m.candles_tf(sym, "1D", 12); cl = [b["c"] for b in bars]; dsc, dr = 0, []
    if len(cl) >= 5:
        s5 = sum(cl[-5:]) / 5; dsc += 20 if cl[-1] > s5 else -20; dr.append(f"Price {'above' if cl[-1] > s5 else 'below'} its 5-day average")
        mom = (cl[-1] / cl[-4] - 1) * 100 if len(cl) >= 4 else 0; dsc += max(-25, min(25, mom * 8)); dr.append(f"3-day momentum {mom:+.2f}%")
        rng = max(b["h"] for b in bars[-8:]) - min(b["l"] for b in bars[-8:]) or 1; pos = (cl[-1] - min(b["l"] for b in bars[-8:])) / rng
        dsc += (pos - .5) * 30; dr.append(f"At {pos * 100:.0f}% of its 8-day range")
    if len(bars) >= 2:
        pd_ = bars[-2]; dr.append(f"Previous day: high {nf(pd_['h'])}, low {nf(pd_['l'])}, close {nf(pd_['c'])}"); dsc += 10 if q["ltp"] > pd_["h"] else -10 if q["ltp"] < pd_["l"] else 0
        if q["ltp"] > pd_["h"]: dr.append("Trading above previous day high")
        if q["ltp"] < pd_["l"]: dr.append("Trading below previous day low")
    dr.append(f"Today {q['chg_pct']:+.2f}% from previous close")
    if meta["kind"] == "EQ" and self.m.latest_bhav(sym): b_ = self.m.latest_bhav(sym); dr.append(f"Yesterday delivery {b_['delivery_pct']}% ({'investor-led' if b_['delivery_pct'] > 45 else 'mostly intraday churn'})")
    out["daily"] = dict(score=round(_clamp(dsc)), level=five(dsc), reasons=dr)
    # ---- options / OI
    opt = dict(available=False, reasons=[], score=0)
    try:
        ch = options.chain(m, base, 25) if meta["kind"] != "GLOBAL" else None
    except Exception: ch = None
    if ch:
        S = ch["spot"]; rows = ch["rows"]; osc, orr = 0, []
        pcr = ch["pcr"]; osc += 22 if pcr > 1.2 else 10 if pcr > 1.05 else -22 if pcr < .8 else -10 if pcr < .95 else 0; orr.append(f"PCR {pcr} ({'bullish: more put writing' if pcr > 1.05 else 'bearish: more call writing' if pcr < .95 else 'balanced'})")
        dmp = (S / ch["max_pain"] - 1) * 100; osc += 8 if dmp < -.5 else -8 if dmp > .5 else 0; orr.append(f"Max pain {ch['max_pain']} ({dmp:+.2f}% from spot)")
        res = max([r for r in rows if r["strike"] >= S] or rows, key=lambda r: r["ce"]["oi"]); sup = max([r for r in rows if r["strike"] <= S] or rows, key=lambda r: r["pe"]["oi"])
        orr.append(f"Resistance (highest call OI): {res['strike']} ({res['ce']['oi'] / 1e5:.1f}L)"); orr.append(f"Support (highest put OI): {sup['strike']} ({sup['pe']['oi'] / 1e5:.1f}L)")
        d_res, d_sup = (res["strike"] / S - 1) * 100, (S / sup["strike"] - 1) * 100
        if d_res < .5: osc -= 10; orr.append(f"Price within {d_res:.2f}% of the call wall: upside is capped")
        if d_sup < .5: osc += 10; orr.append(f"Price within {d_sup:.2f}% of the put wall: downside is cushioned")
        cadd, padd = sum(max(0, r["ce"]["chg_oi"]) for r in rows), sum(max(0, r["pe"]["chg_oi"]) for r in rows)
        if padd > cadd * 1.25: osc += 12; orr.append(f"Fresh put OI additions ({padd / 1e5:.1f}L) beat call additions ({cadd / 1e5:.1f}L): support building")
        elif cadd > padd * 1.25: osc -= 12; orr.append(f"Fresh call OI additions ({cadd / 1e5:.1f}L) beat put additions ({padd / 1e5:.1f}L): resistance building")
        else: orr.append("Fresh OI additions balanced between calls and puts")
        fut = next((s_ for s_, mm in m.inst.items() if mm.get("underlying") == base and mm.get("tag") == "CUR"), None)
        bu_i = bu_d = None
        if fut:
            fb = m.candles_tf(fut, "5m", 500); today = [b for b in fb if b["t"][:10] == str(m.vdate)]; prev = [b for b in fb if b["t"][:10] < str(m.vdate)]
            if today and today[0]["oi"]:
                pc_ = (today[-1]["c"] / today[0]["o"] - 1) * 100; oc_ = (today[-1]["oi"] / today[0]["oi"] - 1) * 100; bu_i = _bu(pc_, oc_)
                osc += dict({"Long Buildup": 18, "Short Covering": 8, "Short Buildup": -18, "Long Unwinding": -8})[bu_i]; orr.append(f"Intraday futures: {bu_i} (price {pc_:+.2f}%, OI {oc_:+.2f}% since open)")
            if prev and prev[-1]["oi"]:
                fq = m.quote(fut); bu_d = _bu(fq["chg_pct"], fq["oi_chg_pct"]); osc += dict({"Long Buildup": 14, "Short Covering": 6, "Short Buildup": -14, "Long Unwinding": -6})[bu_d]; orr.append(f"Daily futures: {bu_d} (price {fq['chg_pct']:+.2f}%, OI {fq['oi_chg_pct']:+.2f}% vs previous day)")
        opt = dict(available=True, score=round(_clamp(osc)), level=five(osc), reasons=orr, pcr=pcr, max_pain=ch["max_pain"], support=sup["strike"], resistance=res["strike"], expiry=ch["expiry"], intraday_buildup=bu_i, daily_buildup=bu_d, call_oi_add=cadd, put_oi_add=padd)
    out["oi"] = opt
    # ---- overall
    if opt["available"]: ov = .40 * out["intraday"]["score"] + .25 * out["daily"]["score"] + .35 * opt["score"]
    else: ov = .62 * out["intraday"]["score"] + .38 * out["daily"]["score"]
    signs = [out["intraday"]["score"], out["daily"]["score"]] + ([opt["score"]] if opt["available"] else []); agree = all(x > 10 for x in signs) or all(x < -10 for x in signs)
    out["overall"] = dict(score=round(_clamp(ov)), level=five(ov), confidence=int(min(95, 38 + abs(ov) * .55 + (15 if agree else 0))), agree=agree)
    lv = out["overall"]["level"]
    out["summary"] = (f"{sym} reads {lv}. Intraday {out['intraday']['level']}, daily {out['daily']['level']}" + (f", options/OI {opt['level']}." if opt["available"] else ". No option chain for this instrument.") +
                      (f" Support {opt['support']}, resistance {opt['resistance']}." if opt["available"] else "") + (" All views agree." if agree else " Views are mixed, so size down."))
    out["levels"] = dict(support=opt.get("support"), resistance=opt.get("resistance"))
    return out
def nf(x, d=2): return f"{x:,.{d}f}"
Brain.stock_insight = stock_insight

def eia_agent(self): g = self.eia.snapshot()["signal"]; return dict(action=g["level"])
def x_agent(self): self.xmon.poll(); return dict(action=self.xmon.snapshot()["overall"]["level"])
Brain.eia_agent = eia_agent; Brain.x_agent = x_agent


# ================= Agent numbers and departments =================
NUM = {"ceo": (1, 0), "tech": (2, 1), "scanner": (3, 1), "strike": (4, 1), "stockbot": (5, 1), "newshead": (6, 2), "news": (7, 2), "tweets": (8, 2), "events": (9, 2), "xmon": (10, 2),
       "flow": (11, 3), "orderbook": (12, 3), "us": (13, 3), "india": (14, 3), "compare": (15, 3), "auditor": (16, 3), "eia": (17, 3), "rnd": (18, 4), "mistake": (19, 4)}
HEADS = {"ceo", "tech", "newshead", "flow", "rnd"}
DEPT = {0: "Executive (CEO)", 1: "Derivatives & Technical Analysis", 2: "News, Tweets & Events", 3: "Sentiment & Order-Flow", 4: "R&D & Learning"}
def dep_tag(d): return "Exec" if d == 0 else f"Dep{d}"
def _decorate(e, brain):
    k = e["key"]
    if k in NUM: n, d = NUM[k]; head = k in HEADS
    else:
        c = brain.kit.get(k.split(":", 1)[1]) or {}; n, d, head = c.get("num", 99), c.get("dep", 3), c.get("tier") == 2
    e.update(num=n, dep=d, dep_tag=dep_tag(d), dep_name=DEPT.get(d, "Custom"), is_head=head, label=f"Agent-{n} \u00b7 {e['name']}"); return e
_directory0, _section0 = directory, section
def directory(brain): return sorted([_decorate(e, brain) for e in _directory0(brain)], key=lambda e: (e["dep"], not e["is_head"], e["num"]))
def section(brain, key, symbol="NIFTY"): return _decorate(_section0(brain, key, symbol), brain)
def diagram(brain):
    """Tree for the AI Team diagram: CEO -> departments (head + bots) -> execution chain."""
    ds = directory(brain); deps = []
    for d in (1, 2, 3, 4):
        m = [e for e in ds if e["dep"] == d]; head = next((e for e in m if e["is_head"]), None)
        deps.append(dict(dep=d, tag=dep_tag(d), name=DEPT[d], head=head and dict(label=head["label"], ok=head["ok"]), bots=[dict(label=e["label"], ok=e["ok"]) for e in m if e is not head]))
    ceo = next(e for e in ds if e["key"] == "ceo")
    return dict(ceo=dict(label=ceo["label"], ok=ceo["ok"]), departments=deps, chain=["CEO decision (score, vetoes, size, stop, target)", "Risk Guard (daily loss, order value, positions, orders/sec, kill switch)", "Broker router (segment -> account, backup account)", "Order: paper engine or live broker", "Smart order (SL, trailing, break-even, profit lock, candle SL, targets)", "Trade log with reasoning + Telegram / Email / WhatsApp alert", "Mistake-Learning bot reviews losses and adjusts weights"])


# ================= Agent numbers and departments =================
NUM = {"ceo": (1, 0), "tech": (2, 1), "scanner": (3, 1), "strike": (4, 1), "stockbot": (5, 1), "newshead": (6, 2), "news": (7, 2), "tweets": (8, 2), "events": (9, 2), "xmon": (10, 2),
       "flow": (11, 3), "orderbook": (12, 3), "us": (13, 3), "india": (14, 3), "compare": (15, 3), "auditor": (16, 3), "eia": (17, 3), "rnd": (18, 4), "mistake": (19, 4)}
HEADS = {"ceo", "tech", "newshead", "flow", "rnd"}
DEPT = {0: "Executive (CEO)", 1: "Derivatives & Technical Analysis", 2: "News, Tweets & Events", 3: "Sentiment & Order-Flow", 4: "R&D & Learning"}
def dep_tag(d): return "Exec" if d == 0 else f"Dep{d}"
def _decorate(e, brain):
    k = e["key"]
    if k in NUM: n, d = NUM[k]; head = k in HEADS
    else:
        c = brain.kit.get(k.split(":", 1)[1]) or {}; n, d, head = c.get("num", 99), c.get("dep", 3), c.get("tier") == 2
    e.update(num=n, dep=d, dep_tag=dep_tag(d), dep_name=DEPT.get(d, "Custom"), is_head=head, label=f"Agent-{n} \u00b7 {e['name']}"); return e
_directory0, _section0 = directory, section
def directory(brain): return sorted([_decorate(e, brain) for e in _directory0(brain)], key=lambda e: (e["dep"], not e["is_head"], e["num"]))
def section(brain, key, symbol="NIFTY"): return _decorate(_section0(brain, key, symbol), brain)
def diagram(brain):
    """Tree for the AI Team diagram: CEO -> departments (head + bots) -> execution chain."""
    ds = directory(brain); deps = []
    for d in (1, 2, 3, 4):
        m = [e for e in ds if e["dep"] == d]; head = next((e for e in m if e["is_head"]), None)
        deps.append(dict(dep=d, tag=dep_tag(d), name=DEPT[d], head=head and dict(label=head["label"], ok=head["ok"]), bots=[dict(label=e["label"], ok=e["ok"]) for e in m if e is not head]))
    ceo = next(e for e in ds if e["key"] == "ceo")
    return dict(ceo=dict(label=ceo["label"], ok=ceo["ok"]), departments=deps, chain=["CEO decision (score, vetoes, size, stop, target)", "Risk Guard (daily loss, order value, positions, orders/sec, kill switch)", "Broker router (segment -> account, backup account)", "Order: paper engine or live broker", "Smart order (SL, trailing, break-even, profit lock, candle SL, targets)", "Trade log with reasoning + Telegram / Email / WhatsApp alert", "Mistake-Learning bot reviews losses and adjusts weights"])
