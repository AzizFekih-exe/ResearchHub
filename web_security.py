"""Small same-origin controls for the single-worker deployment."""
from collections import Counter
import logging
import os
import time
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

MAX_BODY = 2_000_000


def install(app, production):
    origin = os.environ.get("APP_ORIGIN", "").rstrip("/")
    if production and not origin.startswith("https://"):
        raise RuntimeError("Set APP_ORIGIN to the public HTTPS origin.")
    counts = Counter()
    minute = 0

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        # Pydantic's default error can contain passwords and photos.
        return JSONResponse({"detail": "Check the submitted values and field lengths."}, 422)

    @app.middleware("http")
    async def protect(request, call_next):
        nonlocal minute
        path = request.url.path
        headers = request.headers
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            expected = origin or str(request.base_url).rstrip("/")
            if headers.get("sec-fetch-site") == "cross-site" or headers.get("origin", expected) != expected:
                return JSONResponse({"detail": "Use the same site to submit changes."}, 403)
            size = headers.get("content-length", "0")
            if "transfer-encoding" in headers or not size.isdecimal() or len(size)>9 or int(size)>MAX_BODY:
                return JSONResponse({"detail": "Submit a fixed-size request under 2 MB."}, 413)
        if production and path not in ("/health", "/") and not path.startswith("/assets/"):
            now = int(time.monotonic() // 60)
            if now != minute:
                counts.clear()
                minute = now
            group = path.split("/")[1]
            bucket = group if group in ("assistant", "auth") else "other"
            key = (request.client.host if request.client else "unknown", bucket)
            counts[key] += 1
            if counts[key] > {"assistant": 12, "auth": 15, "other": 240}[bucket]:
                return JSONResponse({"detail": "Too many requests. Wait a minute and retry."},
                                    429, headers={"Retry-After": "60"})
        try:
            response = await call_next(request)
        except Exception as exc:
            if not production:
                raise
            logging.getLogger("uvicorn.error").error("Request failed (%s)", type(exc).__name__)
            return JSONResponse({"detail": "Service temporarily unavailable."}, 503)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Frame-Options"] = "DENY"
        if not path.startswith("/assets/"):
            response.headers["Cache-Control"] = "no-store"
        if production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
                "img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; form-action 'self'")
        return response
