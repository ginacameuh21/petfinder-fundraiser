"""File upload handler — validasi (MIME + magic bytes + ukuran) + penyimpanan.

Sesuai architecture §9.2: whitelist MIME (`image/jpeg`, `image/png`), maks 5 MB,
dan cek magic bytes. Nama file disimpan sebagai UUID (menghindari tabrakan &
path traversal).
"""

from __future__ import annotations

import logging
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile

logger = logging.getLogger(__name__)

ALLOWED_MIME = {"image/jpeg", "image/png"}
ALLOWED_MAGIC = {
    b"\xff\xd8\xff": "jpg",  # JPEG
    b"\x89PNG\r\n\x1a\n": "png",  # PNG
}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


def validate_image_magic(content: bytes) -> str:
    """Kembalikan ekstensi bila magic bytes cocok, selain itu raise 400."""
    for magic, ext in ALLOWED_MAGIC.items():
        if content[: len(magic)] == magic:
            return ext
    raise HTTPException(status_code=400, detail="INVALID_FILE")


def save_upload(file: UploadFile, upload_dir: Path) -> str:
    """Validasi & simpan gambar. Kembalikan nama file (relatif ke upload_dir)."""
    content = file.file.read()

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="FILE_TOO_LARGE")

    if file.content_type not in ALLOWED_MIME:
        raise HTTPException(status_code=415, detail="UNSUPPORTED_MEDIA_TYPE")

    ext = validate_image_magic(content)

    upload_dir = Path(upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{ext}"
    dest = upload_dir / filename
    dest.write_bytes(content)
    logger.info("Saved upload: %s (%d bytes)", filename, len(content))
    return filename


def photo_url_for(filename: str, base: str = "/static/uploads") -> str:
    """Hasilkan photo_url dari nama file."""
    return f"{base}/{filename}"
