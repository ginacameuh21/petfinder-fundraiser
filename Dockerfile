# PawFund backend — image untuk HuggingFace Spaces (Docker SDK).
# Docs: https://huggingface.co/docs/hub/spaces-sdks-docker
FROM python:3.11-slim

WORKDIR /app

# Dependensi sistem minimal (beberapa wheel butuh build tool saat fallback).
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Layer cache: install requirements lebih dulu.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Kode aplikasi + artefak model runtime + data seed.
COPY backend/ ./backend/
COPY ml_model/ ./ml_model/
COPY data/ ./data/
COPY models/ ./models/

# HF Spaces default port.
EXPOSE 7860

# Single worker (SQLite WAL, hackathon scale) — bind 0.0.0.0:7860.
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "7860"]
