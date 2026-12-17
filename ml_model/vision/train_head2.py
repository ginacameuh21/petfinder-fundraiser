"""F2-3 Phase 4 — Train head-2 regressor `visual_appeal` ∈ [0, 1].

Head linear + sigmoid pada cached features (576-dim) dari Pawpularity.
Metrik: RMSE, MAE. Baseline: predict mean(train).
Output: models/vision_head2_reg.pth (state_dict Linear 576→1).
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from ml_model.vision.backbone import FEATURE_DIM

FEAT_DIR = PROJECT_ROOT / "data" / "processed" / "features"
MODELS_DIR = PROJECT_ROOT / "models"

SEED = 42
MAX_EPOCHS = 50
PATIENCE = 5
LR = 1e-3

torch.manual_seed(SEED)
np.random.seed(SEED)


def _load(split):
    X = np.load(FEAT_DIR / f"pawpularity_{split}_features.npy")
    y = np.load(FEAT_DIR / f"pawpularity_{split}_labels.npy")
    return torch.tensor(X, dtype=torch.float32), torch.tensor(y, dtype=torch.float32).unsqueeze(1)


def _evaluate(model, X, y, criterion):
    model.eval()
    with torch.no_grad():
        pred = model(X)
        mse = criterion(pred, y).item()
        mae = torch.mean(torch.abs(pred - y)).item()
    return mse, mae


def main() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    Xtr, ytr = _load("train")
    Xva, yva = _load("val")
    print(f"Train: {len(Xtr)} | Val: {len(Xva)}")

    model = nn.Sequential(nn.Linear(FEATURE_DIM, 1), nn.Sigmoid())
    criterion = nn.MSELoss()
    optimizer = torch.optim.Adam(model.parameters(), lr=LR)

    train_mean = float(ytr.mean().item())
    best_rmse, best_state, best_epoch, wait = 1e9, None, -1, 0
    for epoch in range(1, MAX_EPOCHS + 1):
        model.train()
        optimizer.zero_grad()
        loss = criterion(model(Xtr), ytr)
        loss.backward()
        optimizer.step()

        tr_mse, tr_mae = _evaluate(model, Xtr, ytr, criterion)
        va_mse, va_mae = _evaluate(model, Xva, yva, criterion)
        print(f"Epoch {epoch:02d} | train RMSE {tr_mse**0.5:.4f} MAE {tr_mae:.4f} | "
              f"val RMSE {va_mse**0.5:.4f} MAE {va_mae:.4f}")

        va_rmse = va_mse ** 0.5
        if va_rmse < best_rmse - 1e-6:
            best_rmse, best_epoch, wait = va_rmse, epoch, 0
            best_state = copy.deepcopy(model.state_dict())
        else:
            wait += 1
            if wait >= PATIENCE:
                print(f"Early stopping di epoch {epoch}")
                break

    model.load_state_dict(best_state)
    torch.save(model[0].state_dict(), MODELS_DIR / "vision_head2_reg.pth")

    # --- Report ---
    va_mse, va_mae = _evaluate(model, Xva, yva, criterion)
    base_rmse = float(torch.sqrt(torch.mean((yva - train_mean) ** 2)).item())
    print("\n=== Head-2 (Pawpularity regressor) ===")
    print(f"Baseline val RMSE (predict mean={train_mean:.4f}): {base_rmse:.4f}")
    print(f"Best val    RMSE: {va_mse**0.5:.4f}, MAE: {va_mae:.4f} (epoch {best_epoch})")
    print(f"Improvement : {va_mse**0.5 - base_rmse:+.4f}")
    print(f"Val label std: {yva.std().item():.4f}")
    print(f"Saved: {MODELS_DIR / 'vision_head2_reg.pth'}")


if __name__ == "__main__":
    main()
