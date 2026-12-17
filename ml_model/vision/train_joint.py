"""F2-3b — Partial fine-tune (unfreeze last 2 conv blocks) + joint 2-head training.

Time-boxed 45 menit (stop start epoch baru setelah ~40 menit agar sempat evaluasi).
Output: models/vision_mobilenetv3_ft.pth
"""
from __future__ import annotations

import copy
import itertools
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from torch.utils.data import DataLoader, Dataset

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from ml_model.vision.finetune import PawFundVisionFinetune
from ml_model.vision.preprocess import get_eval_transforms, get_train_transforms, load_image

SPLIT_DIR = PROJECT_ROOT / "data" / "processed" / "splits"
MODELS_DIR = PROJECT_ROOT / "models"
ADOPT_IMG_DIR = PROJECT_ROOT / "petfinder-adoption-prediction" / "train_images"
PAW_IMG_DIR = PROJECT_ROOT / "petfinder-pawpularity-score" / "train"

CONDITION_MAP = {"at_risk": 1, "healthy": 0}  # 1 = at_risk (minority)
SEED = 42
BATCH_SIZE = 32
MAX_EPOCHS = 15
PATIENCE = 3
BACKBONE_LR = 1e-4
HEAD_LR = 1e-3
TIME_BUDGET_SEC = 45 * 60
STOP_BEFORE_EVAL_SEC = 40 * 60
POS_WEIGHT = 2099 / 348  # healthy / at_risk pada train

torch.manual_seed(SEED)
np.random.seed(SEED)


class _PairedDataset(Dataset):
    def __init__(self, paths, labels, transform):
        self.paths = paths
        self.labels = labels
        self.transform = transform

    def __len__(self) -> int:
        return len(self.paths)

    def __getitem__(self, i: int):
        tensor = load_image(self.paths[i], self.transform)
        if tensor is None:
            raise RuntimeError(f"Gambar tidak bisa dibaca: {self.paths[i]}")
        return tensor, torch.tensor(self.labels[i], dtype=torch.float32)


def _build_adoption(split, transform):
    df = pd.read_csv(SPLIT_DIR / f"adoption_{split}.csv")
    paths = [ADOPT_IMG_DIR / f for f in df["filename_first_img"]]
    labels = [CONDITION_MAP[c] for c in df["condition_binary"]]
    return _PairedDataset(paths, labels, transform)


def _build_paw(split, transform):
    df = pd.read_csv(SPLIT_DIR / f"pawpularity_{split}.csv")
    paths = [PAW_IMG_DIR / f for f in df["filename"]]
    labels = [float(s) / 100.0 for s in df["pawpularity_score"]]
    return _PairedDataset(paths, labels, transform)


def _loader(ds, shuffle):
    return DataLoader(ds, batch_size=BATCH_SIZE, shuffle=shuffle, num_workers=0)


@torch.no_grad()
def _eval_head1(model, loader):
    model.eval()
    probs, trues = [], []
    for x, y in loader:
        probs.append(torch.sigmoid(model(x)["p_condition_logit"]).numpy())
        trues.append(y.numpy())
    p = np.concatenate(probs)
    t = np.concatenate(trues).astype(int)
    pred = (p >= 0.5).astype(int)
    return f1_score(t, pred, average="macro", zero_division=0), accuracy_score(t, pred), pred, t


@torch.no_grad()
def _eval_head2(model, loader):
    model.eval()
    probs, trues = [], []
    for x, y in loader:
        probs.append(torch.sigmoid(model(x)["appeal_logit"]).numpy())
        trues.append(y.numpy())
    p = np.concatenate(probs)
    t = np.concatenate(trues)
    return float(np.sqrt(np.mean((p - t) ** 2))), float(np.mean(np.abs(p - t)))


