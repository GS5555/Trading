"""Custom report builder: pick datasets + fields -> Excel (primary), TXT, PDF. Also config import/export."""
import io, json, datetime as dt
from . import store, config

DATASETS = {
    "trades": ("Closed trades", ["ts", "account", "symbol", "side", "qty", "entry", "exit", "pnl", "strategy"]),
    "orders": ("Order book", ["ts", "account", "symbol", "side", "qty", "otype", "price", "status", "fill_price", "tag", "broker"]),
    "journal": ("Mistake journal", ["ts", "bot", "what_happened", "why", "fix"]),
    "decisions": ("CEO decisions", ["ts", "symbol", "decision", "detail"]),
    "watchlist": ("Watchlist snapshot", ["symbol", "sector", "ltp", "chg_pct", "volume", "buy_qty", "sell_qty", "imbalance_pct", "dir", "vol_rel", "y_deliv_pct"]),
    "trigger_history": ("Dropped-signal history", ["date", "time", "symbol", "dir", "trigger_value", "trigger_price", "dropped_at", "drop_price", "best_move_pct", "move_at_drop_pct", "move_now_pct"]),
    "copy_users": ("Copy-trading P&L & commission", ["id", "name", "multiplier", "commission_pct", "realized", "unrealized", "total", "commission_earned"]),
    "tradelog": ("Trade log with AI reasoning", ["ts", "account", "broker", "symbol", "side", "qty", "otype", "price", "status", "fill_price", "entry_price", "exit_price", "pnl", "source", "reasoning", "note"]),
    "positions": ("Open positions (all accounts)", ["account", "symbol", "qty", "avg", "ltp", "pnl"]),
    "gtt": ("GTT orders", ["id", "kind", "symbol", "side", "qty", "trigger_on", "status", "created", "expires"]),
    "smart": ("Smart orders (SL / trailing / targets)", ["id", "label", "status", "created", "pnl", "rules", "log"]),
    "spreads": ("Spread opportunities (Future 2 - Future 1)", ["underlying", "exch", "leg_a", "leg_b", "price_a", "price_b", "spread", "annualised", "z", "percentile", "verdict", "idea"]),
}

def fetch(ctx, dataset, date_from=None, date_to=None):
    if dataset == "trades": rows = store.query("SELECT * FROM trades ORDER BY id DESC LIMIT 5000")
    elif dataset == "orders": rows = store.query("SELECT * FROM orders ORDER BY id DESC LIMIT 5000")
    elif dataset == "journal": rows = store.query("SELECT * FROM journal ORDER BY id DESC LIMIT 2000")
    elif dataset == "decisions": rows = store.query("SELECT * FROM decisions ORDER BY id DESC LIMIT 2000")
    elif dataset == "watchlist": rows = ctx.watch.rows("Master (all NSE stocks + small caps)")
    elif dataset == "trigger_history": rows = list(reversed(ctx.watch.history))
    elif dataset == "copy_users": rows = ctx.copy.overview()
    elif dataset == "tradelog": rows = store.query("SELECT * FROM trade_log ORDER BY id DESC LIMIT 5000")
    elif dataset == "positions": rows = [dict(account=aid, **p) for aid, a in ctx.router.accounts.items() if hasattr(a, "pnl") for p in a.positions()]
    elif dataset == "gtt": rows = ctx.smart.gtts
    elif dataset == "smart": rows = ctx.smart.state()
    elif dataset == "spreads":
        from . import spreads; rows = spreads.find(ctx.market, "ALL", "f2_f1")["rows"]
    else: raise KeyError(dataset)
    if date_from or date_to:
        def d(r): return str(r.get("ts") or r.get("date") or "")[:10]
        rows = [r for r in rows if (not date_from or d(r) >= date_from) and (not date_to or d(r) <= date_to)]
    return rows

def write_table(path, title, headers, data, fmt):
    fmt = fmt.lower()
    if fmt == "xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        wb = Workbook(); ws = wb.active; ws.title = (title or "Data")[:30].replace("/", "-").replace(":", "-")
        ws.append(headers)
        for c in ws[1]: c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="1F3A5F")
        for r in data: ws.append([_cell(v) for v in r])
        for i, f in enumerate(headers, 1): ws.column_dimensions[ws.cell(1, i).column_letter].width = min(40, max(12, len(str(f)) + 4))
        ws.freeze_panes = "A2"; wb.save(path)
    elif fmt == "csv":
        import csv
        with open(path, "w", newline="", encoding="utf-8") as f: w = csv.writer(f); w.writerow(headers); w.writerows([[_cell(v) for v in r] for r in data])
    elif fmt == "txt":
        data = [[_cell(v) for v in r] for r in data]
        w = [max([len(str(h))] + [len(str(r[i])) for r in data[:300]]) for i, h in enumerate(headers)]
        lines = [title or "", f"Generated {dt.datetime.now():%Y-%m-%d %H:%M}", "", "  ".join(str(h).ljust(w[i]) for i, h in enumerate(headers)), "  ".join("-" * x for x in w)]
        lines += ["  ".join(str("" if v is None else v).ljust(w[i]) for i, v in enumerate(r)) for r in data]
        path.write_text("\n".join(lines), encoding="utf-8")
    elif fmt == "pdf":
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib import colors
        doc = SimpleDocTemplate(str(path), pagesize=landscape(A4), leftMargin=24, rightMargin=24, topMargin=24, bottomMargin=24)
        st = getSampleStyleSheet(); small = st["BodyText"].clone("s"); small.fontSize = 6.5; small.leading = 8
        tbl = [[Paragraph(f"<b>{h}</b>", small) for h in headers]] + [[Paragraph(str("" if v is None else _cell(v))[:90].replace("<", "&lt;"), small) for v in r] for r in data[:600]]
        t = Table(tbl, repeatRows=1); t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F3A5F")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("GRID", (0, 0), (-1, -1), .25, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        doc.build([Paragraph(title or "Report", st["Title"]), Paragraph(f"Generated {dt.datetime.now():%Y-%m-%d %H:%M} - {len(data)} rows", st["BodyText"]), Spacer(1, 8), t])
    else: raise ValueError("format must be xlsx, csv, txt or pdf")
    return path

