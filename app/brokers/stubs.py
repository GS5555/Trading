"""Adapter slots for brokers coming after Flattrade (V1.1). They register in the UI so routing can be configured now."""
from .base import BrokerAdapter

class _Slot(BrokerAdapter):
    live = True
    status_note = "Adapter slot reserved. Live code arrives in V1.1; in DEMO mode this account runs on the paper engine."
    def _na(self, *a, **k): raise NotImplementedError(f"{self.name} live adapter is not built yet (V1.1). Use DEMO mode or Flattrade.")
    login = quote = depth = history = place_order = modify_order = cancel_order = positions = orders = margin = _na

class IciciDirect(_Slot): name = "ICICI Direct (Breeze)"
class Fyers(_Slot): name = "FYERS"
class Dhan(_Slot): name = "Dhan"
class Zerodha(_Slot): name = "Zerodha (Kite Connect)"

REGISTRY = {"flattrade": "Flattrade", "icici": "ICICI Direct", "fyers": "FYERS", "dhan": "Dhan", "zerodha": "Zerodha"}
