"""FastAPI app: JSON API + serves the web UI."""
import os, sys, json, time, subprocess, threading, time, datetime as dt
from pathlib import Path
from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import FileResponse, JSONResponse, HTMLResponse
from pydantic import BaseModel
from typing import Optional, List, Any
from . import config, store, studio as ST2, hasmooth as HSM, credentials as CR, extfeed, analytics as AN, options, feeds, notify, strategy as ST, reports, watchlist as WL, catalog, spreads as SPR, optlib, agents as AG
from .core import Ctx

app = FastAPI(title="Algo Command Center")
ctx: Ctx = None
FRONT = config.ROOT / "frontend"

@app.on_event("startup")
def _start():
    global ctx
    ctx = Ctx()

def M(): return ctx.market
def err(e): raise HTTPException(400, str(e))

# ---------- system ----------
@app.get("/api/status")
def status():
    nxt = feeds.next_high_event(M().now())
    return dict(mode=config.MODE, market_time=str(M().now()), uptime_s=int((dt.datetime.now() - ctx.started).total_seconds()), kill_switch=ctx.router.risk.cfg["kill_switch"], pnl_total=round(sum(a.pnl()["total"] for a in ctx.router.accounts.values() if hasattr(a, "pnl")), 2),
                next_event=nxt, alerts=ctx.alerts[-5:], engine_errors=ctx.errors, speed=M().speed, autopilot=ctx.brain.autopilot["on"])

@app.post("/api/system/stop")
def stop():
    threading.Timer(.7, lambda: os._exit(0)).start(); return dict(ok=True, msg="Stopping...")

@app.post("/api/system/restart")
def restart():
    def go():
        subprocess.Popen([sys.executable, str(config.ROOT / "run.py"), "--wait"], cwd=str(config.ROOT)); os._exit(0)
    threading.Timer(.7, go).start(); return dict(ok=True, msg="Restarting...")

@app.get("/api/overview")
def overview():
    idx = [M().quote(s) for s in ("NIFTY", "BANKNIFTY", "SENSEX")]
    pn = {k: a.pnl() for k, a in ctx.router.accounts.items() if hasattr(a, "pnl")}
    return dict(indices=idx, pnl=pn, movers=sorted([M().quote(s) for s in M().symbols(("EQ",))], key=lambda q: -abs(q["chg_pct"]))[:8],
                filtered=ctx.watch.filtered()[:8], events=feeds.events(M().now())[:6], global_=ctx.brain.us_bot()[:6], risk=ctx.router.risk.cfg)

# ---------- market data ----------
@app.get("/api/symbols")
def symbols(): return [dict(symbol=s, kind=m["kind"], segment=m["segment"], sector=m["sector"], tag=m.get("tag", ""), underlying=m.get("underlying", "")) for s, m in M().inst.items()] + [dict(symbol=a, kind="YF", segment="GLOBAL", sector="Yahoo Finance", tag="", underlying="") for a in extfeed.ALIASES if a not in M().inst]
@app.get("/api/quote/{sym}")
def quote(sym: str):
    try: return M().quote(sym)
    except KeyError: err(f"Unknown symbol {sym}")
@app.get("/api/depth/{sym}")
def depth(sym: str):
    try: return M().depth(sym)
    except KeyError: err(f"Unknown symbol {sym}")
@app.get("/api/candles/{sym}")
def candles(sym: str, tf: str = "5m", limit: int = 300):
    if tf not in M().TF: err("Timeframe must be one of " + ", ".join(M().TF))
    try: return M().candles_tf(sym, tf, limit)
    except KeyError: err(f"Unknown symbol {sym}")
@app.get("/api/spread")
def spread(expr: str, tf: str = "5m", limit: int = 300):
    try: return WL.spread(M(), expr, tf, limit)
    except Exception as e: err(e)
@app.get("/api/optionchain/{sym}")
def optchain(sym: str):
    try: return options.chain(M(), sym)
    except KeyError: err(f"Unknown symbol {sym}")
@app.get("/api/buildup")
def buildup(): return sorted([M().buildup(s) for s in M().symbols(("FUT",)) if M().inst[s].get("tag") == "CUR"], key=lambda r: -abs(r["price_chg_pct"]))
@app.get("/api/data-vault")
def vault():
    return dict(ohlc_files=len(list((config.VAULT / "ohlc_1m").glob("*.csv"))), bhavcopy_days=sorted(p.stem for p in (config.VAULT / "bhavcopy").glob("*.csv")),
                path=str(config.VAULT), bhav_latest=list(M().bhav.get(sorted(M().bhav)[-1], {}).values())[:30] if M().bhav else [])

# ---------- watchlists ----------
@app.get("/api/watchlists")
def wl_all(): return dict(**ctx.watch.all_lists(), columns=ctx.watch.columns, filter=ctx.watch.filter, variables=WL.VARIABLES)
@app.get("/api/watchlist/{name}")
def wl_rows(name: str): return ctx.watch.rows(name)
class WLBody(BaseModel):
    name: str
    symbols: List[str]
@app.post("/api/watchlist")
def wl_save(b: WLBody):
    syms, bad = _prepare_symbols(b.symbols)
    ctx.watch.custom[b.name] = syms; ctx.watch.save()
    return dict(ok=True, count=len(syms), skipped=bad)
