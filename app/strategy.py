"""Strategy engine: expression DSL, plain-English builder, TradingView Pine importer (simple scripts), prebuilt strategies,
option multi-leg builder, backtester and live paper runner."""
import ast, re, math, operator
from . import indicators as I

# ---------- series type used by the DSL ----------
class S:
    def __init__(self, v): self.v = v
    def _b(self, o, f):
        ov = o.v if isinstance(o, S) else [o] * len(self.v)
        return S([None if (a is None or b is None) else f(a, b) for a, b in zip(self.v, ov)])
    def _c(self, o, f):
        ov = o.v if isinstance(o, S) else [o] * len(self.v)
        return S([False if (a is None or b is None) else bool(f(a, b)) for a, b in zip(self.v, ov)])
    def __add__(s, o): return s._b(o, operator.add)
    def __radd__(s, o): return s._b(o, lambda a, b: b + a)
    def __sub__(s, o): return s._b(o, operator.sub)
    def __rsub__(s, o): return s._b(o, lambda a, b: b - a)
    def __mul__(s, o): return s._b(o, operator.mul)
    def __rmul__(s, o): return s._b(o, lambda a, b: b * a)
    def __truediv__(s, o): return s._b(o, lambda a, b: a / b if b else None)
    def __rtruediv__(s, o): return s._b(o, lambda a, b: b / a if a else None)
    def __neg__(s): return S([None if a is None else -a for a in s.v])
    def __gt__(s, o): return s._c(o, operator.gt)
    def __ge__(s, o): return s._c(o, operator.ge)
    def __lt__(s, o): return s._c(o, operator.lt)
    def __le__(s, o): return s._c(o, operator.le)
    def __eq__(s, o): return s._c(o, operator.eq)
    def __ne__(s, o): return s._c(o, operator.ne)
    def __and__(s, o): return S([bool(a) and bool(b) for a, b in zip(s.v, (o.v if isinstance(o, S) else [o] * len(s.v)))])
    def __or__(s, o): return S([bool(a) or bool(b) for a, b in zip(s.v, (o.v if isinstance(o, S) else [o] * len(s.v)))])
    def __invert__(s): return S([not bool(a) for a in s.v])
    __hash__ = None

def _v(x, n): return x.v if isinstance(x, S) else [x] * n
def _wrap(f):
    def g(s, n=14, *a):
        n = int(n.v[0] if isinstance(n, S) else n)
        return S(f(s.v, n))
    return g
def _prev(s, n=1):
    n = int(n); return S([None] * n + s.v[:-n or None][:len(s.v) - n]) if n else s
def _cross(a, b, up=True):
    av, bv = a.v, _v(b, len(a.v)); out = [False]
    for i in range(1, len(av)):
        if None in (av[i], bv[i], av[i - 1], bv[i - 1]): out.append(False)
        else: out.append(av[i - 1] <= bv[i - 1] and av[i] > bv[i] if up else av[i - 1] >= bv[i - 1] and av[i] < bv[i])
    return S(out)

class _Env:
    def __init__(self, bars):
        self.n = len(bars)
        c = [b["c"] for b in bars]; h = [b["h"] for b in bars]; l = [b["l"] for b in bars]; o = [b["o"] for b in bars]; v = [b["v"] for b in bars]
        self.base = dict(open=S(o), high=S(h), low=S(l), close=S(c), volume=S(v), hl2=S([(a + b) / 2 for a, b in zip(h, l)]),
                         hour=S([int(b["t"][11:13]) for b in bars]), minute=S([int(b["t"][14:16]) for b in bars]),
                         bar_index=S(list(range(len(bars)))))
        days = [b["t"][:10] for b in bars]
        def orb(kind, n=3):
            out, cnt, cur, hi, lo = [], 0, None, -1e18, 1e18
            for i, d in enumerate(days):
                if d != cur: cur, cnt, hi, lo = d, 0, -1e18, 1e18
                cnt += 1
                if cnt <= n: hi, lo = max(hi, h[i]), min(lo, l[i])
                out.append((hi if kind == "h" else lo) if cnt > n else None)
            return S(out)
        self.fn = dict(sma=_wrap(I.sma), ema=_wrap(I.ema), rsi=_wrap(I.rsi), stdev=_wrap(I.stdev), highest=_wrap(I.highest), lowest=_wrap(I.lowest),
                       atr=lambda n=14: S(I.atr(h, l, c, int(n))), vwap=lambda: S(I.vwap(h, l, c, v)), prev=_prev,
                       crossover=lambda a, b: _cross(a, b, True), crossunder=lambda a, b: _cross(a, b, False),
                       orb_high=lambda n=3: orb("h", int(n)), orb_low=lambda n=3: orb("l", int(n)), abs=lambda s: S([None if x is None else abs(x) for x in s.v]),
                       nz=lambda s, r=0: S([r if x is None else x for x in s.v]) if isinstance(s, S) else s)

