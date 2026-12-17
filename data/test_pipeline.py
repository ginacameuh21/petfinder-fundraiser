"""F2-2 — Smoke test end-to-end untuk splits + preprocessing (NO training)."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml_model.text.pipeline import clean_text, fit_tfidf, transform_texts
from ml_model.vision.preprocess import (
    get_eval_transforms,
    get_train_transforms,
    load_image,
)

SPLIT_DIR = PROJECT_ROOT / "data" / "processed" / "splits"
ADOPT_IMG_DIR = PROJECT_ROOT / "petfinder-adoption-prediction" / "train_images"
PAW_IMG_DIR = PROJECT_ROOT / "petfinder-pawpularity-score" / "train"


def main() -> None:
    # 1. Adoption train image with train transforms
    a_train = pd.read_csv(SPLIT_DIR / "adoption_train.csv")
    a_row = a_train.iloc[0]
    a_img = ADOPT_IMG_DIR / a_row["filename_first_img"]
    a_tensor = load_image(a_img, get_train_transforms())
    assert a_tensor is not None, f"Gagal load {a_img}"
    assert tuple(a_tensor.shape) == (3, 224, 224), a_tensor.shape
    print(f"[vision] adoption train image shape = {tuple(a_tensor.shape)}")

    # 2. Pawpularity train image with eval transforms
    p_train = pd.read_csv(SPLIT_DIR / "pawpularity_train.csv")
    p_row = p_train.iloc[0]
    p_img = PAW_IMG_DIR / p_row["filename"]
    p_tensor = load_image(p_img, get_eval_transforms())
    assert p_tensor is not None, f"Gagal load {p_img}"
    assert tuple(p_tensor.shape) == (3, 224, 224), p_tensor.shape
    print(f"[vision] pawpularity train image shape = {tuple(p_tensor.shape)}")

    # 3. load_image error handling (missing file -> None)
    missing = load_image(ADOPT_IMG_DIR / "does-not-exist-1.jpg", get_eval_transforms())
    assert missing is None, "load_image harus return None untuk file hilang"
    print("[vision] missing-file handling OK (returns None)")

    # 4. Text: fit TF-IDF on train, transform test
    t_train = pd.read_csv(SPLIT_DIR / "text_train.csv")
    t_test = pd.read_csv(SPLIT_DIR / "text_test.csv")
    vec, X_train = fit_tfidf(t_train["text"].tolist())
    X_test = transform_texts(vec, t_test["text"].tolist())
    assert X_train.shape[1] == X_test.shape[1] == 10000 or X_train.shape[1] == X_test.shape[1]
    print(f"[text] X_train shape = {X_train.shape}, X_test shape = {X_test.shape}")

    # 5. clean_text sanity
    sample = clean_text(t_train["text"].iloc[0])
    assert sample == sample.lower()
    print(f"[text] clean_text sample = {sample[:80]!r}")

    print("PIPELINE OK")


if __name__ == "__main__":
    main()