@app.delete("/api/watchlist/{name}")
def wl_del(name: str): ctx.watch.delete_custom(name); return dict(ok=True)
class ColsBody(BaseModel):
    columns: List[dict]
@app.post("/api/watchlist-columns")
def wl_cols(b: ColsBody):
    for c in b.columns:
        r = ctx.watch.check_formula(c["formula"])
        if not r["ok"]: err(f"Formula '{c['name']}': {r['error']}")
    ctx.watch.columns = b.columns; ctx.watch.save(); return dict(ok=True)
@app.get("/api/formula-check")
def formula_check(f: str): return ctx.watch.check_formula(f)
class FilterBody(BaseModel):
    threshold: float = 100
    extra: str = ""
    source: str = "Master (all NSE stocks + small caps)"
@app.post("/api/filter")
def set_filter(b: FilterBody):
    if b.extra:
        r = ctx.watch.check_formula(b.extra)
        if not r["ok"]: err(r["error"])
    ctx.watch.filter = b.dict(); ctx.watch.active.clear(); ctx.watch.save(); return dict(ok=True)
@app.get("/api/filtered")
def filtered(): return dict(active=ctx.watch.filtered(), history=list(reversed(ctx.watch.history))[:100], filter=ctx.watch.filter)
@app.get("/api/audit/{sym}")
def audit(sym: str):
    try: return ctx.brain.auditor(sym)
    except KeyError: err("Unknown symbol")

# ---------- agents ----------
@app.get("/api/agents/tree")
def a_tree(): return ctx.brain.tree()
@app.get("/api/agents/scanner")
def a_scan(min_rel: float = 0): return ctx.brain.scanner(min_rel=min_rel, limit=25)
@app.get("/api/agents/ceo/{sym}")
def a_ceo(sym: str, execute: bool = False):
    try: return ctx.brain.ceo(sym, execute=execute)
    except KeyError: err("Unknown symbol")
@app.get("/api/agents/option/{sym}")
def a_opt(sym: str, bias: float = 1): return ctx.brain.strike_selector(sym, bias)
@app.get("/api/agents/global")
def a_global(): return dict(us=ctx.brain.us_bot(), india=ctx.brain.india_bot(), compare=ctx.brain.comparator())
@app.get("/api/agents/feeds")
def a_feeds(): return dict(news=feeds.news(M().now()), tweets=feeds.tweets(M().now()))
@app.get("/api/events")
def a_events(): return dict(events=feeds.events(M().now()), next_high=feeds.next_high_event(M().now()))
@app.get("/api/agents/rules")
def a_rules(): return ctx.brain.rules
class RulesBody(BaseModel):
    min_score: float
    min_agree: int
    risk_per_trade_pct: float
    rr: float
@app.post("/api/agents/rules")
def a_rules_set(b: RulesBody):
    ctx.brain.rules.update(b.dict()); config.save_json("agent_rules.json", ctx.brain.rules); return ctx.brain.rules
class AutoBody(BaseModel):
    on: bool
    max_trades: int = 5
@app.post("/api/agents/autopilot")
def a_auto(b: AutoBody):
    ctx.brain.autopilot.update(on=b.on, max_trades=b.max_trades); return ctx.brain.autopilot
@app.get("/api/agents/autopilot")
def a_auto_get(): return ctx.brain.autopilot
@app.get("/api/journal")
def journal(): return store.query("SELECT * FROM journal ORDER BY id DESC LIMIT 300")
@app.post("/api/journal/review")
def journal_review(): return dict(new_lessons=ctx.brain.review_mistakes())

# ---------- orders / paper trading ----------
class OrderBody(BaseModel):
    symbol: str
    side: str
    qty: int
    otype: str = "MKT"
    price: float = 0
    trigger: float = 0
    account: Optional[str] = None
    product: str = "MIS"
    validity: str = "DAY"
@app.post("/api/order")
def order(b: OrderBody):
    if b.side.upper() not in ("BUY", "SELL") or b.otype not in ("MKT", "LMT", "SL-LMT", "SL-MKT"): err("side must be BUY/SELL and type MKT, LMT, SL-LMT or SL-MKT")
    try: return ctx.router.place(b.symbol, b.side, b.qty, b.otype, b.price, b.trigger, tag="manual", account=b.account, product=b.product, validity=b.validity)
    except KeyError: err("Unknown symbol")
@app.get("/api/positions")
def positions(): return {aid: dict(label=a.cfg["label"], segments=a.cfg["segments"], positions=a.positions(), pnl=a.pnl(), margin=a.margin()) for aid, a in ctx.router.accounts.items() if hasattr(a, "pnl")}
@app.get("/api/orders")
def orders(): return store.query("SELECT * FROM orders ORDER BY id DESC LIMIT 200")
@app.delete("/api/order/{oid}")
def cancel(oid: int):
    for a in list(ctx.router.accounts.values()) + list(ctx.copy.books.values()):
        r = a.cancel_order(oid)
        if r.get("ok"): return r
    err("order not open")
@app.post("/api/exit-all")
def exit_all(): return ctx.router.close_all()
class KillBody(BaseModel):
    on: bool
