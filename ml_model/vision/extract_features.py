"""F2-3 Phase 2 — Ekstraksi fitur (frozen backbone) untuk semua split.

Output: data/processed/features/{split}_features.npy + {split}_labels.npy
- Adoption split   : label biner (1 = at_risk [minority], 0 = healthy)
- Pawpularity split: label skor 0..1 (pawpularity_score / 100)
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch.utils.data import DataLoader, Dataset

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from ml_model.vision.backbone import FEATURE_DIM, extract_features, get_backbone
from ml_model.vision.preprocess import get_eval_transforms, load_image

SPLIT_DIR = PROJECT_ROOT / "data" / "processed" / "splits"
FEAT_DIR = PROJECT_ROOT / "data" / "processed" / "features"
ADOPT_IMG_DIR = PROJECT_ROOT / "petfinder-adoption-prediction" / "train_images"
PAW_IMG_DIR = PROJECT_ROOT / "petfinder-pawpularity-score" / "train"

# Label biner: 1 = at_risk (minority) agar pos_weight meng-upweight kelas minoritas.
CONDITION_MAP = {"at_risk": 1, "healthy": 0}

BATCH_SIZE = 64


class _ImageDataset(Dataset):
    def __init__(self, paths, transform):
        self.paths = paths
        self.transform = transform

    def __len__(self) -> int:
        return len(self.paths)

    def __getitem__(self, idx: int) -> torch.Tensor:
        tensor = load_image(self.paths[idx], self.transform)
        if tensor is None:
            raise RuntimeError(f"Gambar tidak bisa dibaca: {self.paths[idx]}")
        return tensor


def _extract_split(name, csv_path, img_dir, filename_col, label_fn, backbone):
    df = pd.read_csv(csv_path)
    all_paths = [img_dir / str(fn) for fn in df[filename_col]]
    all_labels = np.array([label_fn(row) for _, row in df.iterrows()], dtype=np.float32)

    keep = [i for i, p in enumerate(all_paths) if p.exists()]
    missing = len(all_paths) - len(keep)
    if missing:
        print(f"  WARNING [{name}]: {missing} gambar hilang — di-skip")
    paths = [all_paths[i] for i in keep]
    labels = all_labels[keep]

    ds = _ImageDataset(paths, get_eval_transforms())
    dl = DataLoader(ds, batch_size=BATCH_SIZE, shuffle=False, num_workers=0)

    feats = []
    for batch in dl:
        feats.append(extract_features(backbone, batch).numpy())
    feats = np.concatenate(feats, axis=0).astype(np.float32)

    assert not np.isnan(feats).any(), f"NaN pada fitur {name}"
    np.save(FEAT_DIR / f"{name}_features.npy", feats)
    np.save(FEAT_DIR / f"{name}_labels.npy", labels)
    print(f"  {name:24s}: features={feats.shape} labels={labels.shape}")
    return feats.shape[0]


def main() -> None:
    FEAT_DIR.mkdir(parents=True, exist_ok=True)
    backbone = get_backbone()
    print(f"Feature dim: {FEATURE_DIM}")

    t0 = time.time()
    total = 0

    def adopt_label(row):
        return CONDITION_MAP[row["condition_binary"]]

    def paw_label(row):
        return float(row["pawpularity_score"]) / 100.0

    for split in ("train", "val", "test"):
        total += _extract_split(
            f"adoption_{split}",
            SPLIT_DIR / f"adoption_{split}.csv",
            ADOPT_IMG_DIR,
            "filename_first_img",
            adopt_label,
            backbone,
        )
    for split in ("train", "val", "test"):
        total += _extract_split(
            f"pawpularity_{split}",
            SPLIT_DIR / f"pawpularity_{split}.csv",
            PAW_IMG_DIR,
            "filename",
            paw_label,
            backbone,
        )

    elapsed = time.time() - t0
    print(f"\nExtraction done: {total} gambar dalam {elapsed/60:.2f} menit")
    for f in sorted(FEAT_DIR.glob("*.npy")):
        print(f"  {f.name:36s} {f.stat().st_size/1024:.1f} KB")


if __name__ == "__main__":
    main()
