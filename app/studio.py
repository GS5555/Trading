"""Strategy Studio: structured strategy spec (indicators + condition rows + risk), plain-English converter, backtester with full trade details, and a paper/live runner.
Spec = JSON you can edit in the UI. Backtest rules (bar based, conservative): signals use the closed bar, entry at the NEXT bar open, stops are checked against the bar's adverse extreme BEFORE targets
(if both are touched in one bar the stop wins), levels are tightened only after the bar closes."""
import re, math, json, datetime as dt, time
from . import config, store, indicators as I, hasmooth as HS

DIR = config.VAULT / "strategies"; DIR.mkdir(exist_ok=True)
TYPES = {  # type: (default params, outputs, kind)
    "SMA": (dict(len=20, src="close"), ["value"], "overlay"), "EMA": (dict(len=20, src="close"), ["value"], "overlay"), "WMA": (dict(len=20, src="close"), ["value"], "overlay"), "HMA": (dict(len=20, src="close"), ["value"], "overlay"),
    "RSI": (dict(len=14, src="close"), ["value"], "pane"), "ATR": (dict(len=14), ["value"], "pane"), "VWAP": ({}, ["value"], "overlay"), "BOLL": (dict(len=20, mult=2.0, src="close"), ["upper", "mid", "lower"], "overlay"),
    "MACD": (dict(fast=12, slow=26, signal=9, src="close"), ["macd", "signal", "hist"], "pane"), "SUPERTREND": (dict(len=10, mult=3.0), ["value", "dir"], "overlay"), "HIGHEST": (dict(len=20, src="high"), ["value"], "overlay"),
    "LOWEST": (dict(len=20, src="low"), ["value"], "overlay"), "HEIKIN": ({}, ["open", "high", "low", "close"], "overlay"),
    "HASMOOTH": (dict(HS.DEFAULTS), ["cur_open", "cur_high", "cur_low", "cur_close", "cur_bull", "htf_open", "htf_close", "htf_bull"], "overlay"),
}
PRICE = ["open", "high", "low", "close", "volume", "hl2", "hlc3", "ohlc4"]
OPS = [">", "<", ">=", "<=", "==", "crosses above", "crosses below", "rising", "falling", "turns true", "turns false"]

def _src(bars, name):
    return {"open": [b["o"] for b in bars], "high": [b["h"] for b in bars], "low": [b["l"] for b in bars], "close": [b["c"] for b in bars], "volume": [b["v"] for b in bars],
            "hl2": [(b["h"] + b["l"]) / 2 for b in bars], "hlc3": [(b["h"] + b["l"] + b["c"]) / 3 for b in bars], "ohlc4": [(b["o"] + b["h"] + b["l"] + b["c"]) / 4 for b in bars]}[name]
def _n(x): return [None if v is None else float(v) for v in x]