@app.post("/api/kill-switch")
def kill(b: KillBody):
    ctx.router.risk.update(kill_switch=b.on)
    if b.on: ctx.router.close_all(); ctx.alert("KILL SWITCH activated: positions closed, new orders blocked.")
    return dict(kill_switch=b.on)
@app.get("/api/risk")
def risk_get(): return ctx.router.risk.cfg
class RiskBody(BaseModel):
    max_daily_loss: float
    max_order_value: float
    max_open_positions: int
    max_orders_per_sec: int
@app.post("/api/risk")
def risk_set(b: RiskBody):
    for k in list(ctx.router.risk.cfg):
        if k.startswith("_halted_"): ctx.router.risk.cfg.pop(k)
    return ctx.router.risk.update(**b.dict())

# ---------- brokers & routing ----------
@app.get("/api/brokers")
def brokers():
    from .brokers.stubs import REGISTRY
    return dict(mode=config.MODE, available=REGISTRY, config=ctx.router.cfg, segments=["NSE_EQ", "BSE_EQ", "NSE_FO", "BSE_FO", "MCX", "CDS"],
                static_ip=dict(primary=config.env("STATIC_IP_PRIMARY") or "not set", secondary=config.env("STATIC_IP_SECONDARY") or "not set"),
                notes={k: a.info() if hasattr(a, "info") else {} for k, a in ctx.router.accounts.items()})
class RouteBody(BaseModel):
    config: dict
@app.post("/api/brokers")
def brokers_set(b: RouteBody):
    c = b.config
    if not c.get("accounts"): err("Add at least one account")
    ids = {a["id"] for a in c["accounts"]}
    for seg, chain in c.get("routing", {}).items():
        for a in chain:
            if a not in ids: err(f"Routing for {seg} points to unknown account {a}")
    ctx.router.save(c); return dict(ok=True)
@app.post("/api/flattrade/login")
def ft_login(code: str = ""):
    if config.MODE != "LIVE": return dict(ok=False, note="Demo mode: no broker login needed. Set MODE=LIVE in .env when your static IP is ready.")
    return ctx.router.accounts[next(i for i, a in ctx.router.accounts.items() if a.cfg["broker"] == "flattrade")].login(request_code=code or None)

# ---------- strategies ----------
class EnglishBody(BaseModel):
    text: str
@app.post("/api/strategy/english")
def s_english(b: EnglishBody): return ST.parse_english(b.text)
class PineBody(BaseModel):
    code: str
@app.post("/api/strategy/pine")
def s_pine(b: PineBody): return ST.parse_pine(b.code)
@app.get("/api/strategy/prebuilt")
def s_pre(): return ST.PREBUILT
class BtBody(BaseModel):
    symbol: str
    tf: str = "5m"
    strategy: dict
    qty: int = 1
    stop_pct: Optional[float] = None
    target_pct: Optional[float] = None
    intraday: bool = True
@app.post("/api/strategy/backtest")
def s_bt(b: BtBody):
    try:
        bars = M().candles_tf(b.symbol, b.tf, 5000); r = ST.backtest(bars, b.strategy, b.qty, intraday=b.intraday and b.tf != "1D", stop_pct=b.stop_pct, target_pct=b.target_pct)
    except Exception as e: err(e)
    r["candles"] = bars[-400:]; return r
class DeployBody(BaseModel):
    symbol: str
    tf: str = "5m"
    strategy: dict
    qty: int = 1
    name: str = "My strategy"
@app.post("/api/strategy/deploy")
def s_deploy(b: DeployBody): return ctx.runner.deploy(b.symbol, b.tf, b.strategy, b.qty, b.name)
@app.get("/api/strategy/deployed")
def s_dep(): return ctx.runner.deployed
@app.delete("/api/strategy/deployed/{i}")
def s_undep(i: int): ctx.runner.remove(i); return dict(ok=True)
@app.get("/api/strategy/options")
def s_opts(sym: str = "NIFTY", qty: int = 1):
    ch = options.chain(M(), sym); T = ST.option_strategy("", ch, qty)
    return dict(spot=ch["spot"], expiry=ch["expiry"], strategies={k: dict(legs=v, payoff=options.payoff(v, ch["spot"])) for k, v in T.items()})

# ---------- copy trading ----------
@app.get("/api/copy")
def copy_all(): return dict(users=ctx.copy.users, overview=ctx.copy.overview(), master=[aid for aid, a in ctx.router.accounts.items() if a.cfg.get("role") == "master"])
@app.get("/api/copy/{uid}")
def copy_user(uid: str):
    try: return ctx.copy.user_summary(uid)
    except StopIteration: err("Unknown user")
class CopyUsers(BaseModel):
    users: List[dict]
@app.post("/api/copy")
def copy_save(b: CopyUsers): ctx.copy.save(b.users); return dict(ok=True)

# ---------- reports ----------
@app.get("/api/report/datasets")
def rp_ds(): return {k: dict(title=v[0], fields=v[1]) for k, v in reports.DATASETS.items()}
class RepBody(BaseModel):
    dataset: str
    fields: List[str] = []
    fmt: str = "xlsx"
    title: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
@app.post("/api/report/build")
def rp_build(b: RepBody):
    try: p = reports.build(ctx, b.dataset, b.fields, b.fmt, b.title, b.date_from, b.date_to)
    except Exception as e: err(e)
    return dict(file=p.name, url=f"/api/report/download/{p.name}")
