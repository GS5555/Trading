"""Fyers API v3 adapter (LIVE). Written from the Fyers API v3 documentation; NOT tested against the real server (needs your app, login and, for orders, a whitelisted static IP).
Flow: 1) open login_url() and sign in, 2) copy the auth_code from the redirect URL, 3) login(auth_code=...). The access token is saved for the day; a refresh token + PIN (if saved) renews it
automatically for the following days, so you are not asked again."""
import hashlib, datetime as dt, requests
from urllib.parse import quote
from .base import BrokerAdapter
from .. import credentials, extfeed

API = "https://api-t1.fyers.in/api/v3"
PRODUCT = {"MIS": "INTRADAY", "NRML": "MARGIN", "CNC": "CNC"}
TYPE = {"LMT": 1, "MKT": 2, "SL-MKT": 3, "SL-LMT": 4}
INDEX = {"NIFTY": "NSE:NIFTY50-INDEX", "BANKNIFTY": "NSE:NIFTYBANK-INDEX", "SENSEX": "BSE:SENSEX-INDEX"}

def fy_symbol(sym):
    """Our symbol -> Fyers symbol (best effort: equities, indices, futures)."""
    if ":" in sym: return sym
    if sym in INDEX: return INDEX[sym]
    if sym.endswith("FUT"): return ("MCX:" if any(sym.startswith(x) for x in ("CRUDE", "GOLD", "SILVER", "NATURALGAS", "COPPER")) else "NSE:") + sym
    return f"NSE:{sym}-EQ"

class FyersAdapter(BrokerAdapter):
    name = "Fyers"
    live = True
    status_note = "Live adapter (API v3). Needs app id, secret id, redirect URL and a daily login; orders need a whitelisted static IP."

    def __init__(self):
        self.c = credentials.get("fyers")
    def cfg(self): self.c = credentials.get("fyers"); return self.c
    def _hash(self): c = self.cfg(); return hashlib.sha256(f"{c['app_id']}:{c['secret_id']}".encode()).hexdigest()
    def login_url(self):
        c = self.cfg(); return f"{API}/generate-authcode?client_id={c['app_id']}&redirect_uri={quote(c['redirect_uri'], safe='')}&response_type=code&state=algo"
    def token(self):
        t = credentials.token("fyers")
        if t: return t
        c = self.cfg()
        if c.get("refresh_token") and c.get("pin"):                    # renew without a new login
            r = requests.post(API + "/validate-refresh-token", json=dict(grant_type="refresh_token", appIdHash=self._hash(), refresh_token=c["refresh_token"], pin=c["pin"]), timeout=15).json()
            if r.get("access_token"): credentials.save_token("fyers", r["access_token"]); return r["access_token"]
        return None
    def login(self, auth_code=None, **kw):
        if not auth_code:
            t = self.token()
            return dict(ok=True, note="token already valid today") if t else dict(ok=False, login_url=self.login_url(), note="Open the URL, log in, then paste the auth_code from the redirect address.")
        r = requests.post(API + "/validate-authcode", json=dict(grant_type="authorization_code", appIdHash=self._hash(), code=auth_code), timeout=15).json()
        if r.get("access_token"):
            credentials.save_token("fyers", r["access_token"], {"refresh_token": r["refresh_token"]} if r.get("refresh_token") else None); return dict(ok=True)
        return dict(ok=False, error=r)
    def _h(self):
        t = self.token()
        if not t: raise RuntimeError("Fyers login needed today.")
        return {"Authorization": f"{self.cfg()['app_id']}:{t}", "Content-Type": "application/json"}
    def test(self): return requests.get(API + "/profile", headers=self._h(), timeout=15).json()

    def quote(self, symbol): return extfeed.fyers_quote(fy_symbol(symbol))
    def depth(self, symbol): return requests.get("https://api-t1.fyers.in/data/depth", params=dict(symbol=fy_symbol(symbol), ohlcv_flag=1), headers=self._h(), timeout=10).json()
    def history(self, symbol, tf="5m", limit=300): return extfeed.fyers_history(fy_symbol(symbol), {"1m": "1", "3m": "3", "5m": "5", "15m": "15", "30m": "30", "60m": "60", "1D": "D"}[tf], 5)
    def place_order(self, symbol, side, qty, otype="MKT", price=0.0, trigger=0.0, product="MIS", tag="", validity="DAY"):
        body = dict(symbol=fy_symbol(symbol), qty=int(qty), type=TYPE.get(otype, 2), side=1 if side.upper() == "BUY" else -1, productType=PRODUCT.get(product, "INTRADAY"), limitPrice=float(price or 0), stopPrice=float(trigger or 0),
                    validity="IOC" if validity == "IOC" else "DAY", disclosedQty=0, offlineOrder=False, stopLoss=0, takeProfit=0, orderTag=(tag or "algo")[:20].replace("#", "").replace("-", ""))
        return requests.post(API + "/orders/sync", json=body, headers=self._h(), timeout=15).json()
    def modify_order(self, order_id, **kw): return requests.patch(API + "/orders/sync", json=dict(id=order_id, **{{"price": "limitPrice", "trigger": "stopPrice", "qty": "qty"}.get(k, k): v for k, v in kw.items()}), headers=self._h(), timeout=15).json()
    def cancel_order(self, order_id): return requests.delete(API + "/orders/sync", json=dict(id=order_id), headers=self._h(), timeout=15).json()
    def positions(self): return requests.get(API + "/positions", headers=self._h(), timeout=15).json()
    def orders(self): return requests.get(API + "/orders", headers=self._h(), timeout=15).json()
    def margin(self): return requests.get(API + "/funds", headers=self._h(), timeout=15).json()
