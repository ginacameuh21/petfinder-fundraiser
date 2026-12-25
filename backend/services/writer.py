"""AI Profile/Poster Writer — fitur premium mikro untuk shelter/pet owner.

Menghasilkan **copy adopsi** (headline + deskripsi + post sosial + hashtag) dan
**poster PNG** siap-bagikan dari foto hewan asli. Sepenuhnya lokal (Pillow +
template deterministik) sehingga biaya tambahan ~RM0 — sinyal ML yang sudah ada
(`urgency_score`, `emotional_appeal`, `confidence`) dipakai ulang untuk memilih
hook & nada, jadi fitur ini tidak "ditempel" di luar sistem.

Aturan penting (audit-proof):
  * Tidak ada LLM/API berbayar; teks dibangun dari data hewan + template nada.
  * Tidak mengarang fakta: deskripsi memakai cerita asli hewan (dipotong) dan
    kebutuhan perawatan diturunkan dari `medical_condition` yang dideklarasikan.
  * Poster tanpa foto memakai latar gradien (bukan foto dummy).
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger(__name__)

# Harga premium (SIMULASI, RM). Satu unlock = satu konten per donatur.
PRICE_MYR = 2.0
TIER = "poster"

# Ukuran poster (portrait, ramah media sosial).
POSTER_W = 1080
POSTER_H = 1350
_PHOTO_H = 830  # tinggi area foto; sisanya = pita teks.

# Warna tema (selaras dengan CSS frontend).
_INK = (43, 33, 24)
_MUTED = (138, 122, 102)
_BAND_TOP = (255, 247, 239)
_BAND_BOTTOM = (255, 233, 214)
_URGENCY_COLORS = {
    "Critical": (220, 38, 38),
    "High": (234, 88, 12),
    "Medium": (202, 138, 4),
    "Low": (22, 163, 74),
}

_BREED_ARTICLE = {"dog": "a", "cat": "a", "other": "a"}


def _font_candidates(bold: bool) -> list[str]:
    """Kandidat path font (Windows → Linux) untuk render poster."""
    if bold:
        names = ["arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"]
    else:
        names = ["arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf"]
    roots = [
        "C:/Windows/Fonts/",
        "/usr/share/fonts/truetype/dejavu/",
        "/usr/share/fonts/truetype/liberation/",
        "/System/Library/Fonts/Supplemental/",
    ]
    return [root + name for root in roots for name in names]


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    for path in _font_candidates(bold):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    logger.warning("Font TrueType tidak ditemukan — memakai font default PIL")
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Derivasi teks
# ---------------------------------------------------------------------------


def _age_phrase(age_months: Optional[int], species: Optional[str]) -> Optional[str]:
    if age_months is None:
        return None
    months = int(age_months)
    if months < 12:
        baby = {"dog": "puppy", "cat": "kitten"}.get((species or "").lower())
        return f"{months}-month-old {baby}" if baby else f"{months}-month-old"
    years = months // 12
    if years == 1:
        return "1-year-old"
    return f"{years}-year-old"


def _care_need(medical_condition: Optional[str]) -> str:
    """Kebutuhan perawatan — diturunkan dari kondisi yang DIDEFINISIKAN hewan."""
    return {
        "critical": "urgent medical treatment",
        "injured": "veterinary care and recovery",
    }.get((medical_condition or "healthy").lower(), "vaccination, food, and shelter upkeep")


def _urgency_hook(label: Optional[str]) -> str:
    return {
        "Critical": "Time is running out.",
        "High": "Needs help soon.",
        "Medium": "Waiting for a second chance.",
        "Low": "Ready for a loving home.",
    }.get(label or "", "Looking for a forever home.")


def _label_from_meta(medical_condition: Optional[str], days_in_shelter: Optional[int]) -> str:
    """Fallback label urgensi bila skor ML belum tersedia (aturan transparan)."""
    cond = (medical_condition or "healthy").lower()
    days = int(days_in_shelter or 0)
    if cond == "critical":
        return "Critical"
    if cond == "injured" or days >= 60:
        return "High"
    if days >= 21:
        return "Medium"
    return "Low"


def _first_sentence(text: str, max_chars: int = 220) -> str:
    """Ambil potongan cerita asli (batas kalimat bila memungkinkan)."""
    snippet = (text or "").strip()
    if not snippet:
        return ""
    if len(snippet) <= max_chars:
        return snippet
    window = snippet[:max_chars]
    cut = max(window.rfind(". "), window.rfind("! "), window.rfind("? "))
    return (window[: cut + 1] if cut >= 60 else window.rstrip()).strip()


def _breed_phrase(pet: dict) -> str:
    breed = (pet.get("breed") or "").strip()
    if breed:
        return breed
    return {"dog": "dog", "cat": "cat"}.get((pet.get("species") or "").lower(), "pet")


def _hashtags(pet: dict) -> list[str]:
    species = (pet.get("species") or "").lower()
    tags = ["#AdoptDontShop", "#PetFinderMY", "#PawFund"]
    if species in {"dog", "cat"}:
        tags.append(f"#{'Dogs' if species == 'dog' else 'Cats'}")
    shelter = (pet.get("shelter_name") or "").strip()
    if shelter:
        slug = "".join(ch for ch in shelter.title() if ch.isalnum())
        if slug:
            tags.append(f"#{slug}")
    return tags


def _fallback_urgency_label(pet: dict, signals: dict) -> str:
    label = signals.get("urgency_label")
    if label:
        return label
    score = signals.get("urgency_score")
    if score is not None:
        if score >= 75:
            return "Critical"
        if score >= 50:
            return "High"
        if score >= 25:
            return "Medium"
        return "Low"
    return _label_from_meta(pet.get("medical_condition"), pet.get("days_in_shelter"))


# ---------------------------------------------------------------------------
# Copy generation
# ---------------------------------------------------------------------------


def generate_copy(pet: dict, signals: Optional[dict] = None) -> dict:
    """Bangun copy adopsi dari data hewan + sinyal ML (deterministik, biaya 0)."""
    signals = signals or {}
    name = (pet.get("name") or "This pet").strip()
    shelter = (pet.get("shelter_name") or "the shelter").strip()
    label = _fallback_urgency_label(pet, signals)
    hook = _urgency_hook(label)
    need = _care_need(pet.get("medical_condition"))
    breed = _breed_phrase(pet)
    article = _BREED_ARTICLE.get((pet.get("species") or "").lower(), "a")
    age_phrase = _age_phrase(pet.get("age_months"), pet.get("species"))

    headline = f"Meet {name} — {hook.rstrip('.')}"
    if age_phrase:
        headline = f"Meet {name}, {article} {age_phrase} {breed}"

    story_bit = _first_sentence(pet.get("story") or "")
    description_parts = [
        f"{name} is {article} {age_phrase + ' ' if age_phrase else ''}{breed} "
        f"currently at {shelter}.",
        hook,
    ]
    if story_bit:
        description_parts.append(story_bit)
    description_parts.append(
        f"Every micro-donation — from just RM1 — helps cover {need}, "
        f"and sharing {name}'s profile unlocks sponsor funds for the shelter."
    )
    description = " ".join(part.strip() for part in description_parts if part)

    hashtags = _hashtags(pet)
    social_post = (
        f"🐾 {headline}\n\n"
        f"{description}\n\n"
        f"👉 Adopt, donate, or share to help {name} today.\n"
        f"{' '.join(hashtags)}"
    )

    return {
        "headline": headline,
        "description": description,
        "social_post": social_post,
        "hashtags": hashtags,
        "tone": pet.get("tone") or "warm",
        "urgency_label": label,
        "care_need": need,
    }


def preview_of(copy: dict, price_myr: float = PRICE_MYR) -> dict:
    """Versi GRATIS: headline + cuplikan deskripsi/post, sisa terkunci."""
    description = copy.get("description", "")
    teaser = description[:160] + ("…" if len(description) > 160 else "")
    return {
        "headline": copy["headline"],
        "teaser": teaser,
        "hashtags": copy["hashtags"],
        "urgency_label": copy.get("urgency_label"),
        "tone": copy.get("tone"),
        "price_myr": price_myr,
        "locked": True,
    }


# ---------------------------------------------------------------------------
# Poster rendering
# ---------------------------------------------------------------------------


def _cover(img: Image.Image, width: int, height: int) -> Image.Image:
    """Crop 'cover' (isi penuh, tanpa distorsi)."""
    iw, ih = img.size
    scale = max(width / iw, height / ih)
    new = img.resize((max(1, int(iw * scale)), max(1, int(ih * scale))), Image.Resampling.LANCZOS)
    nw, nh = new.size
    left = max(0, (nw - width) // 2)
    top = max(0, (nh - height) // 2)
    return new.crop((left, top, left + width, top + height))


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    """Bungkus teks agar muat dalam `max_w` piksel."""
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if not current or draw.textlength(candidate, font=font) <= max_w:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _vertical_gradient(top: tuple, bottom: tuple, width: int, height: int) -> Image.Image:
    grad = Image.new("RGB", (1, height))
    for y in range(height):
        t = y / max(1, height - 1)
        grad.putpixel(
            (0, y),
            tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)),
        )
    return grad.resize((width, height))


def render_poster(
    out_path: Path,
    pet: dict,
    copy: dict,
    photo_path: Optional[Path] = None,
) -> Path:
    """Render poster PNG 1080×1350 dari foto hewan + copy adopsi."""
    canvas = Image.new("RGB", (POSTER_W, POSTER_H), _BAND_BOTTOM)

    # --- Area foto (atau latar gradien bila tidak ada foto) ---
    photo_placed = False
    if photo_path is not None and Path(photo_path).is_file():
        try:
            with Image.open(photo_path) as raw:
                photo = _cover(raw.convert("RGB"), POSTER_W, _PHOTO_H)
            canvas.paste(photo, (0, 0))
            photo_placed = True
        except Exception:  # noqa: BLE001 — tetap lanjut dengan latar gradien
            logger.warning("Gagal membuka foto untuk poster: %s", photo_path)
    if not photo_placed:
        canvas.paste(_vertical_gradient((255, 154, 107), (232, 163, 61), POSTER_W, _PHOTO_H), (0, 0))

    # --- Pita teks bawah ---
    band_h = POSTER_H - _PHOTO_H
    canvas.paste(_vertical_gradient(_BAND_TOP, _BAND_BOTTOM, POSTER_W, band_h), (0, _PHOTO_H))

    draw = ImageDraw.Draw(canvas)
    margin = 60
    inner_w = POSTER_W - 2 * margin
    y = _PHOTO_H + 44

    # Badge urgensi.
    badge_font = _load_font(32, bold=True)
    badge_text = f"{copy.get('urgency_label', 'Low')} priority"
    bw = int(draw.textlength(badge_text, font=badge_font)) + 56
    bh = 56
    color = _URGENCY_COLORS.get(copy.get("urgency_label", ""), (100, 116, 139))
    draw.rounded_rectangle([margin, y, margin + bw, y + bh], radius=bh // 2, fill=color)
    draw.text((margin + 28, y + bh / 2), badge_text, font=badge_font, fill=(255, 255, 255), anchor="lm")
    y += bh + 30

    name = (pet.get("name") or "This pet").strip()

    # Headline (maks 3 baris).
    h_font = _load_font(52, bold=True)
    for line in _wrap(draw, copy.get("headline", name), h_font, inner_w)[:3]:
        draw.text((margin, y), line, font=h_font, fill=_INK)
        y += 62

    # Baris meta: nama · usia · shelter.
    meta_font = _load_font(32)
    meta_bits = [name]
    age_phrase = _age_phrase(pet.get("age_months"), pet.get("species"))
    if age_phrase:
        meta_bits.append(age_phrase)
    if pet.get("shelter_name"):
        meta_bits.append(str(pet["shelter_name"]))
    draw.text((margin, y + 6), "  ·  ".join(meta_bits), font=meta_font, fill=(91, 78, 66))
    y += 58

    # Baris kebutuhan perawatan + ajakan.
    need_font = _load_font(30)
    need_line = f"Help cover {copy.get('care_need', 'care')} · donate from RM1"
    draw.text((margin, y), need_line, font=need_font, fill=_MUTED)
    y += 52

    # Footer brand.
    brand_font = _load_font(30, bold=True)
    draw.text(
        (margin, POSTER_H - 68),
        "PawFund  ×  PetFinder.my — AI Fur Good",
        font=brand_font,
        fill=(180, 83, 9),
    )

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG", optimize=True)
    return out_path


# ---------------------------------------------------------------------------
# Identitas konten (idempotensi unlock)
# ---------------------------------------------------------------------------


def content_key(pet_id: Optional[int], fields: dict, photo_digest: Optional[str]) -> str:
    """Kunci konten unik — hewan katalog vs komposisi bebas (hash)."""
    if pet_id is not None:
        return f"pet:{pet_id}"
    raw = "|".join(
        [
            str(fields.get("name") or ""),
            str(fields.get("species") or ""),
            str(fields.get("story") or ""),
            str(photo_digest or "nophoto"),
        ]
    )
    return "self:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def poster_filename(key: str) -> str:
    """Nama file poster unik (di dalam UPLOAD_DIR → otomatis ter-serve statis)."""
    slug = key.replace(":", "_").replace("/", "_")
    return f"poster_{slug}_{uuid.uuid4().hex[:8]}.png"