def compute_indicator(bars, ind, daily=None):
    t, p = ind["type"], {**TYPES[ind["type"]][0], **(ind.get("params") or {})}; src = _src(bars, p.get("src", "close")) if "src" in p else None
    if t == "SMA": return dict(value=_n(I.sma(src, int(p["len"]))))
    if t == "EMA": return dict(value=_n(HS.ema(src, int(p["len"]))))
    if t == "WMA": return dict(value=HS.wma(src, int(p["len"])))
    if t == "HMA": return dict(value=HS.hma(src, int(p["len"])))
    if t == "RSI": return dict(value=_n(I.rsi(src, int(p["len"]))))
    if t == "ATR": return dict(value=_n(I.atr([b["h"] for b in bars], [b["l"] for b in bars], [b["c"] for b in bars], int(p["len"]))))
    if t == "VWAP":
        out, pv, vv, day = [], 0.0, 0.0, None
        for b in bars:
            if b["t"].date() != day: day = b["t"].date(); pv = vv = 0.0
            tp = (b["h"] + b["l"] + b["c"]) / 3; pv += tp * (b["v"] or 1); vv += (b["v"] or 1); out.append(pv / vv)
        return dict(value=out)
    if t == "BOLL":
        m = I.sma(src, int(p["len"])); sd = I.stdev(src, int(p["len"])); k = float(p["mult"])
        return dict(upper=[None if m[i] is None else m[i] + k * sd[i] for i in range(len(m))], mid=_n(m), lower=[None if m[i] is None else m[i] - k * sd[i] for i in range(len(m))])
    if t == "MACD":
        f, s_, g = HS.ema(src, int(p["fast"])), HS.ema(src, int(p["slow"])), int(p["signal"]); ml = [None if f[i] is None or s_[i] is None else f[i] - s_[i] for i in range(len(src))]
        valid = [i for i, v in enumerate(ml) if v is not None]; sg = [None] * len(src)
        if valid: part = HS.ema([ml[i] for i in valid], g); [sg.__setitem__(i, part[j]) for j, i in enumerate(valid)]
        return dict(macd=ml, signal=sg, hist=[None if ml[i] is None or sg[i] is None else ml[i] - sg[i] for i in range(len(src))])
    if t == "SUPERTREND":
        n = int(p["len"]); m = float(p["mult"]); a = I.atr([b["h"] for b in bars], [b["l"] for b in bars], [b["c"] for b in bars], n); up, dn, line, dr = [], [], [], []; fu = fl = 0; d = 1
        for i, b in enumerate(bars):
            if a[i] is None: up.append(None); dn.append(None); line.append(None); dr.append(1); continue
            hl = (b["h"] + b["l"]) / 2; bu, bl = hl + m * a[i], hl - m * a[i]
            fu = min(bu, fu) if i and bars[i - 1]["c"] <= fu and up[-1] is not None else bu; fl = max(bl, fl) if i and bars[i - 1]["c"] >= fl and dn[-1] is not None else bl
            d = 1 if b["c"] > fu else -1 if b["c"] < fl else d; up.append(fu); dn.append(fl); line.append(fl if d == 1 else fu); dr.append(d)
        return dict(value=line, dir=dr)
    if t == "HIGHEST": return dict(value=HS.highest(src, int(p["len"])))
    if t == "LOWEST": return dict(value=HS.lowest(src, int(p["len"])))
    if t == "HEIKIN":
        ho, hc = [], [(b["o"] + b["h"] + b["l"] + b["c"]) / 4 for b in bars]
        for i, b in enumerate(bars): ho.append((b["o"] + b["c"]) / 2 if i == 0 else (ho[-1] + hc[i - 1]) / 2)
        return dict(open=ho, high=[max(b["h"], ho[i], hc[i]) for i, b in enumerate(bars)], low=[min(b["l"], ho[i], hc[i]) for i, b in enumerate(bars)], close=hc)
    if t == "HASMOOTH": return HS.compute(bars, p, daily)
    raise ValueError("Unknown indicator " + t)

def _operand(tok, series, bars, n):
    tok = str(tok).strip()
    try: v = float(tok); return [v] * n, tok
    except ValueError: pass
    if tok in PRICE: return _src(bars, tok), tok
    if tok in series: return series[tok], tok
    raise ValueError(f"Unknown series '{tok}'")

def eval_cond(c, series, bars):
    n = len(bars); a, an = _operand(c["a"], series, bars, n); b, bn = _operand(c.get("b", "0"), series, bars, n); op = c["op"]; out = [False] * n
    for i in range(1, n):
        x, y, xp, yp = a[i], b[i], a[i - 1], b[i - 1]
        if x is None: continue
        if op == ">": out[i] = y is not None and x > y
        elif op == "<": out[i] = y is not None and x < y
        elif op == ">=": out[i] = y is not None and x >= y
        elif op == "<=": out[i] = y is not None and x <= y
        elif op == "==": out[i] = y is not None and abs(x - y) < 1e-9
        elif op == "crosses above": out[i] = None not in (y, xp, yp) and xp <= yp and x > y
        elif op == "crosses below": out[i] = None not in (y, xp, yp) and xp >= yp and x < y
        elif op == "rising": out[i] = xp is not None and x > xp
        elif op == "falling": out[i] = xp is not None and x < xp
        elif op == "turns true": out[i] = xp is not None and xp < .5 and x >= .5
        elif op == "turns false": out[i] = xp is not None and xp >= .5 and x < .5
    return out

