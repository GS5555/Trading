"""Watchlists, Excel-style formulas, auto-filtered action list, trigger history, spread charts."""
import ast, re, math, datetime as dt, threading
from . import config

# ---------- safe Excel-style formula evaluator ----------
_FUNCS = dict(abs=abs, min=min, max=max, round=round, sqrt=math.sqrt, IF=lambda c, a, b: a if c else b,
              AVG=lambda *a: sum(a) / len(a), SUM=lambda *a: sum(a), MAX=max, MIN=min, ABS=abs, ROUND=round)
_OK = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.Call, ast.Name, ast.Constant, ast.IfExp, ast.Load,
       ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Mod, ast.Pow, ast.USub, ast.UAdd, ast.Not, ast.And, ast.Or, ast.Gt, ast.GtE,
       ast.Lt, ast.LtE, ast.Eq, ast.NotEq)

def _prep(f):
    f = f.strip().lstrip("=")
    f = re.sub(r"\bAND\b", " and ", f, flags=re.I); f = re.sub(r"\bOR\b", " or ", f, flags=re.I); f = re.sub(r"\bNOT\b", " not ", f, flags=re.I)
    f = f.replace("<>", "!=").replace("%", " /100 ") if "%" in f and "chg_pct" not in f and False else f.replace("<>", "!=")
    return re.sub(r"(?<![<>=!])=(?!=)", "==", f)

def evaluate(formula, env):
    tree = ast.parse(_prep(formula), mode="eval")
    for n in ast.walk(tree):
        if not isinstance(n, _OK): raise ValueError(f"'{type(n).__name__}' is not allowed in formulas")
        if isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and n.func.id in _FUNCS): raise ValueError("Unknown function")
    return eval(compile(tree, "<formula>", "eval"), {"__builtins__": {}}, {**_FUNCS, **env})

VARIABLES = ["ltp", "open", "high", "low", "prev_close", "chg_pct", "volume", "buy_qty", "sell_qty", "imbalance_pct", "oi", "oi_chg_pct",
             "vol_avg3", "vol_avg5", "vol_sum3", "vol_sum5", "vol_rel", "y_volume", "y_deliv_qty", "y_deliv_pct", "vol_vs_y_deliv_pct"]

DEFAULT_COLUMNS = [
    dict(name="Vol >= 5x avg(3d)", formula="IF(volume >= 5*vol_avg3, 1, 0)"),
    dict(name="Vol >= 10x avg(5d)", formula="IF(volume >= 10*vol_avg5, 1, 0)"),
    dict(name="Today vs yday delivered %", formula="vol_vs_y_deliv_pct"),
    dict(name="Range % of price", formula="round((high-low)/ltp*100, 2)"),
]