def _cell(v):
    if isinstance(v, (dict, list)): return json.dumps(v)
    return v

def export_table(title, headers, rows, fmt="xlsx"):
    import re
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", title or "table")[:40]
    path = config.VAULT / "exports" / f"{safe}_{dt.datetime.now():%Y%m%d_%H%M%S}.{fmt}"
    return write_table(path, title, headers, rows, fmt)

def export_ohlc(ctx, symbols, tf="5m", fmt="xlsx", days=None):
    """OHLC export for learning/analysis. xlsx = one sheet per symbol; csv = one file (zip if several)."""
    import re, zipfile
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S"); heads = ["datetime", "open", "high", "low", "close", "volume", "open_interest"]
    sets = {}
    for s in symbols:
        sym = ctx.market.resolve(s, create=True); c = ctx.market.candles_tf(sym, tf, 100000)
        if days: cut = sorted({x["t"][:10] for x in c})[-int(days):]; c = [x for x in c if x["t"][:10] in cut]
        sets[sym] = [[x["t"].replace("T", " "), x["o"], x["h"], x["l"], x["c"], x["v"], x["oi"]] for x in c]
    if fmt == "xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        wb = Workbook(); wb.remove(wb.active)
        for sym, rows in sets.items():
            ws = wb.create_sheet(re.sub(r"[\\/*?:\[\]]", "_", sym)[:31]); ws.append(heads)
            for c in ws[1]: c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="1F3A5F")
            for r in rows: ws.append(r)
            ws.freeze_panes = "A2"
            for i in range(1, 8): ws.column_dimensions[ws.cell(1, i).column_letter].width = 18
        path = config.VAULT / "exports" / (f"ohlc_{tf}_{stamp}.xlsx" if len(sets) > 1 else f"{next(iter(sets))}_{tf}_{stamp}.xlsx"); wb.save(path); return path
    if fmt == "csv":
        import csv
        files = []
        for sym, rows in sets.items():
            f = config.VAULT / "exports" / f"{re.sub(r'[^A-Za-z0-9_-]', '_', sym)}_{tf}_{stamp}.csv"
            with open(f, "w", newline="") as fh: w = csv.writer(fh); w.writerow(heads); w.writerows(rows)
            files.append(f)
        if len(files) == 1: return files[0]
        z = config.VAULT / "exports" / f"ohlc_{tf}_{stamp}.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in files: zf.write(f, f.name)
        return z
    raise ValueError("OHLC export supports xlsx or csv")

def build(ctx, dataset, fields, fmt="xlsx", title=None, date_from=None, date_to=None):
    rows = fetch(ctx, dataset, date_from, date_to)
    fields = [f for f in fields if f in DATASETS[dataset][1]] or DATASETS[dataset][1]
    title = title or DATASETS[dataset][0]
    data = [[r.get(f) for f in fields] for r in rows]
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    return write_table(config.VAULT / "reports" / f"{dataset}_{stamp}.{fmt}", title, fields, data, fmt)

def export_config(ctx):
    return dict(watchlists=dict(custom=ctx.watch.custom, columns=ctx.watch.columns, filter=ctx.watch.filter), routing=ctx.router.cfg, risk=ctx.router.risk.cfg,
                copy_users=ctx.copy.users, agent_rules=ctx.brain.rules, exported=str(dt.datetime.now()))

def import_config(ctx, cfg):
    done = []
    if "watchlists" in cfg:
        w = cfg["watchlists"]; ctx.watch.custom = w.get("custom", ctx.watch.custom); ctx.watch.columns = w.get("columns", ctx.watch.columns); ctx.watch.filter = w.get("filter", ctx.watch.filter); ctx.watch.save(); done.append("watchlists")
    if "routing" in cfg: ctx.router.save(cfg["routing"]); done.append("broker routing")
    if "risk" in cfg: ctx.router.risk.update(**cfg["risk"]); done.append("risk limits")
    if "copy_users" in cfg: ctx.copy.save(cfg["copy_users"]); done.append("copy-trading users")
    if "agent_rules" in cfg: ctx.brain.rules = cfg["agent_rules"]; config.save_json("agent_rules.json", cfg["agent_rules"]); done.append("agent rules")
    return done
