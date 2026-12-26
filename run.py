"""Startet den YOULO-Server (FastAPI + Uvicorn) auf 0.0.0.0 und PORT/8800."""
from __future__ import annotations

import os
import threading
import time
import webbrowser

import uvicorn

from backend import config


def _open_browser_later() -> None:
    time.sleep(1.8)
    try:
        webbrowser.open(f"http://{config.HOST}:{config.PORT}/")
    except Exception:
        pass


def main() -> None:
    if os.environ.get("YOULO_OPEN_BROWSER", "0") == "1":
        threading.Thread(target=_open_browser_later, daemon=True).start()
    print(f"YOULO {config.APP_VERSION} startet auf http://{config.HOST}:{config.PORT}")
    print("Beenden mit Strg+C.")
    uvicorn.run(
        "backend.main:app",
        host=config.HOST,
        port=config.PORT,
        log_level=os.environ.get("YOULO_LOG_LEVEL", "info"),
        proxy_headers=True,
        forwarded_allow_ips=os.environ.get("FORWARDED_ALLOW_IPS", "*"),
    )


if __name__ == "__main__":
    main()