class Watchlists:
    def __init__(self, market):
        self.m = market
        d = config.load_json("watchlists.json", {})
        self.custom = d.get("custom", {"My Favourites": ["RELIANCE", "TCS", "HDFCBANK", "SBIN", "NIFTY:CUR", "BANKNIFTY:CUR", "CRUDEOIL:CUR", "CRUDEOIL:NEXT", "USDINR:CUR"]})
        self.columns = d.get("columns", DEFAULT_COLUMNS)
        self.filter = d.get("filter", dict(threshold=100, extra="", source="Master (all NSE stocks + small caps)"))
        self.active, self.history = {}, d.get("history", [])
        self.lock = threading.RLock()

    def save(self):
        config.save_json("watchlists.json", dict(custom=self.custom, columns=self.columns, filter=self.filter, history=self.history[-300:]))

    # ---------- lists ----------
    def prebuilt(self):
        m, out = self.m, {}
        eq = [s for s in m.order if m.inst[s]["kind"] == "EQ"]
        out["Master (all NSE stocks + small caps)"] = eq
        for sec in sorted({m.inst[s]["sector"] for s in eq}): out[f"Sector: {sec}"] = [s for s in eq if m.inst[s]["sector"] == sec]
        out["Segment: Indices"] = [s for s in m.order if m.inst[s]["kind"] == "IDX"]
        for tag, nm in (("CUR", "Current month"), ("NEXT", "Next month"), ("NEXT2", "Next-to-next month")):
            out[f"Futures: {nm}"] = [s for s in m.order if m.inst[s].get("tag") == tag and m.inst[s]["segment"] == "NSE_FO"]
        out["Segment: MCX commodities (auto months)"] = [f"{u}:{t}" for u in ("CRUDEOIL", "GOLD", "SILVER", "NATURALGAS") for t in ("CUR", "NEXT", "NEXT2")]
        out["Segment: Currencies"] = ["USDINR:CUR", "USDINR:NEXT", "USDINR:NEXT2", "USDINR"]
        out["Global: commodities, forex, CFDs"] = [s for s in m.order if m.inst[s]["kind"] == "GLOBAL"]
        out["Small caps (demo)"] = [s for s in eq if m.inst[s].get("small")]
        return out

    def all_lists(self):
        pb = self.prebuilt()
        return dict(prebuilt=pb, custom=self.custom)

    def set_custom(self, name, symbols):
        for s in symbols: self.m.resolve(s)
        self.custom[name] = symbols; self.save()

    def delete_custom(self, name): self.custom.pop(name, None); self.save()

    def symbols_of(self, name):
        if name in self.custom: return self.custom[name]
        return self.prebuilt().get(name, [])

    # ---------- rows ----------
    def variables(self, sym):
        q = self.m.quote(sym); sym = q["symbol"]
        v = self.m.daily_volumes(sym, 5)
        v3, v5 = v[-3:], v
        b = self.m.latest_bhav(sym) or {}
        frac = self.m.session_fraction()
        env = {k: q[k] for k in ("ltp", "open", "high", "low", "prev_close", "chg_pct", "volume", "buy_qty", "sell_qty", "imbalance_pct", "oi", "oi_chg_pct")}
        a3 = sum(v3) / len(v3) if v3 else 0; a5 = sum(v5) / len(v5) if v5 else 0
        env.update(vol_avg3=round(a3), vol_avg5=round(a5), vol_sum3=sum(v3), vol_sum5=sum(v5),
                   vol_rel=round(q["volume"] / (a5 * frac), 2) if a5 else 0,
                   y_volume=v[-1] if v else 0, y_deliv_qty=b.get("delivered_qty", 0), y_deliv_pct=b.get("delivery_pct", 0),
                   vol_vs_y_deliv_pct=round(q["volume"] / b["delivered_qty"] * 100, 1) if b.get("delivered_qty") else 0)
        return q, env

    def row(self, token):
        try: q, env = self.variables(token)
        except KeyError: return None
        r = dict(symbol=q["symbol"], token=token, sector=q["sector"], ltp=q["ltp"], chg_pct=q["chg_pct"], volume=q["volume"],
                 buy_qty=q["buy_qty"], sell_qty=q["sell_qty"], imbalance_pct=q["imbalance_pct"], dir=q["imbalance_dir"], circuit=q["circuit"],
                 vol_rel=env["vol_rel"], y_deliv_pct=env["y_deliv_pct"], oi_chg_pct=q["oi_chg_pct"], custom={})
        for c in self.columns:
            try: r["custom"][c["name"]] = evaluate(c["formula"], env)
            except Exception as e: r["custom"][c["name"]] = f"ERR: {e}"
        return r

    def rows(self, name):
        return [r for r in (self.row(t) for t in self.symbols_of(name)) if r]

    def check_formula(self, formula):
        _, env = self.variables("RELIANCE")
        try: return dict(ok=True, value=evaluate(formula, env))
        except Exception as e: return dict(ok=False, error=str(e))

    # ---------- filtered action list + trigger history ----------
    def passes(self, env, q):
        f = self.filter
        if q["imbalance_pct"] < float(f["threshold"]): return False
        if f.get("extra"):
            try: return bool(evaluate(f["extra"], env))
            except Exception: return False
        return True

    def scan(self, now):
        src = self.symbols_of(self.filter["source"]) or self.symbols_of("Master (all NSE stocks + small caps)")
        seen = set()
        with self.lock:
            for tok in src:
                try: q, env = self.variables(tok)
                except KeyError: continue
                sym = q["symbol"]; ok = self.passes(env, q); seen.add(sym)
                if ok and sym not in self.active:
                    self.active[sym] = dict(symbol=sym, since=now.strftime("%Y-%m-%d %H:%M"), trigger_value=q["imbalance_pct"], dir=q["imbalance_dir"],
                                            trigger_price=q["ltp"], extreme=q["ltp"], last_value=q["imbalance_pct"], vol_rel=env["vol_rel"])
                elif ok:
                    a = self.active[sym]; a["last_value"] = q["imbalance_pct"]; a["extreme"] = max(a["extreme"], q["ltp"]) if a["dir"] == "BUY" else min(a["extreme"], q["ltp"])
                elif not ok and sym in self.active:
                    a = self.active.pop(sym)
                    sign = 1 if a["dir"] == "BUY" else -1
                    self.history.append(dict(date=a["since"][:10], time=a["since"][11:], symbol=sym, dir=a["dir"], trigger_metric="Buy/Sell imbalance %",
                                             trigger_value=a["trigger_value"], peak_value=a["last_value"], trigger_price=a["trigger_price"],
                                             dropped_at=now.strftime("%H:%M"), drop_price=q["ltp"], best_move_pct=round((a["extreme"] / a["trigger_price"] - 1) * 100 * sign, 2),
                                             move_at_drop_pct=round((q["ltp"] / a["trigger_price"] - 1) * 100 * sign, 2), move_now_pct=0.0, vol_rel=a["vol_rel"]))
            for h in self.history[-60:]:   # follow-through after the drop
                try: h["move_now_pct"] = round((self.m.st[h["symbol"]]["price"] / h["trigger_price"] - 1) * 100 * (1 if h["dir"] == "BUY" else -1), 2)
                except Exception: pass
            self.history = self.history[-300:]

    def filtered(self):
        out = []
        for sym, a in self.active.items():
            r = self.row(sym)
            if r: out.append({**r, "since": a["since"], "trigger_value": a["trigger_value"], "trigger_price": a["trigger_price"]})
        return sorted(out, key=lambda r: -r["imbalance_pct"])

