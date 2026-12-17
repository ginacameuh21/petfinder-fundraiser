"""Konfigurasi aplikasi PawFund.

Semua nilai dibaca dari environment variable / file .env (lihat architecture.md §7).
Nilai default di bawah sama dengan default pada dokumen arsitektur.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str = "sqlite:///data/pawfund.db"
    ENABLE_SIMULATION: bool = True
    ESCROW_MODE: bool = True
    BTC_SIM_RATE_RM_PER_BTC: int = 300000
    MODEL_DIR: str = "models/"
    UPLOAD_DIR: str = "data/uploads/"
    MIN_MICRO: float = 1.0
    MAX_MICRO: float = 5.0
    LOG_LEVEL: str = "INFO"


settings = Settings()
