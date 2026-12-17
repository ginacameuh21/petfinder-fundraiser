"""F2-3 Phase 3 — Train head-1 classifier BINARY [healthy, at_risk].

Head linear pada cached features (576-dim). Label: 1 = at_risk (minority), 0 = healthy.
Metrik: macro-F1 (binary). Baseline: majority-class predictor.
Output: models/vision_head1_cls.pth (state_dict Linear 576→1).
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from ml_model.vision.backbone import FEATURE_DIM

FEAT_DIR = PROJECT_ROOT / "data" / "processed" / "features"
MODELS_DIR = PROJECT_ROOT / "models"

SEED = 42
MAX_EPOCHS = 50
PATIENCE = 5
LR = 1e-3
THRESHOLD = 0.5

torch.manual_seed(SEED)
np.random.seed(SEED)


def _load(split):
    X = np.load(FEAT_DIR / f"adoption_{split}_features.npy")
    y = np.load(FEAT_DIR / f"adoption_{split}_labels.npy")
    return torch.tensor(X, dtype=torch.float32), torch.tensor(y, dtype=torch.float32).unsqueeze(1)


def _evaluate(model, X, y, criterion):
    model.eval()
    with torch.no_grad():
        logits = model(X)
        loss = criterion(logits, y).item()
        probs = torch.sigmoid(logits).numpy().ravel()
    yt = y.numpy().ravel().astype(int)
    preds = (probs >= THRESHOLD).astype(int)
    return loss, accuracy_score(yt, preds), f1_score(yt, preds, average="macro", zero_division=0), preds, yt


def main() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    Xtr, ytr = _load("train")
    Xva, yva = _load("val")

    n_pos = int((ytr == 1).sum())   # at_risk (minority)
    n_neg = int((ytr == 0).sum())   # healthy
    pos_weight = torch.tensor([n_neg / max(n_pos, 1)], dtype=torch.float32)
    print(f"Train: {len(Xtr)} (healthy={n_neg}, at_risk={n_pos}) | Val: {len(Xva)} | pos_weight={pos_weight.item():.3f}")

    model = nn.Linear(FEATURE_DIM, 1)
    criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    optimizer = torch.optim.Adam(model.parameters(), lr=LR)

    best_f1, best_state, best_epoch, wait = -1.0, None, -1, 0
    for epoch in range(1, MAX_EPOCHS + 1):
        model.train()
        optimizer.zero_grad()
        loss = criterion(model(Xtr), ytr)
        loss.backward()
        optimizer.step()

        tr_loss, tr_acc, tr_f1, _, _ = _evaluate(model, Xtr, ytr, criterion)
        va_loss, va_acc, va_f1, _, _ = _evaluate(model, Xva, yva, criterion)
        print(f"Epoch {epoch:02d} | train loss {tr_loss:.4f} f1 {tr_f1:.4f} | "
              f"val loss {va_loss:.4f} acc {va_acc:.4f} f1 {va_f1:.4f}")

        if va_f1 > best_f1 + 1e-6:
            best_f1, best_epoch, wait = va_f1, epoch, 0
            best_state = copy.deepcopy(model.state_dict())
        else:
            wait += 1
            if wait >= PATIENCE:
                print(f"Early stopping di epoch {epoch}")
                break

    model.load_state_dict(best_state)
    torch.save(best_state, MODELS_DIR / "vision_head1_cls.pth")

    # --- Report ---
    _, va_acc, va_f1, preds, yt = _evaluate(model, Xva, yva, criterion)
    maj = int(np.bincount(yva.numpy().ravel().astype(int)).argmax())
    base_preds = np.full_like(yt, maj)
    base_acc = accuracy_score(yt, base_preds)
    base_f1 = f1_score(yt, base_preds, average="macro", zero_division=0)
    per_class = f1_score(yt, preds, average=None, labels=[0, 1], zero_division=0)

    print("\n=== Head-1 (Adoption binary) ===")
    print(f"Baseline val: acc {base_acc:.4f}, macro-F1 {base_f1:.4f} (majority='healthy')")
    print(f"Best val    : acc {va_acc:.4f}, macro-F1 {va_f1:.4f} (epoch {best_epoch})")
    print(f"Improvement : +{va_f1 - base_f1:.4f}")
    print(f"Per-class F1: healthy(0)={per_class[0]:.4f}, at_risk(1)={per_class[1]:.4f}")
    print(f"Confusion matrix (rows=true [healthy, at_risk], cols=pred):\n{confusion_matrix(yt, preds, labels=[0, 1])}")
    print(f"Saved: {MODELS_DIR / 'vision_head1_cls.pth'}")


if __name__ == "__main__":
    main()
