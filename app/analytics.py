"""Analytics & Probabilities (Pandas).
1) tag_at(): when a trade is logged, rebuild 1-hour bars from the 1-minute history up to that exact (market) timestamp and tag SMA 9, SMA 20 and RSI 14 (Wilder).
2) Datasets: your closed trades (tagged at entry, with max favourable / adverse excursion) and an optional historical simulation (an entry at every completed 1H bar, long and short).
3) analyze(): profit-target hit-rate matrix by indicator condition, RSI win/loss split, SMA x RSI heatmap, and recommended algo rules with stop-loss and a stability check.
Statistics are in-sample; small samples are flagged. Not a promise of future results."""
import math, datetime as dt
import numpy as np, pandas as pd
from . import store

TF = "1H"
def _sym(market, token):
    sym = market.resolve(token); m = market.inst[sym]
    return (m["underlying"] if m["kind"] == "OPT" else sym), (m["kind"] == "OPT")

def df1m(market, token, upto=None):
    sym, via = _sym(market, token)
    with market.lock: rows = [(c[0], c[1], c[2], c[3], c[4], c[5]) for c in market.candles[sym]]
    d = pd.DataFrame(rows, columns=["t", "o", "h", "l", "c", "v"])
    if upto is not None: d = d[d["t"] <= pd.Timestamp(upto)]
    d["i"] = np.arange(len(d)); return sym, via, d.reset_index(drop=True)