def eval_group(g, series, bars):
    conds = (g or {}).get("conds") or []; n = len(bars)
    if not conds: return [False] * n, []
    arrs = [eval_cond(c, series, bars) for c in conds]; any_ = (g.get("mode") == "any")
    return [any(a[i] for a in arrs) if any_ else all(a[i] for a in arrs) for i in range(n)], conds

def build_series(bars, spec, daily=None):
    series, meta = {}, []
    for ind in spec.get("indicators", []):
        out = compute_indicator(bars, ind, daily); kind = TYPES[ind["type"]][2]
        for f, v in out.items(): series[ind["id"] if len(out) == 1 and f == "value" else f"{ind['id']}.{f}"] = v
        meta.append(dict(id=ind["id"], type=ind["type"], kind=kind, outputs=list(out), color=ind.get("color"), show=ind.get("show", True)))
    return series, meta

def explain(conds, series, bars, i):
    parts = []
    for c in conds:
        try:
            a, an = _operand(c["a"], series, bars, len(bars)); b, bn = _operand(c.get("b", "0"), series, bars, len(bars)); f = lambda v: "-" if v is None else f"{v:.2f}"
            parts.append(f"{an} ({f(a[i])}) {c['op']}" + ("" if c["op"] in ("rising", "falling", "turns true", "turns false") else f" {bn} ({f(b[i])})"))
        except Exception: pass
    return " and ".join(parts)