class _Fix(ast.NodeTransformer):
    def visit_BoolOp(self, n):
        self.generic_visit(n); op = ast.BitAnd() if isinstance(n.op, ast.And) else ast.BitOr()
        r = n.values[0]
        for x in n.values[1:]: r = ast.BinOp(left=r, op=op, right=x)
        return r
    def visit_UnaryOp(self, n):
        self.generic_visit(n)
        return ast.UnaryOp(op=ast.Invert(), operand=n.operand) if isinstance(n.op, ast.Not) else n

_SAFE = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.Call, ast.Name, ast.Constant, ast.Load, ast.Add, ast.Sub, ast.Mult,
         ast.Div, ast.USub, ast.UAdd, ast.Not, ast.And, ast.Or, ast.Gt, ast.GtE, ast.Lt, ast.LtE, ast.Eq, ast.NotEq, ast.BitAnd, ast.BitOr, ast.Invert, ast.Subscript, ast.Index if hasattr(ast, "Index") else ast.Load)

def eval_expr(expr, env, vars_):
    t = ast.parse(expr.strip(), mode="eval")
    for n in ast.walk(t):
        if not isinstance(n, _SAFE + (ast.Slice,)): raise ValueError(f"Not allowed in a strategy rule: {type(n).__name__}")
        if isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and n.func.id in env.fn): raise ValueError("Unknown function in rule")
    t = ast.fix_missing_locations(_Fix().visit(t))
    r = eval(compile(t, "<rule>", "eval"), {"__builtins__": {}}, {**env.base, **env.fn, **vars_})
    return r if isinstance(r, S) else S([r] * env.n)

# ---------- plain English -> rules ----------
def _cond(txt):
    t = txt.strip().lower().replace("price", "close").replace("moving average", "sma")
    P = [
        (r"(sma|ema)\s*\(?(\d+)\)?\s*(?:crosses?|crossing)\s*(?:above|over|up through)\s*(?:the\s*)?(sma|ema)\s*\(?(\d+)\)?", lambda m: f"crossover({m[1]}(close,{m[2]}),{m[3]}(close,{m[4]}))"),
        (r"(sma|ema)\s*\(?(\d+)\)?\s*(?:crosses?|crossing)\s*(?:below|under|down through)\s*(?:the\s*)?(sma|ema)\s*\(?(\d+)\)?", lambda m: f"crossunder({m[1]}(close,{m[2]}),{m[3]}(close,{m[4]}))"),
        (r"close\s*(?:crosses?|crossing)\s*(?:above|over)\s*(?:the\s*)?(sma|ema)\s*\(?(\d+)\)?", lambda m: f"crossover(close,{m[1]}(close,{m[2]}))"),
        (r"close\s*(?:crosses?|crossing)\s*(?:below|under)\s*(?:the\s*)?(sma|ema)\s*\(?(\d+)\)?", lambda m: f"crossunder(close,{m[1]}(close,{m[2]}))"),
        (r"rsi\s*\(?(\d+)?\)?\s*(?:is\s*)?(?:below|under|less than|<)\s*(\d+(?:\.\d+)?)", lambda m: f"rsi(close,{m[1] or 14}) < {m[2]}"),
        (r"rsi\s*\(?(\d+)?\)?\s*(?:is\s*)?(?:above|over|greater than|more than|>)\s*(\d+(?:\.\d+)?)", lambda m: f"rsi(close,{m[1] or 14}) > {m[2]}"),
        (r"close\s*(?:is\s*)?(?:above|over|>)\s*(?:the\s*)?(sma|ema)\s*\(?(\d+)\)?", lambda m: f"close > {m[1]}(close,{m[2]})"),
        (r"close\s*(?:is\s*)?(?:below|under|<)\s*(?:the\s*)?(sma|ema)\s*\(?(\d+)\)?", lambda m: f"close < {m[1]}(close,{m[2]})"),
        (r"close\s*(?:is\s*)?(?:above|over)\s*vwap", lambda m: "close > vwap()"),
        (r"close\s*(?:is\s*)?(?:below|under)\s*vwap", lambda m: "close < vwap()"),
        (r"volume\s*(?:is\s*)?(?:>=|at least|above|over|greater than)\s*(\d+(?:\.\d+)?)\s*x\s*(?:the\s*)?(?:average|avg)(?:\s*volume)?", lambda m: f"volume >= {m[1]}*sma(volume,20)"),
        (r"close\s*(?:breaks?|crosses?|goes)\s*(?:above|over)\s*(?:the\s*)?(\d+)[\s-]*(?:bar|candle|period|day)?\s*high", lambda m: f"close > prev(highest(high,{m[1]}),1)"),
        (r"close\s*(?:breaks?|crosses?|falls?|goes)\s*(?:below|under)\s*(?:the\s*)?(\d+)[\s-]*(?:bar|candle|period|day)?\s*low", lambda m: f"close < prev(lowest(low,{m[1]}),1)"),
        (r"close\s*(?:breaks?|crosses?)\s*(?:above|over)\s*(?:the\s*)?opening range(?: high)?", lambda m: "close > orb_high(3)"),
        (r"close\s*(?:breaks?|falls?|crosses?)\s*(?:below|under)\s*(?:the\s*)?opening range(?: low)?", lambda m: "close < orb_low(3)"),
    ]
    for pat, f in P:
        m = re.fullmatch(pat, t.strip())
        if m: return f(m)
    return None