def hourly(d):
    """1-minute -> 1-hour bars anchored at 09:15 (same buckets as the chart engine)."""
    x = d.copy(); x["day"] = x["t"].dt.date; x["b"] = (x["t"].dt.hour * 60 + x["t"].dt.minute - 555) // 60
    return x.groupby(["day", "b"], sort=True).agg(t=("t", "first"), o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"), v=("v", "sum"), n=("c", "size"), last_i=("i", "last")).reset_index(drop=True)

def rsi_wilder(close, n=14):
    c = np.asarray(close, float); out = np.full(len(c), np.nan)
    if len(c) <= n: return out
    ch = np.diff(c); up, dn = np.clip(ch, 0, None), np.clip(-ch, 0, None); au, ad = up[:n].mean(), dn[:n].mean()
    out[n] = 100 if ad == 0 else 100 - 100 / (1 + au / ad)
    for i in range(n, len(ch)):
        au = (au * (n - 1) + up[i]) / n; ad = (ad * (n - 1) + dn[i]) / n; out[i + 1] = 100 if ad == 0 else 100 - 100 / (1 + au / ad)
    return out

def indicators(h):
    h = h.copy(); h["sma9"] = h["c"].rolling(9).mean(); h["sma20"] = h["c"].rolling(20).mean(); h["rsi14"] = rsi_wilder(h["c"].values, 14); return h

def tag_at(market, token, vt=None):
    """Tag for a trade logged now: SMA9 / SMA20 / RSI14 on the 1H timeframe as of the market timestamp (no look-ahead: the forming hour uses data up to vt)."""
    vt = vt or market.now()
    try:
        sym, via, d = df1m(market, token, vt)
        if d.empty: raise ValueError("no history")
        h = indicators(hourly(d)); last = h.iloc[-1]; f = lambda v: None if pd.isna(v) else round(float(v), 2)
        return dict(vt=str(pd.Timestamp(vt)), tf=TF, close=f(last["c"]), sma9=f(last["sma9"]), sma20=f(last["sma20"]), rsi14=f(last["rsi14"]), bars=int(len(h)), source=sym + (" (via underlying)" if via else ""))
    except Exception as e:
        return dict(vt=str(vt), tf=TF, close=None, sma9=None, sma20=None, rsi14=None, bars=0, source=str(token), error=str(e)[:80])

def excursion(market, token, direction, entry, vt0, vt1):
    """Max favourable / adverse excursion in points between entry and exit (1-minute candles)."""
    try:
        sym, via, d = df1m(market, token); w = d[(d["t"] >= pd.Timestamp(vt0)) & (d["t"] <= pd.Timestamp(vt1))]
        if w.empty: return 0.0, 0.0
        hi, lo = float(w["h"].max()), float(w["l"].min())
        mfe, mae = (hi - entry, entry - lo) if direction > 0 else (entry - lo, hi - entry); return max(0.0, round(mfe, 2)), max(0.0, round(mae, 2))
    except Exception: return 0.0, 0.0

# ---------------- datasets ----------------
def logged(days=None):
    r = store.query("SELECT id, ts, symbol, side, entry, exit, pnl, entry_vt, exit_vt, tag_close, tag_sma9, tag_sma20, tag_rsi14, mfe, mae FROM trades WHERE account NOT LIKE 'CHILD%' AND tag_sma9 IS NOT NULL AND tag_rsi14 IS NOT NULL ORDER BY id")
    d = pd.DataFrame(r)
    if d.empty: return pd.DataFrame(columns=COLS)
    d["dir"] = np.where(d["side"] == "LONG", 1, -1); d["pnl_pts"] = (d["exit"] - d["entry"]) * d["dir"]
    return pd.DataFrame(dict(src="logged", id="L" + d["id"].astype(str), symbol=d["symbol"], side=d["side"], entry_t=pd.to_datetime(d["entry_vt"]), entry=d["entry"], sma9=d["tag_sma9"], sma20=d["tag_sma20"], rsi14=d["tag_rsi14"],
                             mfe=d["mfe"].fillna(0), mae=d["mae"].fillna(0), pnl_pts=d["pnl_pts"], win=d["pnl"] > 0))
COLS = ["src", "id", "symbol", "side", "entry_t", "entry", "sma9", "sma20", "rsi14", "mfe", "mae", "pnl_pts", "win"]

def simulate(market, symbols, hold_min=375, sides=("LONG", "SHORT")):
    """Historical simulation: an entry at the close of every completed 1H bar; forward window = hold_min minutes of 1-minute data."""
    out = []
    for token in symbols:
        try: sym, via, d = df1m(market, token)
        except Exception: continue
        if len(d) < 400: continue
        h = indicators(hourly(d)).iloc[:-1]; H, Lw, C = d["h"].values, d["l"].values, d["c"].values
        for _, b in h.iterrows():
            if pd.isna(b["sma20"]) or pd.isna(b["rsi14"]) or b["n"] < 55: continue
            s = int(b["last_i"]) + 1; e = min(len(d), s + hold_min)
            if e - s < hold_min * .6: continue
            ent = float(b["c"]); hi, lo, fin = H[s:e].max(), Lw[s:e].min(), C[e - 1]
            for side in sides:
                dr = 1 if side == "LONG" else -1; mfe, mae = (hi - ent, ent - lo) if dr > 0 else (ent - lo, hi - ent); pts = (fin - ent) * dr
                out.append(dict(src="sim", id=f"S{sym}{b['t']:%m%d%H}{side[0]}", symbol=sym, side=side, entry_t=b["t"] + pd.Timedelta(minutes=59), entry=ent, sma9=b["sma9"], sma20=b["sma20"], rsi14=b["rsi14"], mfe=max(0, mfe), mae=max(0, mae), pnl_pts=pts, win=pts > 0))
    return pd.DataFrame(out, columns=COLS) if out else pd.DataFrame(columns=COLS)

# ---------------- statistics ----------------
def wilson(k, n, z=1.96):
    if n == 0: return 0.0
    p = k / n; den = 1 + z * z / n; c = p + z * z / (2 * n); w = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)); return max(0.0, (c - w) / den)

