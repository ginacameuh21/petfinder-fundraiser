"""IP block middleware — blokir IP yang melewati ambang batas request (architecture §9.3)."""

from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from backend.services.safeguards import check_ip_block, record_ip_request


class IPBlockMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        ip = request.client.host if request.client else "unknown"

        # Tolak lebih awal bila IP sedang diblokir
        if check_ip_block(ip):
            return JSONResponse(
                status_code=429,
                content={
                    "error": {
                        "code": "IP_BLOCKED",
                        "message": "IP temporarily blocked due to excessive requests.",
                        "details": {"retry_after": 300},
                    }
                },
            )

        # Catat request (dapat memicu block)
        record_ip_request(ip)

        return await call_next(request)
