"""Settings loaded from .env (no extra library needed)."""
import os, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VAULT = ROOT / "data_vault"
for _d in ("ohlc_1m", "bhavcopy", "reports", "exports", "backups", "tokens"):
    (VAULT / _d).mkdir(parents=True, exist_ok=True)

def _load_env():
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            line = line.split("#", 1)[0].strip()
            if "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
_load_env()

def env(k, d=""):
    return os.environ.get(k, d)

MODE = env("MODE", "DEMO").upper()
PORT = int(env("PORT", "8000"))
DEMO_SPEED = max(1, int(env("DEMO_SPEED", "6")))
RISK_DEFAULTS = dict(
    max_daily_loss=float(env("MAX_DAILY_LOSS", "25000")),
    max_order_value=float(env("MAX_ORDER_VALUE", "1500000")),
    max_open_positions=int(env("MAX_OPEN_POSITIONS", "10")),
    max_orders_per_sec=int(env("MAX_ORDERS_PER_SEC", "8")),
    kill_switch=False,
)

def load_json(name, default):
    f = VAULT / name
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            return default
    return default

def save_json(name, obj):
    (VAULT / name).write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")