def backtest(bars, spec, daily=None):
    n = len(bars)
    if n < 30: return dict(error="Not enough candles (need 30+). Increase the history or use a smaller timeframe.")
    series, meta = build_series(bars, spec, daily); R = spec.get("risk", {}); unit = R.get("unit", "points"); qty = float(spec.get("qty", 1)); side_ok = spec.get("side", "both")
    G = {k: eval_group(spec.get(k), series, bars) for k in ("long_entry", "long_exit", "short_entry", "short_exit")}
    cost = float(R.get("cost", 0)); trades, pos = [], None
    dist = lambda v, ent: float(v) if unit == "points" else ent * float(v) / 100
    def day_end(i): return i == n - 1 or bars[i + 1]["t"].date() != bars[i]["t"].date()
    def close_trade(i, px, why, tpe=None):
        nonlocal pos
        t = pos; sg = t["dir"]; pts = (px - t["entry"]) * sg - cost; t.update(exit_i=i, exit_t=bars[i]["t"].isoformat(), exit=round(px, 4), reason=why, points=round(pts, 4), pct=round(pts / t["entry"] * 100, 4), pnl=round(pts * qty, 2), bars=i - t["entry_i"], sl_final=None if t["sl"] is None else round(t["sl"], 4))
        t["entry_t"] = bars[t["entry_i"]]["t"].isoformat(); trades.append(t); pos = None
    for i in range(1, n):
        b = bars[i]
        if pos:
            sg = pos["dir"]; o, h, l, c = b["o"], b["h"], b["l"], b["c"]; adverse, fav = (l, h) if sg > 0 else (h, l)
            if pos["sl"] is not None and ((sg > 0 and o <= pos["sl"]) or (sg < 0 and o >= pos["sl"])): close_trade(i, o, pos["sl_why"] + " (gap)"); 
            elif pos["tp"] is not None and ((sg > 0 and o >= pos["tp"]) or (sg < 0 and o <= pos["tp"])): close_trade(i, o, "Target (gap)")
            elif pos["sl"] is not None and ((sg > 0 and adverse <= pos["sl"]) or (sg < 0 and adverse >= pos["sl"])): close_trade(i, pos["sl"], pos["sl_why"])
            elif pos["tp"] is not None and ((sg > 0 and fav >= pos["tp"]) or (sg < 0 and fav <= pos["tp"])): close_trade(i, pos["tp"], "Target")
            if pos:
                pos["peak"] = max(pos["peak"], fav) if sg > 0 else min(pos["peak"], fav); pos["mfe"] = max(pos["mfe"], (fav - pos["entry"]) * sg); pos["mae"] = max(pos["mae"], (pos["entry"] - adverse) * sg)
                prof = (pos["peak"] - pos["entry"]) * sg
                def tighten(px, why, flag=None):
                    if pos["sl"] is None or (px > pos["sl"] if sg > 0 else px < pos["sl"]): pos["sl"] = px; pos["sl_why"] = why
                    if flag: pos[flag] = True
                m_ = lambda u, v: v if u == "points" else pos["entry"] * v / 100 if u == "percent" else v / max(qty, 1)         # value in points
                pm = lambda u: prof if u == "points" else prof / pos["entry"] * 100 if u == "percent" else prof * qty
                be = R.get("breakeven")
                if be and be.get("at") and not pos.get("be") and pm(be.get("unit", unit)) >= float(be["at"]): tighten(pos["entry"] + sg * m_(be.get("offset_unit", unit), float(be.get("offset", 0))), "Break-even SL", "be")
                for k, st in enumerate(R.get("profit_lock") or []):
                    if st.get("at") and not pos.get(f"pl{k}") and pm(st.get("unit", "rupees")) >= float(st["at"]): tighten(pos["entry"] + sg * m_(st.get("move_unit", "points"), float(st.get("move_to", 0))) * (1 if st.get("mode", "plus") == "plus" else -1), "Profit-lock SL", f"pl{k}")
                tr = R.get("trail")
                if tr and tr.get("dist") and pm(tr.get("unit", unit)) >= float(tr.get("start", 0)): pos["trail_on"] = True; tighten(pos["peak"] - sg * dist(tr["dist"], pos["entry"]), "Trailing SL")
                tp = R.get("trail_profit")
                if tp and tp.get("by") and pm(tp.get("unit", unit)) >= float(tp.get("start", 0)): pos["tp_on"] = True; tighten(pos["peak"] - sg * dist(tp["by"], pos["entry"]), "Trailing profit")
                cs = R.get("candle_sl")
                if cs and i >= int(cs.get("n", 2)):
                    w = bars[i - int(cs.get("n", 2)) + 1:i + 1]; ref = min(x["l"] for x in w) if sg > 0 else max(x["h"] for x in w); cand = ref - sg * float(cs.get("buffer", 0))
                    if (sg > 0 and cand < c) or (sg < 0 and cand > c): tighten(cand, "Candle SL")
                grp = G["long_exit" if sg > 0 else "short_exit"][0]
                if grp[i]: close_trade(i, c, "Exit signal")
                elif R.get("time_exit") and b["t"].strftime("%H:%M") >= R["time_exit"]: close_trade(i, c, "Time exit")
                elif R.get("max_bars") and i - pos["entry_i"] >= int(R["max_bars"]): close_trade(i, c, "Max bars")
                elif R.get("eod", True) and day_end(i): close_trade(i, c, "End of day")
        if not pos and i < n - 1 and not (R.get("eod", True) and day_end(i)):
            for dr, key in ((1, "long_entry"), (-1, "short_entry")):
                if (dr > 0 and side_ok == "short") or (dr < 0 and side_ok == "long"): continue
                if G[key][0][i - 1]:
                    ent = b["o"]; sl = ent - dr * dist(R["sl"], ent) if R.get("sl") else None; tp = ent + dr * dist(R["target"], ent) if R.get("target") else None
                    pos = dict(id=len(trades) + 1, symbol=spec.get("symbol"), side="LONG" if dr > 0 else "SHORT", dir=dr, entry_i=i, entry=ent, sl=sl, sl0=sl, tp=tp, sl_why="Stop-loss", peak=ent, mfe=0.0, mae=0.0, qty=qty, reason_in=explain(G[key][1], series, bars, i - 1)); break
    if pos: close_trade(n - 1, bars[-1]["c"], "End of data")
    for t in trades:
        t["be_hit"] = bool(t.get("be")); t["trail_on"] = bool(t.get("trail_on")); t["tp_on"] = bool(t.get("tp_on")); t["sl_initial"] = None if t["sl0"] is None else round(t["sl0"], 4); t["target"] = None if t["tp"] is None else round(t["tp"], 4)
        for k in ("sl", "sl0", "tp", "peak", "dir", "sl_why"): t.pop(k, None)
        for k in [k for k in t if k.startswith("pl") and k != "pnl"]: t["profit_lock"] = True; t.pop(k)
        t["mfe"] = round(t["mfe"], 4); t["mae"] = round(t["mae"], 4); t["be"] = None; t.pop("be", None)
    pn = [t["pnl"] for t in trades]; w = [x for x in pn if x > 0]; lo = [x for x in pn if x <= 0]; eq, cum, peak, dd = [], 0.0, 0.0, 0.0
    for t in trades: cum += t["pnl"]; eq.append(dict(t=t["exit_t"], v=round(cum, 2))); peak = max(peak, cum); dd = min(dd, cum - peak)
    reasons = {}
    for t in trades: reasons[t["reason"]] = reasons.get(t["reason"], 0) + 1
    metrics = dict(trades=len(trades), net_pnl=round(sum(pn), 2), net_points=round(sum(t["points"] for t in trades), 2), win_rate=round(len(w) / len(trades) * 100, 1) if trades else 0, avg_win=round(sum(w) / len(w), 2) if w else 0, avg_loss=round(sum(lo) / len(lo), 2) if lo else 0,
                   profit_factor=round(sum(w) / abs(sum(lo)), 2) if lo and sum(lo) else None, max_drawdown=round(dd, 2), expectancy=round(sum(pn) / len(pn), 2) if pn else 0, avg_bars=round(sum(t["bars"] for t in trades) / len(trades), 1) if trades else 0, exit_reasons=reasons,
                   longs=sum(1 for t in trades if t["side"] == "LONG"), shorts=sum(1 for t in trades if t["side"] == "SHORT"))
    plot = [dict(id=m["id"], kind=m["kind"], outputs={o: [None if v is None else round(v, 4) for v in series[m["id"] if o == "value" and len(m["outputs"]) == 1 else f"{m['id']}.{o}"]] for o in m["outputs"] if not (m["type"] == "HASMOOTH" and o in ("cur_bull", "htf_bull"))}, color=m["color"], type=m["type"]) for m in meta if m["show"]]
    return dict(trades=trades, equity=eq, metrics=metrics, indicators=plot, bars=[dict(t=b["t"].isoformat(), o=b["o"], h=b["h"], l=b["l"], c=b["c"], v=b["v"]) for b in bars])

