"""Start the Algo Command Center (backend + web UI on one port)."""
import sys, time, webbrowser, threading
import uvicorn
from app import config
if "--wait" in sys.argv: time.sleep(2.5)       # used by the Restart button (let the old process release the port)
if "--no-browser" not in sys.argv: threading.Timer(3.5, lambda: webbrowser.open(f"http://localhost:{config.PORT}")).start()
print(f"\n  Algo Command Center  |  mode: {config.MODE}  |  http://localhost:{config.PORT}\n")
uvicorn.run("app.main:app", host="127.0.0.1", port=config.PORT, log_level="warning")
