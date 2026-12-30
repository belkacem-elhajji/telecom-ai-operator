"""
run_api.py
-----------
Convenience launcher for the FastAPI backend.

Equivalent to:
    uvicorn api.main:app --host 127.0.0.1 --port 8010
"""
from __future__ import annotations

import socket

import uvicorn

from config import settings

HOST = "127.0.0.1"
PORT = 8010


def _port_is_busy(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.3)
        return sock.connect_ex((host, port)) == 0


if __name__ == "__main__":
    if _port_is_busy(HOST, PORT):
        print(
            f"Backend port {PORT} is already in use on {HOST}.\n"
            f"The API is probably already running at http://{HOST}:{PORT}.\n"
            "Close the existing backend process first if you want to restart it."
        )
        raise SystemExit(1)

    uvicorn.run(
        "api.main:app",
        host=HOST,
        port=PORT,
        reload=False,
        access_log=False,
        log_level=settings.log_level.lower(),
    )