# ---------------- plain English -> spec ----------------
def english_to_spec(text):
    t = " " + re.sub(r"\s+", " ", text.lower().replace("\n", ". ")) + " "; inds, rows, bad, ids = [], {"long_entry": [], "long_exit": [], "short_entry": [], "short_exit": []}, [], {}
    def ind(typ, **p):
        key = (typ, tuple(sorted(p.items())))
        if key in ids: return ids[key]
        nm = f"{typ.lower()}_{p.get('len', len(ids) + 1)}" if typ != "HASMOOTH" else "hasm"
        base = nm; k = 2
        while any(i["id"] == nm for i in inds): nm = f"{base}_{k}"; k += 1
        inds.append(dict(id=nm, type=typ, params=p, color=None, show=True)); ids[key] = nm; return nm
    def cond(txt):
        x = txt.strip()
        m = re.fullmatch(r"(sma|ema|wma|hma)\s*\(?(\d+)\)?\s*(crosses?|crossing)\s*(above|over|below|under)\s*(?:the\s*)?(sma|ema|wma|hma)\s*\(?(\d+)\)?", x)
        if m: return dict(a=ind(m[1].upper(), len=int(m[2])), op="crosses above" if m[4] in ("above", "over") else "crosses below", b=ind(m[5].upper(), len=int(m[6])))
        m = re.fullmatch(r"(?:price|close)\s*(?:is\s*)?(crosses?|crossing)?\s*(above|over|below|under)\s*(?:the\s*)?(sma|ema|wma|hma)\s*\(?(\d+)\)?", x)
        if m: return dict(a="close", op=(("crosses above" if m[2] in ("above", "over") else "crosses below") if m[1] else (">" if m[2] in ("above", "over") else "<")), b=ind(m[3].upper(), len=int(m[4])))
        m = re.fullmatch(r"rsi\s*\(?(\d+)?\)?\s*(?:is\s*)?(above|over|greater than|below|under|less than)\s*(\d+(?:\.\d+)?)", x)
        if m: return dict(a=ind("RSI", len=int(m[1] or 14)), op=">" if m[2] in ("above", "over", "greater than") else "<", b=m[3])
        m = re.fullmatch(r"(?:price|close)\s*(?:is\s*)?(above|over|below|under)\s*vwap", x)
        if m: return dict(a="close", op=">" if m[1] in ("above", "over") else "<", b=ind("VWAP"))
        m = re.fullmatch(r"supertrend\s*(?:turns|flips|is)\s*(bullish|bearish|up|down)", x)
        if m: i_ = ind("SUPERTREND", len=10, mult=3.0); return dict(a=i_ + ".dir", op="turns true" if False else ("crosses above" if m[1] in ("bullish", "up") else "crosses below"), b="0")
        m = re.fullmatch(r"(?:heikin[- ]?ashi smoother|ha smoother|smoothed (?:heikin[- ]?ashi|ha))(?: line| candle)?\s*(?:turns|flips|is)\s*(bullish|bearish)", x)
        if m: i_ = ind("HASMOOTH", **{}); return dict(a=i_ + ".cur_close", op="crosses above" if m[1] == "bullish" else "crosses below", b=i_ + ".cur_open")
        m = re.fullmatch(r"price\s*breaks?\s*(?:above|the)\s*(\d+)[- ]?(?:bar|candle|period)?\s*high", x)
        if m: return dict(a="close", op=">", b=ind("HIGHEST", len=int(m[1])))
        return None
    keys = [("long_entry", r"(?:buy|go long|enter long|long)"), ("long_exit", r"(?:exit long|close long|sell)"), ("short_entry", r"(?:sell short|short|go short|enter short)"), ("short_exit", r"(?:cover|exit short|close short)")]
    marks = []
    for k, pat in keys:
        for mm in re.finditer(r"[\s,;.]" + pat + r"\s+(?:when|if|once|as soon as)\s+", t): marks.append((mm.start(), mm.end(), k))
    marks.sort(); taken = set()
    for i, (s, e, k) in enumerate(marks):
        if (s, e) in taken: continue
        if k == "long_exit" and re.match(r"[\s,;.]sell short", t[s:e]): k = "short_entry"
        end = marks[i + 1][0] if i + 1 < len(marks) else len(t); body = re.split(r"[;.]|\s(?:with|and)\s+(?=stop|target|trail|break|lock|take)|\sstop[- ]?loss|\starget|\strail", t[e:end])[0]; body = re.sub(r"\s+(and|or|then)\s*$", "", body.strip())
        for part in re.split(r"\s+and\s+", body):
            c = cond(part.strip(" ,"))
            if c: rows[k].append(c)
            elif part.strip(): bad.append(part.strip())
    risk = dict(unit="points", eod=True)
    m = re.search(r"stop[- ]?loss(?: of| at)?\s*(\d+(?:\.\d+)?)\s*(points?|pts|%|percent)?", t)
    if m: risk["sl"] = float(m[1]); risk["unit"] = "percent" if (m[2] or "").startswith(("%", "percent")) else "points"
    m = re.search(r"(?:target|take profit)(?: of| at)?\s*(\d+(?:\.\d+)?)\s*(points?|pts|%|percent)?", t)
    if m: risk["target"] = float(m[1]); risk["unit"] = "percent" if (m[2] or "").startswith(("%", "percent")) else risk["unit"]
    m = re.search(r"trail(?:ing)?(?: stop(?:[- ]loss)?| sl)?(?: by| of| at)?\s*(\d+(?:\.\d+)?)", t)
    if m and "profit" not in t[m.start():m.start() + 20]: risk["trail"] = dict(dist=float(m[1]), start=0)
    m = re.search(r"break[- ]?even(?: at| after| when profit(?: reaches)?)\s*(\d+(?:\.\d+)?)", t)
    if m: risk["breakeven"] = dict(at=float(m[1]), offset=0)
    m = re.search(r"(?:when|if|once) profit (?:reaches|hits|is)\s*(?:rs\.?|rupees|inr)?\s*(\d+(?:\.\d+)?)\s*(rupees|rs|points?|pts|%)?[^.;]*?(?:move|trail|shift)\s*(?:the )?(?:stop(?:[- ]loss)?|sl)\s*(?:to)?\s*(?:entry|buy(?:ing)? price|cost)\s*(?:\+|plus)?\s*(\d+(?:\.\d+)?)?", t)
    if m: risk["profit_lock"] = [dict(at=float(m[1]), unit="rupees" if (m[2] or "rupees").startswith(("rup", "rs")) else "percent" if (m[2] or "").startswith("%") else "points", move_to=float(m[3] or 0), move_unit="points", mode="plus")]
    m = re.search(r"(?:stop(?:[- ]loss)?|sl)\s*(?:at|below|on)?\s*(?:the )?(?:low|high)? ?of (?:the )?last (\d+) candles?", t)
    if m: risk["candle_sl"] = dict(n=int(m[1]), buffer=0)
    if not rows["long_entry"] and not rows["short_entry"]: bad.append("no entry rule found (write e.g. 'buy when RSI(14) is above 55 and price is above EMA 21')")
    spec = dict(name="English strategy", symbol="NIFTY:CUR", tf="5m", side="both", qty=75, indicators=inds, risk=risk, **{k: dict(mode="all", conds=v) for k, v in rows.items()})
    return dict(spec=spec, unparsed=bad)