@app.get("/api/report/download/{name}")
def rp_dl(name: str):
    p = config.VAULT / "reports" / Path(name).name
    if not p.exists(): err("file not found")
    return FileResponse(p, filename=p.name)
@app.get("/api/config/export")
def cfg_export(): return JSONResponse(reports.export_config(ctx), headers={"Content-Disposition": "attachment; filename=command_center_config.json"})
@app.post("/api/config/import")
async def cfg_import(file: UploadFile = File(...)):
    try: return dict(imported=reports.import_config(ctx, json.loads((await file.read()).decode("utf-8"))))
    except Exception as e: err(e)

def _prepare_symbols(raw):
    """No limit on symbols. Unknown stock/commodity/currency names are created as simulated instruments in demo mode."""
    import re
    seen, out, bad = set(), [], []
    for x in raw:
        t = (x or "").strip().upper()
        if not t or t in seen: continue
        seen.add(t)
        try: out.append(M().resolve(t, create=True) if extfeed.is_ext_token(t) and ":" not in t.replace("YF:", "") else (t if ":" in t and not t.startswith(("YF:", "FYERS:", "FLAT:")) and M().resolve(t) else M().resolve(t, create=True)))
        except Exception as e: bad.append(t)
    return out, bad

@app.post("/api/watchlist/import")
async def wl_import(name: str = "Imported list", append: bool = False, file: UploadFile = File(...)):
    import re, io
    raw_b = await file.read(); fn = (file.filename or "").lower(); toks = []
    try:
        if fn.endswith((".xlsx", ".xlsm")):
            from openpyxl import load_workbook
            wb = load_workbook(io.BytesIO(raw_b), read_only=True, data_only=True)
            for ws in wb.worksheets:
                for row in ws.iter_rows(values_only=True):
                    for v in row[:3]:
                        if isinstance(v, str): toks += re.split(r"[\s,;|]+", v)
        else: toks = re.split(r"[\s,;|]+", raw_b.decode("utf-8", "ignore"))
    except Exception as e: err(f"Could not read the file: {e}")
    toks = [t for t in toks if t and t.upper() not in ("SYMBOL", "SYMBOLS", "NAME", "TICKER", "INSTRUMENT", "SCRIP")]
    syms, bad = _prepare_symbols(toks)
    cur = ctx.watch.custom.get(name, []) if append else []
    ctx.watch.custom[name] = list(dict.fromkeys(cur + syms)); ctx.watch.save()
    return dict(ok=True, name=name, added=len(syms), skipped=bad[:50], total=len(ctx.watch.custom[name]))

class PasteBody(BaseModel):
    name: str
    text: str
    append: bool = False
@app.post("/api/watchlist/paste")
def wl_paste(b: PasteBody):
    import re
    syms, bad = _prepare_symbols(re.split(r"[\s,;|]+", b.text))
    cur = ctx.watch.custom.get(b.name, []) if b.append else []
    ctx.watch.custom[b.name] = list(dict.fromkeys(cur + syms)); ctx.watch.save()
    return dict(ok=True, added=len(syms), skipped=bad[:50], total=len(ctx.watch.custom[b.name]))

# ---------- instrument master ----------
@app.get("/api/instruments/counts")
def inst_counts(): return dict(counts=catalog.counts(), mode=config.MODE)
@app.get("/api/instruments/search")
def inst_search(q: str = "", segment: Optional[str] = None): return catalog.search(q, segment)
class ImportBody(BaseModel):
    segment: str
    list_name: str
    append: bool = True
@app.post("/api/instruments/import")
def inst_import(b: ImportBody):
    if b.segment not in ("NSE_EQ", "MCX", "CDS"): err("segment must be NSE_EQ, MCX or CDS")
    syms = catalog.listing(b.segment); src = "built-in demo catalog"
    if config.MODE == "LIVE":
        try: syms = catalog.fetch_live_master(b.segment); src = "broker scrip master"
        except Exception as e: err(f"Could not download the scrip master: {e}")
    ok, bad = _prepare_symbols(syms)
    cur = ctx.watch.custom.get(b.list_name, []) if b.append else []
    ctx.watch.custom[b.list_name] = list(dict.fromkeys(cur + ok)); ctx.watch.save()
    return dict(ok=True, imported=len(ok), skipped=len(bad), total=len(ctx.watch.custom[b.list_name]), source=src)

# ---------- depth card, chart helpers ----------
@app.get("/api/depthcard/{sym}")
def depthcard(sym: str):
    try:
        q = M().quote(sym); d = M().depth(sym) if q["kind"] != "OPT" else None; o = M().day_ohlc(sym)
        return dict(quote=q, depth=d, prev=o["prev"], today=o["today"])
    except KeyError: err("Unknown symbol")
@app.get("/api/oiprofile/{sym}")
def oi_profile(sym: str):
    try: return options.oi_profile(M(), sym)
    except KeyError: err("This instrument has no option chain (OI profile not available).")
@app.get("/api/breadth")
def breadth():
    q = [M().quote(s) for s in M().symbols(("EQ",))]
    return dict(advancing=sum(1 for x in q if x["chg_pct"] > 0), declining=sum(1 for x in q if x["chg_pct"] < 0), total=len(q), vix=M().quote("INDIAVIX"),
                gainers=sorted(q, key=lambda x: -x["chg_pct"])[:5], losers=sorted(q, key=lambda x: x["chg_pct"])[:5])

