"""F8-2 — Competition compliance tests.

Memverifikasi syarat kepatuhan hackathon *PetFinder.my — AI Fur Good*:
1. Tidak ada kredensial/secret yang ter-commit (kode, docs, maupun notebook).
2. Tidak ada permintaan/scraping ke situs live PetFinder.my dari kode atau notebook.
3. Data kompetisi mentah & file rahasia tidak ter-commit ke git.

Test ini sengaja read-only dan tidak menyentuh jaringan.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]

# Direktori yang tidak dipindai (bukan kode submission / artefak besar / environment).
SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "node_modules",
    ".streamlit",
    "data",  # dataset mentah & DB lokal (gitignored)
}

# Hanya direktori ini (+ file di root) yang dipindai. Repo root juga memuat folder
# dataset Kaggle besar (petfinder-adoption-prediction/, ~90k file) yang TIDAK boleh
# ditelusuri agar test tetap cepat.
SCAN_DIRS = {"backend", "frontend", "ml_model", "scripts", "tests", "docs", "notebooks", ".streamlit"}

# Ekstensi teks yang dipindai untuk secret.
TEXT_SUFFIXES = {
    ".py",
    ".md",
    ".txt",
    ".toml",
    ".cfg",
    ".ini",
    ".yml",
    ".yaml",
    ".json",
    ".html",
    ".css",
    ".js",
    ".ipynb",
    ".example",
    ".gitignore",
}

# Pola kredensial yang dilarang muncul di repo.
SECRET_PATTERNS = [
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS access key"),
    (re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----"), "private key"),
    (re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"), "OpenAI-style API key"),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), "Slack token"),
    (re.compile(r"\bghp_[A-Za-z0-9]{30,}\b"), "GitHub personal access token"),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"), "Google API key"),
]

# Permintaan ke situs live (dilarang oleh aturan lomba: no live scraping/crawling).
LIVE_PETFINDER_URL = re.compile(r"https?://[^\s\"'<>)]*petfinder\.my", re.IGNORECASE)


def _iter_text_files(suffixes: set[str] | None = None):
    """Hasilkan file teks di repo yang relevan (di luar SKIP_DIRS).

    Memakai `os.walk` dengan pemangkasan direktori: di root hanya menuruni
    `SCAN_DIRS` (sehingga folder dataset Kaggle yang besar tidak ditelusuri),
    dan di level lebih dalam melewati `SKIP_DIRS` / junction.
    """
    suffixes = suffixes if suffixes is not None else TEXT_SUFFIXES
    for root, dirs, files in os.walk(REPO_ROOT, topdown=True):
        if os.path.abspath(root) == str(REPO_ROOT):
            dirs[:] = [d for d in dirs if d in SCAN_DIRS]
        else:
            pruned: list[str] = []
            for name in dirs:
                full = os.path.join(root, name)
                if name in SKIP_DIRS or os.path.islink(full):
                    continue
                if hasattr(os.path, "isjunction") and os.path.isjunction(full):
                    continue  # hindari NTFS junction (bisa mengarah ke volume lain)
                pruned.append(name)
            dirs[:] = pruned

        for name in files:
            path = Path(root) / name
            if path.suffix.lower() not in suffixes:
                continue
            try:
                if path.stat().st_size > 1_000_000:
                    continue
            except OSError:
                continue
            yield path


def _tracked_files() -> list[str]:
    """Daftar file yang di-track git. Skip bila git tidak tersedia."""
    try:
        result = subprocess.run(
            ["git", "ls-files"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):  # pragma: no cover
        pytest.skip("git tidak tersedia — lewati pemeriksaan file yang di-track")
    return result.stdout.splitlines()


def test_no_committed_secrets():
    """Tidak boleh ada pola kredensial di file yang dipindai."""
    violations: list[str] = []
    for path in _iter_text_files():
        text = path.read_text(encoding="utf-8", errors="ignore")
        for pattern, label in SECRET_PATTERNS:
            if pattern.search(text):
                violations.append(f"{path.relative_to(REPO_ROOT)} → {label}")
    assert not violations, "Kredensial terdeteksi:\n" + "\n".join(violations)


def test_env_file_not_tracked():
    """.env (berisi rahasia) tidak boleh di-commit; hanya .env.example yang boleh."""
    tracked = _tracked_files()
    assert ".env" not in tracked, ".env ter-commit — rahasia bisa bocor. Hapus dari git."
    # .env.example aman untuk di-commit (berisi placeholder, bukan rahasia nyata).
    assert any(f in tracked for f in (".env.example",)), "Diharapkan .env.example ter-commit"


def test_no_live_petfinder_requests():
    """Kode & notebook tidak boleh menembak situs live PetFinder.my."""
    violations: list[str] = []
    for path in _iter_text_files(suffixes={".py", ".ipynb"}):
        text = path.read_text(encoding="utf-8", errors="ignore")
        match = LIVE_PETFINDER_URL.search(text)
        if match:
            violations.append(f"{path.relative_to(REPO_ROOT)} → {match.group(0)!r}")
    assert not violations, "Permintaan ke situs live terdeteksi:\n" + "\n".join(violations)


def test_competition_data_not_tracked():
    """Data kompetisi mentah & DB lokal tidak boleh di-commit ke git.

    Catatan: 5 foto seed di `data/uploads/` (milo_1/bella_1/rocky_1/coco_1/shadow_1)
    sengaja di-commit (di-whitelist di .gitignore) untuk demo, jadi tidak dianggap
    pelanggaran.
    """
    tracked = _tracked_files()
    forbidden = [
        f
        for f in tracked
        if f.startswith("data/raw/")
        or f.endswith((".db", ".db-wal", ".db-shm"))
        or f.startswith(("petfinder-adoption-prediction/", "petfinder-pawpularity-score/"))
        or f == ".env"
    ]
    assert not forbidden, "Artefak data/DB ter-commit (seharusnya gitignored):\n" + "\n".join(forbidden)


def test_models_committed_for_reproducibility():
    """4 file runtime model harus ter-commit agar app dapat dideploy tanpa training ulang (F8-1)."""
    tracked = _tracked_files()
    required = {
        "models/vision_mobilenetv3_ft.pth",
        "models/tfidf_vectorizer.pkl",
        "models/text_urgency_cls.pkl",
        "models/text_tone_cls.pkl",
    }
    missing = required - set(tracked)
    assert not missing, "File model runtime tidak ter-commit: " + ", ".join(sorted(missing))