# ---------------- storage ----------------
def _safe(n): return re.sub(r"[^A-Za-z0-9_\- ]+", "", n).strip().replace(" ", "_")[:60] or "strategy"
def save(spec): f = DIR / (_safe(spec.get("name", "strategy")) + ".json"); f.write_text(json.dumps(spec, indent=2), encoding="utf-8"); return f.stem
def load(name): return json.loads((DIR / (_safe(name) + ".json")).read_text(encoding="utf-8"))
def listing(): return sorted(p.stem for p in DIR.glob("*.json"))
def delete(name): (DIR / (_safe(name) + ".json")).unlink(missing_ok=True)

def to_rules(spec, entry_px=None):
    """Spec risk -> Smart-order rules for paper/live execution."""
    R = spec.get("risk", {}); u = R.get("unit", "points"); out = {}
    if R.get("sl"): out["sl"] = dict(unit=u, value=R["sl"])
    if R.get("target"): out["target"] = dict(unit=u, value=R["target"])
    if R.get("trail") and R["trail"].get("dist"): out["trail_sl"] = dict(unit=R["trail"].get("unit", u), value=R["trail"]["dist"])
    if R.get("trail_profit") and R["trail_profit"].get("by"): out["trail_profit"] = dict(unit=R["trail_profit"].get("unit", u), activate=R["trail_profit"].get("start", 0), value=R["trail_profit"]["by"])
    if R.get("breakeven"): out["breakeven"] = dict(unit=R["breakeven"].get("unit", u), at=R["breakeven"]["at"], offset=R["breakeven"].get("offset", 0), offset_unit=R["breakeven"].get("offset_unit", u))
    if R.get("profit_lock"): out["profit_lock"] = R["profit_lock"]
    if R.get("candle_sl"): out["candle_sl"] = dict(R["candle_sl"], tf=spec.get("tf", "5m"), trail=True)
    return out

