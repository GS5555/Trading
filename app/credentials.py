"""Broker credentials saved on this PC (data_vault/credentials.json) so you enter them once. Daily tokens are reused for the whole day, across restarts and page refreshes.
Values are base64-obfuscated, NOT encrypted: protect the data_vault folder (keep it private, do not share backups that contain it)."""
import base64, json, datetime as dt, threading
from . import config

FILE = config.VAULT / "credentials.json"
SECRET = {"flattrade": ["api_secret", "totp_secret", "access_token"], "fyers": ["secret_id", "pin", "access_token", "refresh_token"], "xapi": ["bearer_token"]}
FIELDS = {"flattrade": ["user_id", "api_key", "api_secret", "totp_secret", "access_token"], "fyers": ["app_id", "secret_id", "redirect_uri", "pin", "access_token", "refresh_token"]}
_lock = threading.RLock()

def today(): return str(dt.datetime.now().date())
def _enc(v): return "b64:" + base64.b64encode(str(v).encode()).decode() if v else ""
def _dec(v): return base64.b64decode(v[4:]).decode() if isinstance(v, str) and v.startswith("b64:") else (v or "")

def _all():
    try: return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception: return {}

def get(broker):
    """Plain values for use by adapters (secrets decoded)."""
    d = _all().get(broker, {}); sec = SECRET.get(broker, [])
    return {k: (_dec(v) if k in sec else v) for k, v in d.items()}

def save(broker, new):
    """Merge new values. A value of '********' means 'keep what is stored'."""
    with _lock:
        a = _all(); cur = a.get(broker, {}); sec = SECRET.get(broker, [])
        for k, v in new.items():
            if k not in FIELDS.get(broker, []): continue
            if v == "********": continue
            cur[k] = _enc(v) if k in sec else (v or "")
        a[broker] = cur; FILE.write_text(json.dumps(a, indent=2), encoding="utf-8")
        try: FILE.chmod(0o600)
        except Exception: pass

def save_token(broker, token, extra=None):
    with _lock:
        a = _all(); cur = a.get(broker, {}); cur["access_token"] = _enc(token); cur["token_day"] = today()
        for k, v in (extra or {}).items(): cur[k] = _enc(v) if k in SECRET.get(broker, []) else v
        a[broker] = cur; FILE.write_text(json.dumps(a, indent=2), encoding="utf-8")

def token(broker):
    """Today's saved token, or None (then the adapter tries a refresh / asks for a new login)."""
    c = get(broker); return c.get("access_token") if c.get("token_day") == today() and c.get("access_token") else None

def masked(broker):
    c = get(broker); out = {k: c.get(k, "") for k in FIELDS[broker]}
    for k in SECRET.get(broker, []):
        if out.get(k): out[k] = "********"
    out["token_today"] = bool(token(broker)); out["token_day"] = c.get("token_day", ""); out["configured"] = all(c.get(k) for k in (["user_id", "api_key", "api_secret"] if broker == "flattrade" else ["app_id", "secret_id", "redirect_uri"]))
    return out