# ---------- derivatives & spread finder ----------
@app.get("/api/derivatives")
def derivs(exch: str = "ALL", expiry: str = "CUR"):
    out = []
    for s, m in M().inst.items():
        if m["kind"] != "FUT" or (exch != "ALL" and m["exch"] != exch): continue
        if expiry != "ALL" and m["tag"] != expiry: continue
        q = M().quote(s); out.append(dict(symbol=s, underlying=m["underlying"], exch=m["exch"], tag=m["tag"], expiry=m["expiry"], ltp=q["ltp"], chg_pct=q["chg_pct"], oi=q["oi"], oi_chg_pct=q["oi_chg_pct"], volume=q["volume"], lot=m["lot"]))
    return out
@app.get("/api/spreads")
def spreads_(exch: str = "ALL", kind: str = "f2_f1", sort: str = "z", rate: float = 7.0):
    if kind not in SPR.KINDS: err("unknown spread kind")
    return dict(**SPR.find(M(), exch, kind, sort, rate), kinds={k: v[0] for k, v in SPR.KINDS.items()}, exchanges=SPR.EXCH)

# ---------- option strategies (Sensibull-style) ----------
@app.get("/api/options/library")
def opt_lib(sym: str = "NIFTY"):
    return dict(views=optlib.VIEWS, items=[dict(name=x[0], view=x[1], desc=x[3], risk=x[4], reward=x[5], legs=len(x[2]), thumb=optlib.thumb(M(), x[0], sym)) for x in optlib.LIB])
@app.get("/api/options/build")
def opt_build(name: str, sym: str = "NIFTY", lots: int = 1, expiry: Optional[str] = None):
    try: return optlib.build(M(), name, sym, lots, expiry)
    except (KeyError, ValueError) as e: err(e)
class AnalyzeBody(BaseModel):
    legs: List[dict]
    underlying: str
    expiry: str
@app.post("/api/options/analyze")
def opt_analyze(b: AnalyzeBody):
    try: return optlib.analyze(M(), b.legs, b.underlying, b.expiry)
    except Exception as e: err(e)
@app.get("/api/options/expiries/{sym}")
def opt_exp(sym: str):
    try: u = options._underlying(M(), sym); return dict(underlying=u, expiries=[str(e) for e in options.expiries(M(), u)])
    except KeyError: err("No options for this symbol")
@app.get("/api/options/chain2/{sym}")
def opt_chain2(sym: str, expiry: Optional[str] = None, n: int = 40):
    try: return options.chain(M(), sym, n, expiry)
    except KeyError: err("No options for this symbol")
@app.get("/api/options/strikes/{sym}")
def opt_strikes(sym: str, expiry: Optional[str] = None):
    c = options.chain(M(), sym, 40, expiry); return dict(spot=c["spot"], atm=c["atm"], step=c["step"], strikes=[r["strike"] for r in c["rows"]], lot=c["lot"], expiry=c["expiry"], underlying=c["underlying"])
@app.get("/api/options/legprice")
def leg_price(u: str, strike: float, typ: str, expiry: str):
    import datetime as _d
    q = options.quote_option(M(), M().resolve(u), strike, typ, _d.date.fromisoformat(expiry)); return dict(q, symbol=options.opt_symbol(M().resolve(u), _d.date.fromisoformat(expiry), strike, typ))

# ---------- agent sections ----------
@app.get("/api/agents/directory")
def ag_dir(): return AG.directory(ctx.brain)
@app.get("/api/agents/section/{key}")
def ag_sec(key: str, symbol: str = "NIFTY"):
    if key not in AG.DEFS and not key.startswith("custom:"): err("unknown agent")
    return AG.section(ctx.brain, key, symbol)

# ---------- advanced orders: smart (SL / trailing / target / profit booking / underlying-based) and GTT ----------
class SmartLeg(BaseModel):
    symbol: str
    side: str
    qty: int
    otype: str = "MKT"
    price: float = 0
class SmartBody(BaseModel):
    legs: List[SmartLeg]
    rules: dict = {}
    label: str = ""
    product: str = "MIS"
@app.post("/api/smart/place")
def smart_place(b: SmartBody):
    try: return ctx.smart.place_group([l.dict() for l in b.legs], b.rules, b.label, product=b.product)
    except KeyError as e: err(f"Unknown symbol {e}")
class AttachBody(BaseModel):
    symbols: List[str]
    rules: dict
    label: str = ""
@app.post("/api/smart/attach")
def smart_attach(b: AttachBody): return ctx.smart.attach(b.symbols, b.rules, b.label)
class LevelBody(BaseModel):
    sl: Optional[float] = None
    tp: Optional[float] = None
@app.put("/api/smart/{gid}/levels")
def smart_levels(gid: int, b: LevelBody):
    try: r = ctx.smart.set_levels(gid, b.sl, b.tp)
    except ValueError as e: err(e)
    if r is None: err("not active")
    return r
