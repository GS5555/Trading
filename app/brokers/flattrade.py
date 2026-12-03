"""Flattrade Pi API v2 adapter (LIVE). Written from the Flattrade/Shoonya-style API documentation.
NOT TESTED against the live server yet (needs your whitelisted static IP): test with a tiny order first.
Endpoints may need small tweaks - all URLs are at the top so they are easy to edit."""
import json, hashlib, time, threading, datetime as dt
import requests
from .base import BrokerAdapter
from .. import config

AUTH_PAGE = "https://auth.flattrade.in/?app_key={key}"
TOKEN_URL = "https://authapi.flattrade.in/trade/apitoken"
BASE = "https://piconnect.flattrade.in/PiConnectTP/"
WS_URL = "wss://piconnect.flattrade.in/PiConnectWSTP/"

class FlattradeAdapter(BrokerAdapter):
    name = "Flattrade"
    live = True
    status_note = "Live adapter. Needs API key/secret in .env and a whitelisted static IP."

    def __init__(self, user=None, api_key=None, api_secret=None):
        self.user = user or config.env("FLATTRADE_USER_ID")
        self.key = api_key or config.env("FLATTRADE_API_KEY")
        self.secret = api_secret or config.env("FLATTRADE_API_SECRET")
        self.token, self.token_day = None, None
        self._ws, self._ws_stop, self.ticks = None, False, {}
        self._load_token()

    # ---- auth (daily) ----
    def login_url(self): return AUTH_PAGE.format(key=self.key)
    def _token_file(self): return config.VAULT / "tokens" / "flattrade.json"
    def _load_token(self):
        f = self._token_file()
        if f.exists():
            d = json.loads(f.read_text())
            if d.get("day") == str(dt.date.today()): self.token, self.token_day = d["token"], d["day"]
    def token_valid(self): return bool(self.token) and self.token_day == str(dt.date.today())
    def login(self, request_code=None, **kw):
        """Step 1: open login_url(), sign in with TOTP in the browser, copy the 'code' from the redirect URL.
        Step 2: call login(request_code=code). The token is valid for the day (SEBI: daily re-login)."""
        if not request_code: return dict(ok=False, login_url=self.login_url(), note="Open the URL, log in, paste the code from the redirect.")
        h = hashlib.sha256(f"{self.key}{request_code}{self.secret}".encode()).hexdigest()
        r = requests.post(TOKEN_URL, json=dict(api_key=self.key, request_code=request_code, api_secret=h), timeout=15).json()
        if r.get("stat") == "Ok" or r.get("token"):
            self.token = r["token"]; self.token_day = str(dt.date.today())
            self._token_file().write_text(json.dumps(dict(token=self.token, day=self.token_day)))
            return dict(ok=True)
        return dict(ok=False, error=r)

    def _post(self, ep, data):
        body = "jData=" + json.dumps(data) + "&jKey=" + (self.token or "")
        r = requests.post(BASE + ep, data=body, timeout=10)
        try: return r.json()
        except Exception: return dict(stat="Not_Ok", emsg=r.text[:200])

    @staticmethod
    def split(sym):  # "NSE:RELIANCE-EQ" style or plain symbol
        return ("NSE", sym + "-EQ") if ":" not in sym else tuple(sym.split(":", 1))

    # ---- market data ----
    def quote(self, symbol):
        ex, ts = self.split(symbol); tok = self._post("SearchScrip", dict(uid=self.user, stext=ts, exch=ex)).get("values", [{}])[0].get("token")
        return self._post("GetQuotes", dict(uid=self.user, exch=ex, token=tok))
    def depth(self, symbol): return self.quote(symbol)
    def history(self, symbol, tf="5m", limit=300):
        ex, ts = self.split(symbol); tok = self._post("SearchScrip", dict(uid=self.user, stext=ts, exch=ex)).get("values", [{}])[0].get("token")
        now = int(time.time()); mins = int(tf.rstrip("m")) if tf.endswith("m") else 1
        return self._post("TPSeries", dict(uid=self.user, exch=ex, token=tok, st=now - 86400 * 5, et=now, intrv=str(mins)))

    # ---- orders ----
    def place_order(self, symbol, side, qty, otype="MKT", price=0.0, trigger=0.0, product="I", tag=""):
        ex, ts = self.split(symbol)
        d = dict(uid=self.user, actid=self.user, exch=ex, tsym=ts, qty=str(qty), prc=str(price), prd=product,
                 trantype="B" if side.upper() == "BUY" else "S", prctyp=otype, ret="DAY", remarks=tag)
        if trigger: d["trgprc"] = str(trigger)
        return self._post("PlaceOrder", d)
    def modify_order(self, order_id, **kw): return self._post("ModifyOrder", dict(uid=self.user, norenordno=order_id, **kw))
    def cancel_order(self, order_id): return self._post("CancelOrder", dict(uid=self.user, norenordno=order_id))
    def positions(self): return self._post("PositionBook", dict(uid=self.user, actid=self.user))
    def orders(self): return self._post("OrderBook", dict(uid=self.user))
    def margin(self): return self._post("Limits", dict(uid=self.user, actid=self.user))

    # ---- websocket with heartbeat + auto-reconnect ----
    def start_stream(self, tokens, on_tick=None):
        import websocket
        def run():
            while not self._ws_stop:
                try:
                    def on_open(ws):
                        ws.send(json.dumps(dict(t="c", uid=self.user, actid=self.user, susertoken=self.token, source="API")))
                        ws.send(json.dumps(dict(t="d", k="#".join(tokens))))
                    def on_msg(ws, msg):
                        d = json.loads(msg)
                        if d.get("t") in ("tf", "tk", "df", "dk"):
                            self.ticks[d.get("tk")] = {**self.ticks.get(d.get("tk"), {}), **d}
                            if on_tick: on_tick(d)
                    self._ws = websocket.WebSocketApp(WS_URL, on_open=on_open, on_message=on_msg)
                    threading.Thread(target=self._heartbeat, daemon=True).start()
                    self._ws.run_forever(ping_interval=20)
                except Exception: pass
                time.sleep(3)          # reconnect
        threading.Thread(target=run, daemon=True).start()
    def _heartbeat(self):
        while self._ws and not self._ws_stop:
            try: self._ws.send(json.dumps(dict(t="h")))
            except Exception: return
            time.sleep(25)
    def stop_stream(self): self._ws_stop = True

class TokenScheduler(threading.Thread):
    """Warns before market open if the daily token is missing (SEBI requires a daily fresh login)."""
    daemon = True
    def __init__(self, adapter, on_alert): super().__init__(); self.a, self.on_alert = adapter, on_alert
    def run(self):
        while True:
            n = dt.datetime.now()
            if dt.time(8, 30) <= n.time() <= dt.time(9, 10) and not self.a.token_valid():
                self.on_alert("Flattrade token expired - please log in before 9:15.")
            time.sleep(300)
