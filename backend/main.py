"""Entry point FastAPI PawFund.

F0 (tugas ini): app, CORS, error handler global, dan endpoint /api/health.
Model ML belum dimuat (models_loaded=false) — akan ditambahkan di T-302.
Router fitur (pets/donors/donations/...) akan didaftarkan di F3.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.config import settings
from backend.db.session import SessionLocal

logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger("pawfund")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "PawFund API starting (simulation=%s, escrow=%s)",
        settings.ENABLE_SIMULATION,
        settings.ESCROW_MODE,
    )
    # TODO(T-302): muat model ML (vision + text) di sini, lalu set app.state.models_loaded = True.
    yield
    logger.info("PawFund API shutting down")


app = FastAPI(title="PawFund API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501"],  # Streamlit default
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Global exception handlers → format error seragam (architecture §3.2) ---
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    code = exc.detail if isinstance(exc.detail, str) else "HTTP_ERROR"
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": code, "message": str(exc.detail), "details": None}},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Parameter tidak valid.",
                "details": jsonable_encoder(exc.errors()),
            }
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error pada %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "Terjadi kesalahan internal.",
                "details": None,
            }
        },
    )


# --- Router registry (diisi di F3) ---
# from backend.routers import pets, donors, donations, recommend, btc
# app.include_router(pets.router)


@app.get("/api/health", tags=["health"])
def health() -> dict:
    """Health check (E-01). Cek koneksi DB nyata; models_loaded tetap False sampai T-302."""
    try:
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
        finally:
            db.close()
        db_status = "up"
    except Exception:
        logger.exception("Health check: koneksi DB gagal")
        db_status = "down"
    return {"status": "ok", "db": db_status, "models_loaded": False}
