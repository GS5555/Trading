"""SQLite storage: journal, orders, trades, agent decisions."""
import sqlite3, threading, json, datetime as dt
from .config import VAULT

_lock = threading.RLock()
_conn = sqlite3.connect(str(VAULT / "command_center.db"), check_same_thread=False)
_conn.row_factory = sqlite3.Row
_conn.executescript("""
CREATE TABLE IF NOT EXISTS journal(id INTEGER PRIMARY KEY, ts TEXT, bot TEXT, what_happened TEXT, why TEXT, fix TEXT);
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, ts TEXT, account TEXT, symbol TEXT, side TEXT, qty INTEGER,
  price REAL, otype TEXT, status TEXT, fill_price REAL, tag TEXT, broker TEXT);
CREATE TABLE IF NOT EXISTS trades(id INTEGER PRIMARY KEY, ts TEXT, account TEXT, symbol TEXT, side TEXT, qty INTEGER,
  entry REAL, exit REAL, pnl REAL, strategy TEXT);
CREATE TABLE IF NOT EXISTS trade_log(id INTEGER PRIMARY KEY, ts TEXT, order_id INTEGER, account TEXT, broker TEXT, symbol TEXT, side TEXT, qty INTEGER, otype TEXT,
  price REAL, status TEXT, fill_price REAL, entry_price REAL, exit_price REAL, pnl REAL, source TEXT, reasoning TEXT, note TEXT, decision_id INTEGER);
CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY, ts TEXT, channel TEXT, status TEXT, message TEXT, error TEXT);
CREATE TABLE IF NOT EXISTS decisions(id INTEGER PRIMARY KEY, ts TEXT, symbol TEXT, decision TEXT, detail TEXT);
""")
for tbl, col in (("trade_log", "vt TEXT"), ("trade_log", "tag_close REAL"), ("trade_log", "tag_sma9 REAL"), ("trade_log", "tag_sma20 REAL"), ("trade_log", "tag_rsi14 REAL"), ("trade_log", "tag_tf TEXT"),
                 ("trades", "entry_vt TEXT"), ("trades", "exit_vt TEXT"), ("trades", "tag_close REAL"), ("trades", "tag_sma9 REAL"), ("trades", "tag_sma20 REAL"), ("trades", "tag_rsi14 REAL"), ("trades", "mfe REAL"), ("trades", "mae REAL")):
    try: _conn.execute(f"ALTER TABLE {tbl} ADD COLUMN {col}")
    except Exception: pass
for col in ("product", "validity"):
    try: _conn.execute(f"ALTER TABLE orders ADD COLUMN {col} TEXT")
    except Exception: pass
_conn.commit()

def now():
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def execute(sql, args=()):
    with _lock:
        cur = _conn.execute(sql, args); _conn.commit(); return cur.lastrowid

def query(sql, args=()):
    with _lock:
        return [dict(r) for r in _conn.execute(sql, args).fetchall()]

def add_journal(bot, what, why, fix):
    return execute("INSERT INTO journal(ts,bot,what_happened,why,fix) VALUES(?,?,?,?,?)", (now(), bot, what, why, fix))

def add_decision(symbol, decision, detail):
    return execute("INSERT INTO decisions(ts,symbol,decision,detail) VALUES(?,?,?,?)", (now(), symbol, decision, json.dumps(detail, default=str)))

_ctr = [0]

def next_order_id():
    with _lock:
        if not _ctr[0]:
            _ctr[0] = _conn.execute("SELECT COALESCE(MAX(id),100000) FROM orders").fetchone()[0]
        _ctr[0] += 1
        return _ctr[0]

CLOSES = {}