def _clause_expr(text):
    parts = re.split(r"\s+(and|or)\s+", text.strip()); out, bad, op = [], [], None
    exprs = []
    for i, p in enumerate(parts):
        if p in ("and", "or"): op = " & " if p == "and" else " | "; exprs.append(op); continue
        e = _cond(p)
        if e is None: bad.append(p)
        else: exprs.append("(" + e + ")")
    return "".join(exprs), bad

def parse_english(text):
    t = " " + re.sub(r"\s+", " ", text.lower().replace("\n", ". ")) + " "
    keys = [("long_entry", r"(?:buy|go long|long entry|enter long)"), ("long_exit", r"(?:sell|exit(?: long)?|square off|close long)"),
            ("short_entry", r"(?:short|go short|sell short|enter short)"), ("short_exit", r"(?:cover|exit short|close short)")]
    marks = []
    for k, pat in keys:
        for m in re.finditer(r"[\s,;.]" + pat + r"\s+(?:when|if|once|as soon as)\s+", t): marks.append((m.start(), m.end(), k))
    marks.sort(); st = dict(name="My English strategy", long_entry="", long_exit="", short_entry="", short_exit="", stop_pct=0, target_pct=0, vars={})
    notes, bad_all = [], []
    for i, (s, e, k) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else len(t)
        body = re.split(r"[,;.]|\s(?:with|and a|and)\s+(?=stop|target|take)|\sstop loss|\starget", t[e:end])[0]
        body = re.sub(r"\s+(and|or|then)\s*$", "", body.strip())
        # a "sell when" that overlaps "short"/"sell short" belongs to short_entry
        if k == "long_exit" and re.match(r"[\s,;.]sell short", t[s:e]): k = "short_entry"
        ex, bad = _clause_expr(body)
        if ex: st[k] = ex if not st[k] else st[k] + " | " + ex
        bad_all += bad
    m = re.search(r"stop[\s-]*loss(?: of| at)?\s*(\d+(?:\.\d+)?)\s*%", t);  st["stop_pct"] = float(m[1]) if m else 0
    m = re.search(r"(?:target|take profit)(?: of| at)?\s*(\d+(?:\.\d+)?)\s*%", t); st["target_pct"] = float(m[1]) if m else 0
    if not st["long_entry"] and not st["short_entry"]: bad_all.append("no entry rule found (write e.g. 'buy when RSI(14) below 30')")
    return dict(strategy=st, unparsed=bad_all, explanation=[f"{k.replace('_', ' ')}: {st[k]}" for k in ("long_entry", "long_exit", "short_entry", "short_exit") if st[k]] +
                ([f"stop loss {st['stop_pct']}%"] if st["stop_pct"] else []) + ([f"target {st['target_pct']}%"] if st["target_pct"] else []))

