"""F2-1 (bonus O1) — Generate 5 dummy pet images untuk seed F1.

Seed F1 mereferensikan photo_path `uploads/<name>.jpg` yang belum ada. Script ini
membuat ilustrasi 400x400 (gradient + siluet kepala hewan) sebagai placeholder agar
katalog Streamlit punya foto nyata, bukan 404.

Output:
  data/uploads/{milo,bella,rocky,coco,shadow}.jpg
"""
from __future__ import annotations

import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SEED = 42
PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = PROJECT_ROOT / "data" / "uploads"
SIZE = 400

# name -> (jenis, warna bulu RGB, warna latar atas, warna latar bawah, aksen hidung)
PETS = {
    "milo":   ("cat",    (214, 168, 116), (198, 224, 235), (150, 190, 210), (60, 45, 40)),
    "bella":  ("dog",    (198, 150, 96),  (240, 226, 190), (212, 180, 130), (50, 40, 38)),
    "rocky":  ("dog",    (120, 120, 126), (214, 214, 216), (170, 170, 174), (40, 40, 42)),
    "coco":   ("cat",    (110, 88, 70),   (236, 214, 196), (206, 176, 150), (45, 35, 32)),
    "shadow": ("other",  (90, 90, 96),    (208, 208, 214), (168, 168, 176), (35, 35, 38)),
}


def _gradient(top: tuple, bottom: tuple) -> Image.Image:
    base = np.zeros((SIZE, SIZE, 3), dtype=np.uint8)
    for y in range(SIZE):
        t = y / (SIZE - 1)
        base[y, :, :] = [int(top[c] * (1 - t) + bottom[c] * t) for c in range(3)]
    return Image.fromarray(base, "RGB")


def _draw_pet(kind: str, fur: tuple, nose: tuple,
              top: tuple, bottom: tuple, rng: random.Random) -> Image.Image:
    img = _gradient(top, bottom)
    d = ImageDraw.Draw(img, "RGBA")

    cx, cy = SIZE // 2, int(SIZE * 0.55)
    head_w, head_h = int(SIZE * 0.42), int(SIZE * 0.40)

    # Telinga
    if kind == "cat":
        ear_h = int(SIZE * 0.20)
        for sign in (-1, 1):
            x = cx + sign * head_w * 0.55
            d.polygon([(x - 30, cy - head_h * 0.7), (x + 30, cy - head_h * 0.7),
                       (x, cy - head_h * 0.7 - ear_h)], fill=fur)
    elif kind == "dog":
        for sign in (-1, 1):
            x = cx + sign * head_w * 0.75
            d.ellipse([x - 45, cy - head_h * 0.5, x + 45, cy + head_h * 0.9],
                      fill=tuple(max(0, c - 25) for c in fur))
    else:  # other (rabbit-like, telinga panjang)
        for sign in (-1, 1):
            x = cx + sign * head_w * 0.30
            d.ellipse([x - 22, cy - head_h * 1.9, x + 22, cy - head_h * 0.4], fill=fur)

    # Kepala
    d.ellipse([cx - head_w, cy - head_h, cx + head_w, cy + head_h], fill=fur)
    # Moncong (warna lebih terang)
    muzzle = tuple(min(255, c + 30) for c in fur)
    d.ellipse([cx - head_w * 0.42, cy + head_h * 0.05,
               cx + head_w * 0.42, cy + head_h * 0.72], fill=muzzle)

    # Mata
    eye_dx, eye_y = int(head_w * 0.42), cy - int(head_h * 0.15)
    for sign in (-1, 1):
        ex = cx + sign * eye_dx
        d.ellipse([ex - 26, eye_y - 30, ex + 26, eye_y + 30], fill=(250, 250, 250))
        d.ellipse([ex - 13, eye_y - 15, ex + 13, eye_y + 15], fill=(38, 34, 30))
        d.ellipse([ex - 4, eye_y - 9, ex + 4, eye_y - 1], fill=(255, 255, 255))

    # Hidung + mulut
    d.ellipse([cx - 16, cy + head_h * 0.20, cx + 16, cy + head_h * 0.42], fill=nose)
    d.arc([cx - 30, cy + head_h * 0.30, cx, cy + head_h * 0.62], 0, 180,
          fill=tuple(max(0, c - 40) for c in nose), width=3)
    d.arc([cx, cy + head_h * 0.30, cx + 30, cy + head_h * 0.62], 0, 180,
          fill=tuple(max(0, c - 40) for c in nose), width=3)

    # Kumis untuk kucing
    if kind == "cat":
        for sign in (-1, 1):
            for dy in (-12, 0, 12):
                d.line([cx + sign * 20, cy + head_h * 0.32,
                        cx + sign * 150, cy + head_h * 0.32 + dy],
                       fill=(245, 245, 245, 200), width=2)

    return img


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    for name, (kind, fur, top, bottom, nose) in PETS.items():
        img = _draw_pet(kind, fur, nose, top, bottom, rng)
        img = img.filter(ImageFilter.GaussianBlur(0.6))
        # Grain halus agar tidak terlihat seperti gambar vektor polos.
        arr = np.asarray(img).astype(np.int16)
        noise = np.random.default_rng(SEED).normal(0, 5, arr.shape).astype(np.int16)
        arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
        img = Image.fromarray(arr, "RGB")
        path = OUT_DIR / f"{name}.jpg"
        img.save(path, "JPEG", quality=90)
        print(f"  -> {path} ({img.size[0]}x{img.size[1]})")
    print(f"Selesai: {len(PETS)} dummy images di {OUT_DIR}")


if __name__ == "__main__":
    main()