# ---------- spread / ratio chart ----------
_SPR = re.compile(r"^\s*(\S+)\s+([\-\+\*/])\s+(\S+)\s*$")
def spread(market, expr, tf="5m", limit=300):
    mt = _SPR.match(expr)
    if not mt: raise ValueError("Use the form 'SYMBOL_A - SYMBOL_B' (spaces around the operator). Operators: - + * /")
    a, op, b = mt.groups()
    A = {c["t"]: c for c in market.candles_tf(a, tf, 5000)}; B = {c["t"]: c for c in market.candles_tf(b, tf, 5000)}
    f = dict({"-": lambda x, y: x - y, "+": lambda x, y: x + y, "*": lambda x, y: x * y, "/": lambda x, y: x / y if y else 0})[op]
    out = []
    for t in sorted(set(A) & set(B)):
        x, y = A[t], B[t]
        o, c = f(x["o"], y["o"]), f(x["c"], y["c"])
        ext = [o, c, f(x["h"], y["h"]), f(x["l"], y["l"]), f(x["h"], y["l"]), f(x["l"], y["h"])]
        out.append(dict(t=t, o=round(o, 4), h=round(max(ext), 4), l=round(min(ext), 4), c=round(c, 4), v=int(x["v"] + y["v"]), oi=0))
    out = out[-limit:]
    cl = [c["c"] for c in out]
    if len(cl) > 2:
        mean = sum(cl) / len(cl); sd = math.sqrt(sum((x - mean) ** 2 for x in cl) / len(cl)) or 1e-9
        stats = dict(last=cl[-1], mean=round(mean, 4), min=min(cl), max=max(cl), zscore=round((cl[-1] - mean) / sd, 2))
    else: stats = {}
    return dict(expr=f"{market.resolve(a)} {op} {market.resolve(b)}", tf=tf, candles=out, stats=stats)