@app.get("/api/smart")
def smart_list(): return ctx.smart.state()
@app.delete("/api/smart/{gid}")
def smart_cancel(gid: int, close: bool = False):
    if not ctx.smart.cancel(gid, close): err("not active")
    return dict(ok=True)
class GttBody(BaseModel):
    kind: str = "single"
    symbol: str
    side: str
    qty: int
    product: str = "NRML"
    trigger_on: str = "instrument"
    underlying: Optional[str] = None
    legs: List[dict]
    days: int = 365
@app.post("/api/gtt")
def gtt_add(b: GttBody):
    try: return ctx.smart.add_gtt(b.dict())
    except (KeyError, ValueError) as e: err(e)
@app.get("/api/gtt")
def gtt_list(): return list(reversed(ctx.smart.gtts))
@app.delete("/api/gtt/{gid}")
def gtt_del(gid: int):
    if not ctx.smart.cancel_gtt(gid): err("not active")
    return dict(ok=True)
class ModBody(BaseModel):
    price: Optional[float] = None
    trigger: Optional[float] = None
    qty: Optional[int] = None
@app.put("/api/order/{oid}")
def order_modify(oid: int, b: ModBody):
    for a in list(ctx.router.accounts.values()):
        if hasattr(a, "modify_order"):
            r = a.modify_order(oid, **{k: v for k, v in b.dict().items() if v is not None})
            if r.get("ok"): return r
    err("order not open")

# ---------- exports ----------
class TableBody(BaseModel):
    title: str = "table"
    headers: List[str]
    rows: List[List[Any]]
    fmt: str = "xlsx"
@app.post("/api/export/table")
def export_table(b: TableBody):
    try: p = reports.export_table(b.title, b.headers, b.rows, b.fmt)
    except Exception as e: err(e)
    return dict(file=p.name, url=f"/api/export/download/{p.name}")
@app.get("/api/export/download/{name}")
def export_dl(name: str):
    p = config.VAULT / "exports" / Path(name).name
    if not p.exists(): err("file not found")
    return FileResponse(p, filename=p.name)
class OhlcBody(BaseModel):
    symbols: List[str]
    tf: str = "5m"
    fmt: str = "xlsx"
    days: Optional[int] = None
@app.post("/api/export/ohlc")
def export_ohlc(b: OhlcBody):
    if b.tf not in M().TF: err("bad timeframe")
    try: p = reports.export_ohlc(ctx, b.symbols, b.tf, b.fmt, b.days)
    except Exception as e: err(e)
    return dict(file=p.name, url=f"/api/export/download/{p.name}")

# ---------- Module 1: EIA crude inventory ----------
@app.get("/api/eia")
def eia_get(): return ctx.eia.snapshot()
@app.post("/api/eia/sync")
def eia_sync(job: str = "all"):
    jobs = ["eia", "tankertrackers", "kayrros"] if job == "all" else [job]
    return dict(results={j: ctx.eia.sync(j, manual=True) for j in jobs})

# ---------- Module 4: X monitor, notifications, trade log ----------
@app.get("/api/x")
def x_get(): return ctx.xmon.snapshot()
class XHandles(BaseModel):
    handles: List[dict]
@app.post("/api/x/handles")
def x_handles(b: XHandles): return dict(handles=ctx.xmon.save(b.handles))
class XText(BaseModel):
    text: str
@app.post("/api/x/analyze")
def x_analyze(b: XText):
    from . import xmonitor; return xmonitor.analyze(b.text)
@app.post("/api/x/poll")
def x_poll(): ctx.xmon.poll(); return ctx.xmon.snapshot()
@app.get("/api/notify")
def notify_get(): return notify.masked()
class NotifyBody(BaseModel):
    config: dict
@app.post("/api/notify")
def notify_set(b: NotifyBody): return notify.save(b.config)
@app.post("/api/notify/test")
def notify_test(channel: str):
    if channel not in notify.SEND: err("unknown channel")
    t = notify.send(f"Test message from Algo Command Center ({'DEMO' if config.MODE != 'LIVE' else 'LIVE'}) at {store.now()}", only=channel); t.join(timeout=25)
    r = store.query("SELECT * FROM notifications WHERE channel=? ORDER BY id DESC LIMIT 1", (channel,)); return r[0] if r else dict(status="UNKNOWN")
@app.get("/api/notify/log")
def notify_log(): return store.query("SELECT * FROM notifications ORDER BY id DESC LIMIT 100")
@app.get("/api/tradelog")
def tradelog(limit: int = 300): return store.query("SELECT * FROM trade_log ORDER BY id DESC LIMIT ?", (limit,))
@app.get("/api/stockbot/{sym}")
def stockbot(sym: str):
    try: return ctx.brain.stock_insight(sym)
    except KeyError: err("Unknown symbol")

# ---------- agent folders ----------
@app.get("/api/agentkit/agents")
def kit_agents(): return ctx.brain.kit.all()
@app.get("/api/agentkit/skills")
def kit_skills():
    from . import agentkit; return {k: v[1] for k, v in agentkit.SKILLS.items()}
class AgentBody(BaseModel):
    id: Optional[str] = None
    name: str
    tier: int = 3
    mode: str = "skills"
    role: str = ""
    goal: str = ""
    backstory: str = ""
    tasks: List[str] = []
    skills: List[str] = []
    enabled: bool = True
    schedule_seconds: int = 60
    focus_symbols: List[str] = []
    weight: float = 0
    dep: int = 3
    code: Optional[str] = None
