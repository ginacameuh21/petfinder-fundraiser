"""Entry point FastAPI PawFund.

F0: app, CORS, error handler global, dan endpoint /api/health.
F3-1: model ML dimuat di lifespan (singleton) + static mount /static/uploads.
Router fitur (pets/donors/donations/...) didaftarkan di F3-2+.
"""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.config import settings
from backend.db.init_db import init_db
from backend.db.session import SessionLocal
from backend.middleware.access_log import AccessLogMiddleware
from backend.middleware.ip_block import IPBlockMiddleware
from backend.services.scoring import ScoringService

logging.basicConfig(level=settings.LOG_LEVEL)
logger = logging.getLogger("pawfund")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "PawFund API starting (simulation=%s, escrow=%s)",
        settings.ENABLE_SIMULATION,
        settings.ESCROW_MODE,
    )

    # Siapkan DB: buat tabel bila belum ada, lalu seed bila kosong.
    # Penting untuk deploy fresh (HF Spaces) — DB selalu terisi data demo.
    try:
        init_db()
        from backend.db.models import Donor, Pet

        db = SessionLocal()
        try:
            pet_count = db.query(Pet).count()
            donor_count = db.query(Donor).count()
        finally:
            db.close()

        if pet_count == 0 and donor_count == 0:
            logger.info("DB kosong — menjalankan seed data demo")
            from data.seed import seed

            seed()
            logger.info("Seed selesai")
        else:
            logger.info("DB berisi %s pets, %s donors", pet_count, donor_count)
    except Exception as e:  # noqa: BLE001 — jangan crash startup demi availability
        logger.error("DB init/seed gagal: %s", e)

    # Perbaiki path foto yang sudah usang (DB dari deploy lama masih memakai nama
    # file lama) agar foto hewan tetap tampil di katalog.
    try:
        from data.seed import repair_photo_paths

        fixed = repair_photo_paths()
        if fixed:
            logger.info("Perbaikan path foto: %s hewan diperbarui", fixed)
    except Exception as e:  # noqa: BLE001
        logger.error("Perbaikan path foto gagal: %s", e)

    # Muat model ML (vision + text) sekali → singleton di app.state.
    # Bila artefak hilang, app tetap start (routes akan return MODEL_UNAVAILABLE).
    try:
        app.state.scoring_service = ScoringService.load(Path(settings.MODEL_DIR))
        app.state.models_loaded = True
        logger.info("ScoringService ready")
    except FileNotFoundError as e:
        logger.warning("Models not loaded: %s", e)
        app.state.scoring_service = None
        app.state.models_loaded = False
    except Exception as e:  # noqa: BLE001 — jangan crash startup demi availability
        logger.error("Model load failed unexpectedly: %s", e)
        app.state.scoring_service = None
        app.state.models_loaded = False

    # Isi skor untuk hewan yang belum dinilai (mis. hasil seed di DB fresh) agar
    # katalog demo langsung menampilkan badge urgensi. Best-effort — kegagalan
    # di sini tidak menghalangi startup.
    if app.state.models_loaded and app.state.scoring_service is not None:
        try:
            from data.seed import backfill_scores

            scored = backfill_scores(app.state.scoring_service)
            if scored:
                logger.info("Backfill skor: %s hewan dinilai", scored)
        except Exception as e:  # noqa: BLE001 — jangan crash startup demi availability
            logger.error("Backfill skor gagal: %s", e)

    # Diagnostik ringkas: bantu lacak bila foto/model tak ikut ter-deploy.
    try:
        upload_dir = Path(settings.UPLOAD_DIR)
        photos = (
            sorted(p.name for p in upload_dir.iterdir() if p.suffix.lower() == ".jpg")
            if upload_dir.is_dir()
            else []
        )
        model_dir = Path(settings.MODEL_DIR)
        logger.info(
            "Diag: cwd=%s upload_dir=%s ada=%s foto=%s models_dir=%s models_loaded=%s",
            Path.cwd(),
            upload_dir.resolve(),
            upload_dir.is_dir(),
            photos,
            model_dir.is_dir(),
            app.state.models_loaded,
        )
    except Exception:  # noqa: BLE001
        pass

    yield
    logger.info("PawFund API shutting down")


app = FastAPI(title="PawFund API", version="0.1.0", lifespan=lifespan)

# --- Safeguards: rate limiting (architecture §9.1) ---
# Limiter module-level; limit per-route dipasang via @limiter.limit(...) di router.
limiter = Limiter(key_func=get_remote_address, default_limits=[])
app.state.limiter = limiter

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501"],  # Streamlit lokal
    # Streamlit Community Cloud memakai subdomain https://<app>.streamlit.app
    # (regex, bukan wildcard "*", agar tetap aman dengan allow_credentials=True)
    allow_origin_regex=r"https://.*\.streamlit\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Middleware safeguards (architecture §9) ---
# slowapi 0.1.9 mengecualikan route yang sudah didekorasi @limiter.limit,
# sehingga pengecekan limit tetap dilakukan oleh decorator di level route.
app.add_middleware(AccessLogMiddleware)  # JSON access log (§9.5)
app.add_middleware(SlowAPIMiddleware)  # per-route limits (§9.1)
if os.environ.get("PAWFUND_INPROCESS") == "1":
    # Mode in-process (Streamlit Cloud): semua request berasal dari satu proses,
    # blokir IP berbasis rate akan memblokir trafik normal → dinonaktifkan.
    logger.info("Mode in-process: IPBlockMiddleware dinonaktifkan")
else:
    app.add_middleware(IPBlockMiddleware)  # blokir IP > 60 req/min (§9.3)


# --- Static files: foto hewan (harus di-mount di module level, sebelum app start) ---
_upload_dir = Path(settings.UPLOAD_DIR)
_upload_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static/uploads", StaticFiles(directory=str(_upload_dir)), name="uploads")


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
                "message": "Invalid parameters.",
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
                "message": "Internal server error.",
                "details": None,
            }
        },
    )


@app.exception_handler(RateLimitExceeded)
async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded):
    """429 dengan format error seragam (architecture §9.1)."""
    return JSONResponse(
        status_code=429,
        content={
            "error": {
                "code": "RATE_LIMITED",
                "message": "Too many requests. Please try again later.",
                "details": {"retry_after": 60},
            }
        },
    )


# --- Router registry ---
from backend.routers import (  # noqa: E402
    btc,
    donations,
    donors,
    engagement,
    fx,
    pets,
    recommendations,
    writer,
)

app.include_router(pets.router)
app.include_router(donors.router)
app.include_router(recommendations.router)
app.include_router(donations.router)
app.include_router(btc.router)  # E-14..E-16 (BTC simulation)
app.include_router(fx.router)  # kurs mata uang (donasi multi-currency)
app.include_router(engagement.router)  # community engagement → funding
app.include_router(writer.router)  # AI Profile/Poster Writer (premium micro-feature)


@app.get("/", tags=["health"])
def root() -> dict:
    """Root endpoint — dipakai health check platform hosting."""
    return {
        "service": "PawFund API",
        "version": "0.1.0",
        "status": "ok",
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health", tags=["health"])
def health(request: Request) -> dict:
    """Health check (E-01). Cek koneksi DB nyata + status model (dari app.state)."""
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

    models_loaded = getattr(request.app.state, "models_loaded", False)
    return {"status": "ok", "db": db_status, "models_loaded": models_loaded}
