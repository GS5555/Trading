"""Broker adapter contract. Every broker (Flattrade, ICICI Direct, FYERS, Dhan, Zerodha...) implements this."""
from abc import ABC, abstractmethod

class BrokerAdapter(ABC):
    name = "base"
    live = False
    segments = ["NSE_EQ", "BSE_EQ", "NSE_FO", "MCX", "CDS"]
    status_note = ""

    @abstractmethod
    def login(self, **kw): ...
    @abstractmethod
    def quote(self, symbol): ...
    @abstractmethod
    def depth(self, symbol): ...
    @abstractmethod
    def history(self, symbol, tf="5m", limit=300): ...
    @abstractmethod
    def place_order(self, symbol, side, qty, otype="MKT", price=0.0, trigger=0.0, product="MIS", tag="", validity="DAY"): ...
    @abstractmethod
    def modify_order(self, order_id, **kw): ...
    @abstractmethod
    def cancel_order(self, order_id): ...
    @abstractmethod
    def positions(self): ...
    @abstractmethod
    def orders(self): ...
    @abstractmethod
    def margin(self): ...

    def exit_position(self, symbol):
        for p in self.positions():
            if p["symbol"] == symbol and p["qty"] != 0:
                return self.place_order(symbol, "SELL" if p["qty"] > 0 else "BUY", abs(p["qty"]), "MKT", tag="exit")
        return dict(status="NO_POSITION")

    def info(self):
        return dict(name=self.name, live=self.live, segments=self.segments, note=self.status_note)