def conds(d):
    a9, a20, st, r50 = d["entry"] > d["sma9"], d["entry"] > d["sma20"], d["sma9"] > d["sma20"], d["rsi14"] > 50
    return {"Price > 9 SMA": a9, "Price < 9 SMA": ~a9, "Price > 20 SMA": a20, "Price < 20 SMA": ~a20, "9 SMA > 20 SMA": st, "9 SMA < 20 SMA": ~st, "Price > both SMAs": a9 & a20, "Price < both SMAs": ~a9 & ~a20,
            "RSI > 50": r50, "RSI < 50": ~r50, "RSI > 70": d["rsi14"] > 70, "RSI < 30": d["rsi14"] < 30, "Price > 9 SMA & RSI > 50": a9 & r50, "Price > 20 SMA & RSI > 50": a20 & r50,
            "Price < 9 SMA & RSI < 50": ~a9 & ~r50, "Price < 20 SMA & RSI < 50": ~a20 & ~r50, "Bull stack (P>9>20) & RSI > 50": a9 & st & r50, "Bear stack (P<9<20) & RSI < 50": ~a9 & ~st & ~r50}
CORE = ["Price > 9 SMA", "Price < 9 SMA", "Price > 20 SMA", "Price < 20 SMA", "9 SMA > 20 SMA", "9 SMA < 20 SMA", "RSI > 50", "RSI < 50"]
EXPR = {"Price > 9 SMA": "close > sma(close,9)", "Price < 9 SMA": "close < sma(close,9)", "Price > 20 SMA": "close > sma(close,20)", "Price < 20 SMA": "close < sma(close,20)", "9 SMA > 20 SMA": "sma(close,9) > sma(close,20)",
        "9 SMA < 20 SMA": "sma(close,9) < sma(close,20)", "RSI > 50": "rsi(close,14) > 50", "RSI < 50": "rsi(close,14) < 50", "RSI > 70": "rsi(close,14) > 70", "RSI < 30": "rsi(close,14) < 30"}
def to_expr(cond):
    """Condition name -> strategy-DSL expression (every comparison parenthesised, because & binds tighter than >)."""
    P = lambda *xs: " & ".join(f"({x})" for x in xs)
    if cond == "Price > both SMAs": return P(EXPR["Price > 9 SMA"], EXPR["Price > 20 SMA"])
    if cond == "Price < both SMAs": return P(EXPR["Price < 9 SMA"], EXPR["Price < 20 SMA"])
    if cond.startswith("Bull stack"): return P(EXPR["Price > 9 SMA"], EXPR["9 SMA > 20 SMA"], EXPR["RSI > 50"])
    if cond.startswith("Bear stack"): return P(EXPR["Price < 9 SMA"], EXPR["9 SMA < 20 SMA"], EXPR["RSI < 50"])
    return P(*[EXPR[a.strip()] for a in cond.split("&")])

