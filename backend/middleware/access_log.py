"""JSON access log middleware (architecture §9.5).

Menulis satu baris JSON per request ke `data/access.log`.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

access_logger = logging.getLogger("pawfund.access")


def _setup_access_logger() -> None:
    log_file = Path("data/access.log")
    log_file.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(log_file)
    handler.setFormatter(logging.Formatter("%(message)s"))
    access_logger.addHandler(handler)
    access_logger.setLevel(logging.INFO)
    access_logger.propagate = False  # jangan duplikat ke root logger


_setup_access_logger()


class AccessLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start = time.time()
        response = await call_next(request)
        duration_ms = (time.time() - start) * 1000

        # donor_id opsional dari header
        donor_id = request.headers.get("X-Donor-Id")

        # Mask oktet terakhir IP (privasi)
        ip = request.client.host if request.client else "unknown"
        if ip and "." in ip:
            parts = ip.split(".")
            ip = ".".join(parts[:-1] + ["xxx"])

        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "ip": ip,
            "method": request.method,
            "endpoint": request.url.path,
            "status": response.status_code,
            "latency_ms": round(duration_ms, 2),
            "donor_id": donor_id,
        }

        access_logger.info(json.dumps(log_entry))
        return response