@app.post("/api/agentkit/agent")
def kit_save(b: AgentBody): return ctx.brain.kit.save(b.dict())
@app.delete("/api/agentkit/agent/{aid}")
def kit_del(aid: str):
    if not ctx.brain.kit.delete(aid): err("Built-in agents cannot be deleted (switch them off instead)")
    return dict(ok=True)
@app.get("/api/agents/guide")
def agents_guide():
    f = config.ROOT / "AGENTS_GUIDE.md"; return dict(text=f.read_text(encoding="utf-8") if f.exists() else "Guide not found.")

# ---------- Analytics & Probabilities ----------
# ---------- credentials (saved on this PC; daily tokens reused) ----------
def _adapter(b):
    from .brokers.flattrade import FlattradeAdapter
    from .brokers.fyers import FyersAdapter
    if b == "flattrade": return FlattradeAdapter()
    if b == "fyers": return FyersAdapter()
    err("unknown broker")
@app.get("/api/credentials")
def cred_get(): return dict(flattrade=CR.masked("flattrade"), fyers=CR.masked("fyers"), mode=config.MODE, static_ip=dict(primary=config.env("STATIC_IP_PRIMARY") or "", secondary=config.env("STATIC_IP_SECONDARY") or ""))
class CredBody(BaseModel):
    values: dict
@app.post("/api/credentials/{broker}")
def cred_save(broker: str, b: CredBody):
    if broker not in CR.FIELDS: err("unknown broker")
    CR.save(broker, b.values); return CR.masked(broker)
@app.get("/api/credentials/{broker}/login-url")
def cred_url(broker: str):
    a = _adapter(broker)
    try: return dict(url=a.login_url())
    except Exception as e: err("Save the app id / api key first: " + str(e))
class CodeBody(BaseModel):
    code: str = ""
@app.post("/api/credentials/{broker}/login")
def cred_login(broker: str, b: CodeBody):
    a = _adapter(broker)
    try: r = a.login(auth_code=b.code or None) if broker == "fyers" else a.login(request_code=b.code or None)
    except Exception as e: err(f"Login failed: {e}")
    return dict(r, masked=CR.masked(broker))
@app.post("/api/credentials/{broker}/test")
def cred_test(broker: str):
    a = _adapter(broker)
    try:
        if broker == "fyers": return dict(ok=True, result=a.test())
        return dict(ok=True, result=a.margin())
    except Exception as e: return dict(ok=False, error=str(e)[:300])
# ---------- external data (Yahoo Finance, Fyers, Flattrade) ----------
@app.get("/api/yahoo/search")
def yahoo_search(q: str):
    try: return extfeed.yahoo_search(q)
    except Exception as e: err("Yahoo Finance search failed (offline?): " + str(e)[:120])
@app.get("/api/ext/status")
def ext_status(): return [dict(symbol=k, provider=v["ext"]["provider"], spec=v["ext"]["spec"], error=v["ext"].get("error", ""), age=round(time.time() - v["ext"]["last"]) if v["ext"].get("last") else None, note=v["ext"].get("note", "")) for k, v in ((k, M().inst[k]) for k in M().ext)]
class ExtBody(BaseModel):
    token: str
@app.post("/api/ext/add")
def ext_add(b: ExtBody):
    try: k = M().resolve(b.token, create=True)
    except Exception as e: err(f"Could not load {b.token}: {str(e)[:160]}")
    return M().quote(k)

# ---------- Strategy Studio ----------
@app.get("/api/studio/meta")
def studio_meta(): return dict(types={k: dict(params=v[0], outputs=v[1], kind=v[2]) for k, v in ST2.TYPES.items()}, ops=ST2.OPS, price=ST2.PRICE, ma_types=HSM.MA_TYPES, hasm=HSM.DEFAULTS)
class EnTxt(BaseModel):
    text: str
@app.post("/api/studio/english")
def studio_english(b: EnTxt): return ST2.english_to_spec(b.text)
def _bars(spec, limit=2500):
    sym = M().resolve(spec["symbol"], create=True)
    raw = M().candles_tf(sym, spec.get("tf", "5m"), int(spec.get("bars", limit)))
    import datetime as _d
    bars = [dict(t=_d.datetime.fromisoformat(b["t"]), o=b["o"], h=b["h"], l=b["l"], c=b["c"], v=b["v"]) for b in raw]
    daily = [dict(t=_d.datetime.fromisoformat(b["t"]), o=b["o"], h=b["h"], l=b["l"], c=b["c"]) for b in M().candles_tf(sym, "1D", 500)] if sym in M().ext else None
    return bars, daily
class SpecBody(BaseModel):
    spec: dict
@app.post("/api/studio/backtest")
def studio_backtest(b: SpecBody):
    try: bars, daily = _bars(b.spec); r = ST2.backtest(bars, b.spec, daily)
    except (KeyError, ValueError, RuntimeError) as e: err(str(e))
    return r
@app.get("/api/studio/list")
def studio_list(): return ST2.listing()
@app.get("/api/studio/load/{name}")
def studio_load(name: str):
    try: return ST2.load(name)
    except Exception: err("strategy not found")