def analyze(d, targets=(20, 50, 100, 200), unit="points", min_n=20, thr=.65, metric="win"):
    d = d.copy().dropna(subset=["sma9", "sma20", "rsi14", "entry"]).reset_index(drop=True); n_all = len(d)
    if n_all == 0: return dict(n=0, matrix=[], bar=dict(labels=[], series=[]), pie=[], heatmap=dict(rows=[], cols=[], cells=[]), top_combos=[], rules=[], notes=["No tagged trades yet."])
    scale = d["entry"] / 100 if unit == "percent" else 1.0; d["mfe_u"] = d["mfe"] / scale; d["mae_u"] = d["mae"] / scale; d["pnl_u"] = d["pnl_pts"] / scale
    for t in targets: d[f"hit_{t}"] = d["mfe_u"] >= t
    d["win"] = d["win"].astype(bool); allc = dict(conds(d)); allc = {"All trades": pd.Series(True, index=d.index), **allc}
    long = pd.concat([d.loc[m].assign(condition=k) for k, m in allc.items() if m.any()], ignore_index=True)            # one row per (trade, condition)
    agg = {"n": ("id", "size"), "win_rate": ("win", "mean"), "avg_mfe": ("mfe_u", "mean"), "avg_mae": ("mae_u", "mean"), **{f"hit_{t}": (f"hit_{t}", "mean") for t in targets}, **{f"k_{t}": (f"hit_{t}", "sum") for t in targets}}
    g = long.groupby("condition", sort=False).agg(**agg).reset_index()
    matrix = []
    for _, r in g.iterrows():
        matrix.append(dict(condition=r["condition"], n=int(r["n"]), win_rate=round(r["win_rate"] * 100, 1), avg_mfe=round(r["avg_mfe"], 2), avg_mae=round(r["avg_mae"], 2),
                           hits={str(t): dict(rate=round(r[f"hit_{t}"] * 100, 1), k=int(r[f"k_{t}"]), lb=round(wilson(int(r[f"k_{t}"]), int(r["n"])) * 100, 1)) for t in targets}, low_sample=bool(r["n"] < min_n)))
    base = matrix[0]
    bar = dict(labels=["All trades"] + [c for c in CORE if any(m["condition"] == c for m in matrix)], series=[])
    byc = {m["condition"]: m for m in matrix}
    for t in targets: bar["series"].append(dict(name=f"+{t}" + (" %" if unit == "percent" else " pts"), values=[byc[c]["hits"][str(t)]["rate"] for c in bar["labels"]], ns=[byc[c]["n"] for c in bar["labels"]], ks=[byc[c]["hits"][str(t)]["k"] for c in bar["labels"]]))
    # RSI win / loss split
    rs = d.assign(rsi_side=np.where(d["rsi14"] > 50, "RSI > 50", "RSI < 50")).groupby("rsi_side").agg(n=("id", "size"), wins=("win", "sum")).reset_index()
    pie = [dict(name=r["rsi_side"], wins=int(r["wins"]), losses=int(r["n"] - r["wins"]), n=int(r["n"]), win_rate=round(r["wins"] / r["n"] * 100, 1)) for _, r in rs.iterrows()]
    for nm in ("RSI > 50", "RSI < 50"):
        if not any(p["name"] == nm for p in pie): pie.append(dict(name=nm, wins=0, losses=0, n=0, win_rate=0))
    pie.sort(key=lambda p: p["name"], reverse=True)
    # heatmap: SMA state x RSI zone
    a9, a20, st = d["entry"] > d["sma9"], d["entry"] > d["sma20"], d["sma9"] > d["sma20"]
    d["sma_state"] = np.where(a9, "P>9", "P<9") + " · " + np.where(a20, "P>20", "P<20") + " · " + np.where(st, "9>20", "9<20"); d["rsi_zone"] = pd.cut(d["rsi14"], [-1, 30, 50, 70, 101], labels=["<30", "30-50", "50-70", ">70"]).astype(str)
    mcol = "win" if metric == "win" else f"hit_{metric.split(':')[1]}"; hm = d.groupby(["sma_state", "rsi_zone"]).agg(n=("id", "size"), rate=(mcol, "mean")).reset_index()
    rows = sorted(d["sma_state"].unique(), key=lambda s: (-(s.count("P>")), s)); cols = ["<30", "30-50", "50-70", ">70"]; lk = {(r["sma_state"], r["rsi_zone"]): r for _, r in hm.iterrows()}
    cells = [[dict(rate=round(lk[(r, c)]["rate"] * 100, 1), n=int(lk[(r, c)]["n"])) if (r, c) in lk else dict(rate=None, n=0) for c in cols] for r in rows]
    top = hm[hm["n"] >= min_n].sort_values(["rate", "n"], ascending=False).head(6)
    top_combos = [dict(sma_state=r["sma_state"], rsi_zone=r["rsi_zone"], rate=round(r["rate"] * 100, 1), n=int(r["n"])) for _, r in top.iterrows()]
    # recommended rules
    d = d.sort_values("entry_t").reset_index(drop=True); cut = int(len(d) * .6); rules = []
    for cname, m in allc.items():
        if cname == "All trades": continue
        sub = d[m.reindex(d.index, fill_value=False)] if False else d.loc[conds(d)[cname]]
        if len(sub) < min_n: continue
        best = None
        for t in targets:
            k = int(sub[f"hit_{t}"].sum()); rate = k / len(sub)
            if rate < thr: continue
            winners = sub[sub[f"hit_{t}"]]; q = 5 if unit == "points" else .1; ev, stop = -1e9, None
            for qq in (.5, .6, .7, .8, .9):            # try several stop distances, keep the one with the best conservative expectancy
                sc = float(np.ceil(winners["mae_u"].quantile(qq) / q) * q) or q
                win = (sub["mfe_u"] >= t) & (sub["mae_u"] < sc); loss = sub["mae_u"] >= sc; e_ = float(np.where(win, t, np.where(loss, -sc, sub["pnl_u"])).mean())
                if e_ > ev: ev, stop = e_, sc
            if ev <= 0: continue
            early, late = sub[sub.index < cut], sub[sub.index >= cut]
            r1 = early[f"hit_{t}"].mean() if len(early) >= 5 else None; r2 = late[f"hit_{t}"].mean() if len(late) >= 5 else None; stable = (r1 is not None and r2 is not None and abs(r1 - r2) <= .15)
            cand = dict(condition=cname, target=t, hit_rate=round(rate * 100, 1), k=k, n=len(sub), lb=round(wilson(k, len(sub)) * 100, 1), stop=round(stop, 2), expectancy=round(ev, 2), baseline=base["hits"][str(t)]["rate"],
                        stable=bool(stable), first_part=None if r1 is None else round(r1 * 100, 1), last_part=None if r2 is None else round(r2 * 100, 1))
            if best is None or ev > best["expectancy"]: best = cand
        if best: rules.append(best)
    rules.sort(key=lambda r: (-r["expectancy"], -r["lb"]))
    u = "%" if unit == "percent" else " points"
    for r in rules[:6]:
        r["text"] = (f"Set Take Profit to {r['target']}{u} when entering with {r['condition']}, because the hit rate is {r['hit_rate']}% ({r['k']} of {r['n']}; 95% lower bound {r['lb']}%, all trades {r['baseline']}%). "
                     f"Suggested stop-loss {r['stop']}{u}; conservative expectancy {r['expectancy']:+}{u} per trade. " + ("Hit rate was stable across the earlier and later parts of the data." if r["stable"] else "Caution: hit rate changed a lot between earlier and later data, so it may be unreliable.") + (" Note: the stop is wider than the target (reward:risk below 1), so the win rate must stay high." if r["stop"] > r["target"] else ""))
        r["strategy_expr"] = to_expr(r["condition"])
    notes = []
    if n_all < 50: notes.append(f"Only {n_all} tagged trades: statistics are weak. Add more trades or use the historical simulation source.")
    if not rules: notes.append(f"No rule reached a {int(thr * 100)}% hit rate with at least {min_n} trades and positive expectancy. Lower the threshold or use a smaller target.")
    notes.append("In-sample statistics on limited demo history; test any rule out-of-sample (backtest, then paper trade).")
    return dict(n=n_all, unit=unit, targets=list(targets), matrix=matrix, bar=bar, pie=pie, heatmap=dict(rows=rows, cols=cols, cells=cells, metric=metric), top_combos=top_combos, rules=rules[:6], notes=notes, baseline=base)

def dataset(market, source="sim", symbols=None, side="BOTH", hold_min=375):
    parts = []
    if source in ("logged", "both"): parts.append(logged())
    if source in ("sim", "both"):
        sides = ("LONG", "SHORT") if side == "BOTH" else (side,); parts.append(simulate(market, symbols or ["NIFTY"], hold_min, sides))
    parts = [p for p in parts if not p.empty]; d = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=COLS)
    if not d.empty:
        if symbols and source == "logged": d = d[d["symbol"].isin([market.resolve(s) for s in symbols])]
        if side != "BOTH": d = d[d["side"] == side]
    return d.reset_index(drop=True)