# ---------- TradingView Pine importer (simple scripts) ----------
def _pine_expr(e, warn):
    e = re.sub(r"\bta\.(\w+)", r"\1", e); e = re.sub(r"\bmath\.abs", "abs", e)
    e = re.sub(r"\bchange\(([^()]+)\)", r"(\1 - prev(\1,1))", e)
    e = re.sub(r"(\b[A-Za-z_]\w*)\[(\d+)\]", r"prev(\1,\2)", e)
    e = e.replace("vwap", "vwap()") if re.search(r"\bvwap\b(?!\()", e) else e
    e = re.sub(r"\batr\((\d+)\)", r"atr(\1)", e)
    if "?" in e or "macd" in e or "bb(" in e: warn.append(f"Unsupported expression (ternary/MACD/BB): {e}"); return None
    return e.strip()

def parse_pine(code):
    warn, vars_ = [], {}
    st = dict(name="Imported Pine strategy", long_entry="", long_exit="", short_entry="", short_exit="", stop_pct=0, target_pct=0, vars=vars_)
    m = re.search(r"strategy\(\s*[\"']([^\"']+)", code)
    if m: st["name"] = m[1]
    lines = [re.sub(r"//.*", "", ln).rstrip() for ln in code.splitlines()]
    cur_cond, cur_ind = None, 0
    for ln in lines:
        if not ln.strip() or ln.strip().startswith(("strategy(", "indicator(", "plot", "//@", "bgcolor", "hline", "label.", "alertcondition")): continue
        ind = len(ln) - len(ln.lstrip()); s = ln.strip()
        if cur_cond is not None and ind <= cur_ind and not s.startswith("strategy."): cur_cond = None
        m = re.match(r"if\s+(.+)$", s)
        if m and ind == 0 or (m and cur_cond is None):
            cur_cond = _pine_expr(m[1], warn); cur_ind = ind; continue
        m = re.match(r"strategy\.entry\(\s*[\"'][^\"']*[\"']\s*,\s*strategy\.(long|short)(?:.*?when\s*=\s*(.+?))?\s*\)", s)
        if m:
            cond = _pine_expr(m[2], warn) if m[2] else cur_cond
            k = "long_entry" if m[1] == "long" else "short_entry"
            if cond: st[k] = f"({st[k]}) | ({cond})" if st[k] else cond
            continue
        m = re.match(r"strategy\.(close|close_all|exit)\(\s*([^)]*)\)", s)
        if m:
            if m[1] == "exit":
                warn.append("strategy.exit() stop/limit prices are not converted - set Stop-loss % / Target % in the backtest panel instead.")
                continue
            if cur_cond:
                k = "short_exit" if re.search(r"short|sell", m[2], re.I) else "long_exit"
                st[k] = f"({st[k]}) | ({cur_cond})" if st[k] else cur_cond
            continue
        m = re.match(r"(?:var\s+)?(?:float\s+|int\s+|bool\s+)?(\w+)\s*:?=\s*(.+)$", s)
        if m and ind == 0:
            name, rhs = m[1], m[2]
            mi = re.match(r"input(?:\.\w+)?\(\s*([^,)]+)", rhs)
            e = mi[1].strip() if mi else _pine_expr(rhs, warn)
            if e is not None: vars_[name] = e
            continue
        if cur_cond is None and not s.startswith(("//", "var ", "if ", "for ", "else")): warn.append(f"Skipped line: {s[:70]}")
    if not (st["long_entry"] or st["short_entry"]): warn.append("No strategy.entry() found - only simple 'if condition / strategy.entry' scripts are supported.")
    return dict(strategy=st, warnings=warn)