def main() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    model = PawFundVisionFinetune(unfreeze_last_n_blocks=2)

    unfrozen = [p for n, p in model.named_parameters() if p.requires_grad and n.startswith("backbone")]
    head_params = [p for n, p in model.named_parameters() if n.startswith("head_")]
    optimizer = torch.optim.Adam([
        {"params": unfrozen, "lr": BACKBONE_LR},
        {"params": head_params, "lr": HEAD_LR},
    ])
    crit_cls = nn.BCEWithLogitsLoss(pos_weight=torch.tensor([POS_WEIGHT], dtype=torch.float32))
    crit_reg = nn.MSELoss()

    train_tf = get_train_transforms()
    eval_tf = get_eval_transforms()
    a_train = _loader(_build_adoption("train", train_tf), True)
    p_train = _loader(_build_paw("train", train_tf), True)
    a_val = _loader(_build_adoption("val", eval_tf), False)
    p_val = _loader(_build_paw("val", eval_tf), False)

    print(f"Unfrozen backbone params: {sum(p.numel() for p in unfrozen):,} | "
          f"head params: {sum(p.numel() for p in head_params):,}")
    print(f"Batches/epoch: adoption={len(a_train)}, pawpularity={len(p_train)} | "
          f"budget {TIME_BUDGET_SEC//60} min")

    start = time.time()
    best_combined, best_state, best_epoch, wait = -1e9, None, -1, 0

    for epoch in range(1, MAX_EPOCHS + 1):
        if time.time() - start > STOP_BEFORE_EVAL_SEC:
            print(f"Time budget (~40 min) tercapai sebelum epoch {epoch} — stop.")
            break
        model.train()
        paw_iter = itertools.cycle(p_train)
        running, nb = 0.0, 0
        for xa, ya in a_train:
            xp, yp = next(paw_iter)
            optimizer.zero_grad()
            loss_cls = crit_cls(model(xa)["p_condition_logit"], ya)
            loss_reg = crit_reg(model(xp)["appeal_logit"], yp)
            loss = loss_cls + 2.0 * loss_reg
            loss.backward()
            optimizer.step()
            running += loss.item()
            nb += 1

        f1, acc, _, _ = _eval_head1(model, a_val)
        rmse, mae = _eval_head2(model, p_val)
        combined = f1 - rmse
        print(f"Epoch {epoch:02d} | loss {running/nb:.4f} | val head1 macro-F1 {f1:.4f} acc {acc:.4f} | "
              f"head2 RMSE {rmse:.4f} MAE {mae:.4f} | combined {combined:.4f} | {time.time()-start:.0f}s")

        if combined > best_combined + 1e-6:
            best_combined, best_epoch, wait = combined, epoch, 0
            best_state = copy.deepcopy(model.state_dict())
        else:
            wait += 1
            if wait >= PATIENCE:
                print(f"Early stopping di epoch {epoch}")
                break

    elapsed = time.time() - start
    if best_state is not None:
        model.load_state_dict(best_state)
    out_path = MODELS_DIR / "vision_mobilenetv3_ft.pth"
    torch.save(model.state_dict(), out_path)

    f1, acc, pred, t = _eval_head1(model, a_val)
    rmse, mae = _eval_head2(model, p_val)
    per_class = f1_score(t, pred, average=None, labels=[0, 1], zero_division=0)

    print("\n=== F2-3b Result (val) ===")
    print(f"Elapsed: {elapsed/60:.2f} min (target 45)")
    print(f"Best epoch: {best_epoch}")
    print(f"Head-1 macro-F1: {f1:.4f} (was 0.507, baseline 0.462, target >= 0.60) -> {'PASS' if f1 >= 0.60 else 'FAIL'}")
    print(f"Head-2 RMSE    : {rmse:.4f} (was 0.2927, baseline 0.2925, target <= 0.27) -> {'PASS' if rmse <= 0.27 else 'FAIL'}")
    print(f"Head-1 per-class F1: healthy={per_class[0]:.4f}, at_risk={per_class[1]:.4f} | acc {acc:.4f}")
    print(f"Confusion matrix (rows=true [healthy, at_risk], cols=pred):\n{confusion_matrix(t, pred, labels=[0, 1])}")
    print(f"Head-2 MAE: {mae:.4f}")

    status = "PASS" if (f1 >= 0.60 and rmse <= 0.27) else "FAIL"
    print(f"\nSUCCESS CRITERIA: {status}")
    if status == "FAIL":
        print("Partial fine-tune did not meet criteria within budget — accept F2-3 results, "
              "document limitation, move to F2-4")
    print(f"Saved: {out_path} ({out_path.stat().st_size/1e6:.2f} MB)")


if __name__ == "__main__":
    main()