class StudioRunner:
    """Runs deployed specs on every new closed candle: entry via Smart orders (with the same risk rules), optional AI (CEO) confirmation, reasons saved in the trade log."""
    def __init__(self, market, router, smart, brain):
        self.m, self.router, self.smart, self.brain, self.items, self._last, self._id = market, router, smart, brain, [], None, 0
    def deploy(self, spec, confirm_ai=False):
        self._id += 1; sym = self.m.resolve(spec["symbol"]); d = dict(id=self._id, spec=spec, symbol=sym, confirm_ai=confirm_ai, gid=None, log=[]); self.items.append(d); return dict(id=d["id"], symbol=sym)
    def remove(self, i): self.items = [d for d in self.items if d["id"] != i]
    def state(self): return [dict(id=d["id"], name=d["spec"].get("name"), symbol=d["symbol"], tf=d["spec"].get("tf"), confirm_ai=d["confirm_ai"], in_trade=bool(d["gid"]), log=d["log"][-6:]) for d in self.items]
    def tick(self):
        key = (self.m.vdate, self.m.vidx)
        if key == self._last and not any(d["symbol"] in self.m.ext for d in self.items): return
        self._last = key
        for d in self.items:
            try: self._one(d)
            except Exception as e: d["log"].append(f"error: {str(e)[:100]}")
    def _one(self, d):
        spec = d["spec"]; bars = self.m.candles_tf(d["symbol"], spec.get("tf", "5m"), 700)
        if len(bars) < 40: return
        stamp = bars[-2]["t"]
        if d.get("last_bar") == stamp: return
        d["last_bar"] = stamp; bb = [dict(t=dt.datetime.fromisoformat(b["t"]), o=b["o"], h=b["h"], l=b["l"], c=b["c"], v=b["v"]) for b in bars[:-1]]; series, _ = build_series(bb, spec); n = len(bb)
        G = {k: eval_group(spec.get(k), series, bb) for k in ("long_entry", "long_exit", "short_entry", "short_exit")}; g = next((x for x in self.smart.groups if x["id"] == d["gid"]), None)
        if g and g["status"] != "ACTIVE": d["gid"] = g = None
        if g:
            sg = 1 if g["legs"][0]["side"] == "BUY" else -1
            if G["long_exit" if sg > 0 else "short_exit"][0][n - 1]: self.smart._exit(g, "Strategy exit signal"); d["log"].append(f"{stamp:%H:%M} exit signal"); d["gid"] = None
            return
        for dr, key in ((1, "long_entry"), (-1, "short_entry")):
            if (dr > 0 and spec.get("side") == "short") or (dr < 0 and spec.get("side") == "long") or not G[key][0][n - 1]: continue
            why = f"Strategy '{spec.get('name')}': " + explain(G[key][1], series, bb, n - 1)
            if d["confirm_ai"]:
                ceo = self.brain.ceo(d["symbol"]); ok = (ceo["score"] * dr >= 10) and not ceo["vetoes"]
                why += f" | AI check: CEO score {ceo['score']} ({'agrees' if ok else 'disagrees'})"
                if not ok: d["log"].append(f"{stamp:%H:%M} {key} skipped by AI check (score {ceo['score']})"); continue
            lot = int(spec.get("qty", 1)); r = self.smart.place_group([dict(symbol=d["symbol"], side="BUY" if dr > 0 else "SELL", qty=lot, otype="MKT", reason=why)], to_rules(spec), f"Studio: {spec.get('name')}")
            if r.get("ok"): d["gid"] = r["id"]; d["log"].append(f"{stamp:%H:%M} {key} -> smart order #{r['id']}")
            else: d["log"].append(f"{stamp:%H:%M} {key} not placed")
            break