# ---------- prebuilt strategies ----------
PREBUILT = {
 "SMA 20/50 crossover (trend)": dict(long_entry="crossover(sma(close,20),sma(close,50))", long_exit="crossunder(sma(close,20),sma(close,50))", short_entry="", short_exit="", stop_pct=1.5, target_pct=0, vars={}),
 "RSI mean reversion": dict(long_entry="rsi(close,14) < 30", long_exit="rsi(close,14) > 55", short_entry="rsi(close,14) > 70", short_exit="rsi(close,14) < 45", stop_pct=1.0, target_pct=2.0, vars={}),
 "Opening range breakout (15 min)": dict(long_entry="close > orb_high(3) & hour < 14", long_exit="", short_entry="close < orb_low(3) & hour < 14", short_exit="", stop_pct=0.6, target_pct=1.2, vars={}),
 "Bollinger bounce": dict(long_entry="close < mid - 2*sd", long_exit="close > mid", short_entry="close > mid + 2*sd", short_exit="close < mid", stop_pct=1.5, target_pct=0, vars=dict(mid="sma(close,20)", sd="stdev(close,20)")),
 "VWAP trend follower": dict(long_entry="crossover(close,vwap())", long_exit="crossunder(close,vwap())", short_entry="crossunder(close,vwap())", short_exit="crossover(close,vwap())", stop_pct=0.8, target_pct=0, vars={}),
 "Volume breakout": dict(long_entry="volume >= 3*sma(volume,20) & close > prev(highest(high,20),1)", long_exit="close < sma(close,10)", short_entry="", short_exit="", stop_pct=1.0, target_pct=2.0, vars={}),
}

def option_strategy(name, chain, qty=1):
    rows = {r["strike"]: r for r in chain["rows"]}; atm, step = chain["atm"], chain["step"]
    def leg(t, side, off=0):
        k = atm + off * step; r = rows.get(k) or rows[min(rows, key=lambda z: abs(z - k))]
        return dict(type=t, side=side, strike=r["strike"], premium=(r["ce"] if t == "CE" else r["pe"])["ltp"], qty=qty)
    T = {
        "Short straddle": [leg("CE", "SELL", 0), leg("PE", "SELL", 0)],
        "Long straddle": [leg("CE", "BUY", 0), leg("PE", "BUY", 0)],
        "Short strangle": [leg("CE", "SELL", 3), leg("PE", "SELL", -3)],
        "Iron condor": [leg("CE", "SELL", 3), leg("CE", "BUY", 5), leg("PE", "SELL", -3), leg("PE", "BUY", -5)],
        "Bull call spread": [leg("CE", "BUY", 0), leg("CE", "SELL", 3)],
        "Bear put spread": [leg("PE", "BUY", 0), leg("PE", "SELL", -3)],
        "Protective put (hedge long)": [dict(type="FUT", side="BUY", strike=0, premium=chain["spot"], qty=qty), leg("PE", "BUY", -2)],
        "Covered call (hedge long)": [dict(type="FUT", side="BUY", strike=0, premium=chain["spot"], qty=qty), leg("CE", "SELL", 3)],
        "Collar (hedge long)": [dict(type="FUT", side="BUY", strike=0, premium=chain["spot"], qty=qty), leg("PE", "BUY", -3), leg("CE", "SELL", 3)],
    }
    return T

