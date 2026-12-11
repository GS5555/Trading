"""Module 4: alerts via Telegram, Email and WhatsApp (Twilio). Secrets stay in data_vault/notify.json on your PC.
Written from the public APIs; untested here (needs your tokens and internet). Failures are logged, never crash trading."""
import json, smtplib, threading, datetime as dt
from email.message import EmailMessage
from . import config, store

DEFAULT = dict(
    rules=dict(only_agent_trades=True, include_failed=True),
    telegram=dict(enabled=False, token="", chat_id=""),
    email=dict(enabled=False, smtp_host="smtp.gmail.com", smtp_port=587, user="", password="", to=""),
    whatsapp=dict(enabled=False, account_sid="", auth_token="", from_number="whatsapp:+14155238886", to_number="whatsapp:+91"),
)
SECRET = {"telegram": ["token"], "email": ["password"], "whatsapp": ["auth_token"]}

def load():
    c = config.load_json("notify.json", {}); out = json.loads(json.dumps(DEFAULT))
    for k, v in c.items():
        if k in out and isinstance(v, dict): out[k].update(v)
    return out

def masked():
    c = load()
    for ch, keys in SECRET.items():
        for k in keys: c[ch][k] = "********" if c[ch].get(k) else ""
    return c

def save(new):
    cur = load()
    for ch, v in new.items():
        if ch not in cur: continue
        for k, val in v.items():
            if k in SECRET.get(ch, []) and val == "********": continue       # keep the stored secret
            cur[ch][k] = val
    config.save_json("notify.json", cur); return masked()

def _log(ch, ok, msg, err=""): store.execute("INSERT INTO notifications(ts,channel,status,message,error) VALUES(?,?,?,?,?)", (store.now(), ch, "SENT" if ok else "FAILED", msg[:400], err[:300]))

def _telegram(c, msg):
    import requests
    r = requests.post(f"https://api.telegram.org/bot{c['token']}/sendMessage", json=dict(chat_id=c["chat_id"], text=msg), timeout=15); r.raise_for_status()

def _email(c, msg):
    m = EmailMessage(); m["Subject"] = msg.split("\n")[0][:90]; m["From"] = c["user"]; m["To"] = c["to"]; m.set_content(msg)
    with smtplib.SMTP(c["smtp_host"], int(c["smtp_port"]), timeout=20) as s: s.starttls(); s.login(c["user"], c["password"]); s.send_message(m)

def _whatsapp(c, msg):
    import requests
    r = requests.post(f"https://api.twilio.com/2010-04-01/Accounts/{c['account_sid']}/Messages.json", data=dict(From=c["from_number"], To=c["to_number"], Body=msg), auth=(c["account_sid"], c["auth_token"]), timeout=15); r.raise_for_status()

SEND = dict(telegram=_telegram, email=_email, whatsapp=_whatsapp)

def send(msg, only=None):
    """Send to every enabled channel (or one). Runs in a background thread; returns immediately."""
    cfg = load()
    def run():
        for ch, fn in SEND.items():
            if only and ch != only: continue
            if not cfg[ch].get("enabled") and not only: continue
            try: fn(cfg[ch], msg); _log(ch, True, msg)
            except Exception as e: _log(ch, False, msg, f"{type(e).__name__}: {e}")
    t = threading.Thread(target=run, daemon=True); t.start(); return t

def trade_attempt(rec):
    """rec: dict from the trade log (status, symbol, side, qty, price, source, reasoning ...)."""
    cfg = load(); r = cfg["rules"]
    if r.get("only_agent_trades") and rec["source"] in ("Manual order",): return
    failed = rec["status"] not in ("COMPLETE", "OPEN")
    if failed and not r.get("include_failed"): return
    mode = "[DEMO] " if config.MODE != "LIVE" else ""
    msg = f"{mode}{'TRADE FAILED' if failed else 'TRADE'}: {rec['side']} {rec['qty']} {rec['symbol']} @ {rec.get('fill_price') or rec.get('price')}\nStatus: {rec['status']} ({rec['source']})\nWhy: {(rec.get('reasoning') or '')[:300]}"
    send(msg)