@app.post("/api/studio/save")
def studio_save(b: SpecBody): return dict(name=ST2.save(b.spec))
@app.delete("/api/studio/{name}")
def studio_delete(name: str): ST2.delete(name); return dict(ok=True)
class DeployBody2(BaseModel):
    spec: dict
    confirm_ai: bool = False
@app.post("/api/studio/deploy")
def studio_deploy(b: DeployBody2):
    try: return ctx.studio.deploy(b.spec, b.confirm_ai)
    except KeyError: err("Unknown symbol")
@app.get("/api/studio/deployed")
def studio_deployed(): return ctx.studio.state()
@app.delete("/api/studio/deployed/{i}")
def studio_undeploy(i: int): ctx.studio.remove(i); return dict(ok=True)
@app.get("/api/indicator/hasmooth")
def ind_hasmooth(symbol: str, tf: str = "5m", params: str = "{}"):
    try: bars, daily = _bars(dict(symbol=symbol, tf=tf, bars=2500)); P = json.loads(params or "{}"); r = HSM.compute(bars, P, daily)
    except Exception as e: err(str(e))
    rr = lambda a: [None if v is None else round(v, 4) for v in a]
    return {k: (rr(v) if "bull" not in k else v) for k, v in r.items()} | dict(t=[b["t"].isoformat() for b in bars])
@app.get("/api/docs/{name}")
def docs(name: str):
    f = config.ROOT / (name + ".md")
    if name not in ("AGENTS_GUIDE", "ALGO_TRADING_GUIDE", "PROJECT_STATE") or not f.exists(): err("not found")
    return dict(text=f.read_text(encoding="utf-8"))
@app.get("/api/agents/diagram")
def ag_diagram(): return AG.diagram(ctx.brain)

@app.get("/api/analytics2")
def analytics2(source: str = "sim", symbols: str = "NIFTY:CUR", side: str = "BOTH", unit: str = "points", targets: str = "20,50,100,200", min_n: int = 20, thr: float = 65, metric: str = "win", hold_hours: float = 6.25):
    try: tg = tuple(float(x) if unit == "percent" else int(float(x)) for x in targets.split(",") if x.strip()); tg = tuple(int(t) if float(t).is_integer() else t for t in tg)
    except Exception: err("Targets must be numbers like 20,50,100,200")
    if not tg: err("Add at least one target")
    syms = [x.strip() for x in symbols.split(",") if x.strip()]
    d = AN.dataset(M(), source, syms, side.upper(), int(hold_hours * 60))
    r = AN.analyze(d, tg, unit, min_n, thr / 100, metric)
    r["source"] = source; r["symbols"] = syms; r["logged_trades"] = int(len(AN.logged())); r["generated"] = str(M().now()); return r
@app.get("/api/analytics2/tags/{sym}")
def analytics2_tags(sym: str):
    try: return AN.tag_at(M(), sym)
    except KeyError: err("Unknown symbol")
class RuleBody(BaseModel):
    condition: str
    target: float
    stop: float
    side: str = "LONG"
    unit: str = "points"
    symbol: str = "NIFTY:CUR"
@app.post("/api/analytics2/strategy")
def analytics2_strategy(b: RuleBody):
    px = M().quote(b.symbol)["ltp"]; tp = b.target if b.unit == "percent" else b.target / px * 100; sl = b.stop if b.unit == "percent" else b.stop / px * 100
    e = AN.to_expr(b.condition); st = dict(name=f"Rule: {b.condition} TP {b.target}", long_entry="", long_exit="", short_entry="", short_exit="", stop_pct=round(sl, 3), target_pct=round(tp, 3), vars={})
    if b.side.upper() == "SHORT": st["short_entry"] = e
    else: st["long_entry"] = e
    return dict(strategy=st, tf="60m", symbol=b.symbol)

@app.get("/api/analytics")
def analytics():
    rows = store.query("SELECT * FROM trades WHERE account NOT LIKE 'CHILD%' ORDER BY id")
    daily, sym = {}, {}
    for r in rows:
        daily[r["ts"][:10]] = daily.get(r["ts"][:10], 0) + r["pnl"]; sym[r["symbol"]] = sym.get(r["symbol"], 0) + r["pnl"]
    w = [r["pnl"] for r in rows if r["pnl"] > 0]; l = [r["pnl"] for r in rows if r["pnl"] <= 0]
    return dict(daily=[dict(date=k, pnl=round(v, 2)) for k, v in sorted(daily.items())], by_symbol=sorted([dict(symbol=k, pnl=round(v, 2)) for k, v in sym.items()], key=lambda x: -x["pnl"]),
                trades=len(rows), wins=len(w), win_rate=round(len(w) / len(rows) * 100, 1) if rows else 0, total=round(sum(r["pnl"] for r in rows), 2),
                best=max([r["pnl"] for r in rows], default=0), worst=min([r["pnl"] for r in rows], default=0), profit_factor=round(sum(w) / abs(sum(l)), 2) if l and sum(l) else None)

@app.get("/api/orderbook/{sym}")
def orderbook(sym: str):
    try: return ctx.brain.orderbook(sym)
    except KeyError: err("Unknown symbol")

# ---------- UI ----------
@app.get("/")
def index(): return FileResponse(FRONT / "index.html")