# ---------- backtester ----------
def backtest(bars, st, qty=1, fee_pct=0.03, intraday=True, stop_pct=None, target_pct=None):
    n = len(bars)
    if n < 30: return dict(error="Not enough candles to backtest (need 30+).")
    env = _Env(bars); vars_ = {}
    for k, e in (st.get("vars") or {}).items():
        vars_[k] = eval_expr(str(e), env, vars_) if not re.fullmatch(r"-?\d+(\.\d+)?", str(e).strip()) else S([float(e)] * n)
    sig = {k: (eval_expr(st[k], env, vars_).v if st.get(k) else [False] * n) for k in ("long_entry", "long_exit", "short_entry", "short_exit")}
    sl = (stop_pct if stop_pct is not None else st.get("stop_pct", 0)) / 100; tp = (target_pct if target_pct is not None else st.get("target_pct", 0)) / 100
    pos, entry, ei, trades, eq, cum = 0, 0.0, 0, [], [], 0.0
    def close_trade(i, px, why):
        nonlocal pos, cum
        pnl = (px - entry) * pos * qty - (entry + px) * qty * fee_pct / 100
        cum += pnl; trades.append(dict(entry_t=bars[ei]["t"], exit_t=bars[i]["t"], dir="LONG" if pos > 0 else "SHORT", entry=round(entry, 2), exit=round(px, 2), pnl=round(pnl, 2), reason=why)); pos = 0
    for i in range(1, n):
        b = bars[i]
        if pos:
            hit = None
            if pos > 0:
                if sl and b["l"] <= entry * (1 - sl): hit = (entry * (1 - sl), "stop loss")
                elif tp and b["h"] >= entry * (1 + tp): hit = (entry * (1 + tp), "target")
            else:
                if sl and b["h"] >= entry * (1 + sl): hit = (entry * (1 + sl), "stop loss")
                elif tp and b["l"] <= entry * (1 - tp): hit = (entry * (1 - tp), "target")
            if hit: close_trade(i, hit[0], hit[1])
            elif (pos > 0 and sig["long_exit"][i - 1]) or (pos < 0 and sig["short_exit"][i - 1]): close_trade(i, b["o"], "exit signal")
            elif intraday and (i == n - 1 or bars[i + 1]["t"][:10] != b["t"][:10]): close_trade(i, b["c"], "end of day")
        if not pos and not (intraday and (i == n - 1 or bars[i + 1]["t"][:10] != b["t"][:10])):
            if sig["long_entry"][i - 1]: pos, entry, ei = 1, b["o"], i
            elif sig["short_entry"][i - 1]: pos, entry, ei = -1, b["o"], i
        eq.append(round(cum + ((b["c"] - entry) * pos * qty if pos else 0), 2))
    if pos: close_trade(n - 1, bars[-1]["c"], "end of data")
    w = [t["pnl"] for t in trades if t["pnl"] > 0]; l = [t["pnl"] for t in trades if t["pnl"] <= 0]
    peak, dd = 0, 0
    for x in eq: peak = max(peak, x); dd = min(dd, x - peak)
    pn = [t["pnl"] for t in trades]; mean = sum(pn) / len(pn) if pn else 0
    sd = math.sqrt(sum((x - mean) ** 2 for x in pn) / len(pn)) if len(pn) > 1 else 0
    return dict(trades=trades, equity=[dict(t=bars[i + 1]["t"], v=v) for i, v in enumerate(eq)],
                metrics=dict(trades=len(trades), win_rate=round(len(w) / len(trades) * 100, 1) if trades else 0, total_pnl=round(sum(pn), 2),
                             avg_win=round(sum(w) / len(w), 2) if w else 0, avg_loss=round(sum(l) / len(l), 2) if l else 0,
                             profit_factor=round(sum(w) / abs(sum(l)), 2) if l and sum(l) else None, max_drawdown=round(dd, 2),
                             expectancy=round(mean, 2), sharpe_like=round(mean / sd * math.sqrt(len(pn)), 2) if sd else 0,
                             buy_hold=round((bars[-1]["c"] - bars[0]["c"]) * qty, 2)), bars=n)

# ---------- live paper runner ----------
class LiveRunner:
    """Evaluates deployed strategies whenever a new candle closes and sends paper orders through the router (so risk rules apply)."""
    def __init__(self, market, router):
        self.m, self.router, self.deployed, self._last = market, router, [], None
    def deploy(self, symbol, tf, st, qty, name): 
        d = dict(id=len(self.deployed) + 1, symbol=self.m.resolve(symbol), tf=tf, strategy=st, qty=qty, name=name, pos=0, log=[]); self.deployed.append(d); return d
    def remove(self, i): self.deployed = [d for d in self.deployed if d["id"] != i]
    def tick(self):
        key = (self.m.vdate, self.m.vidx)
        if key == self._last: return
        self._last = key
        for d in self.deployed:
            bars = self.m.candles_tf(d["symbol"], d["tf"], 400)[:-1]          # completed candles only
            if len(bars) < 30: continue
            try:
                env = _Env(bars); vv = {}
                for k, e in (d["strategy"].get("vars") or {}).items(): vv[k] = eval_expr(str(e), env, vv)
                last = lambda k: bool(eval_expr(d["strategy"][k], env, vv).v[-1]) if d["strategy"].get(k) else False
                if d["pos"] == 0 and last("long_entry"): self._go(d, "BUY", 1, d["qty"])
                elif d["pos"] == 0 and last("short_entry"): self._go(d, "SELL", -1, d["qty"])
                elif d["pos"] > 0 and last("long_exit"): self._go(d, "SELL", 0, d["qty"])
                elif d["pos"] < 0 and last("short_exit"): self._go(d, "BUY", 0, d["qty"])
            except Exception as e:
                d["log"].append(f"error: {e}")
    def _go(self, d, side, newpos, qty):
        r = self.router.place(d["symbol"], side, qty, "MKT", tag=d["name"])
        d["log"].append(f"{self.m.now():%H:%M} {side} {qty} -> {r.get('status')}"); d["log"] = d["log"][-30:]
        if r.get("status") in ("COMPLETE", "OPEN"): d["pos"] = newpos
