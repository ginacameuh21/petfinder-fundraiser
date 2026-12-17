"""F2-3 Phase 5 — Gabungkan backbone + 2 head menjadi PawFundVisionModel.

Output: models/vision_mobilenetv3.pth (full state_dict).
"""
from __future__ import annotations

import sys
from pathlib import Path

import torch
import torch.nn as nn

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from ml_model.vision.backbone import FEATURE_DIM, get_backbone

MODELS_DIR = PROJECT_ROOT / "models"


class PawFundVisionModel(nn.Module):
    """Satu backbone MobileNetV3-small (frozen) + dua head linear (576→1)."""

    def __init__(self, backbone: nn.Module):
        super().__init__()
        self.backbone = backbone
        self.head_condition = nn.Linear(FEATURE_DIM, 1)
        self.head_appeal = nn.Linear(FEATURE_DIM, 1)

    def forward(self, x: torch.Tensor) -> dict:
        with torch.no_grad():
            features = self.backbone.features(x)
            features = self.backbone.avgpool(features)
            features = torch.flatten(features, 1)
        p_condition_logit = self.head_condition(features)
        appeal_logit = self.head_appeal(features)
        return {
            "p_condition_logit": p_condition_logit.squeeze(-1),
            "appeal_logit": appeal_logit.squeeze(-1),
            "p_condition": torch.sigmoid(p_condition_logit).squeeze(-1),
            "visual_appeal": torch.sigmoid(appeal_logit).squeeze(-1),
        }


def _load_head_state(path: Path) -> dict:
    sd = torch.load(path, map_location="cpu", weights_only=True)
    if "0.weight" in sd:  # layout Sequential(Linear, Sigmoid)
        sd = {"weight": sd["0.weight"], "bias": sd["0.bias"]}
    return sd


def main() -> None:
    model = PawFundVisionModel(get_backbone())
    model.head_condition.load_state_dict(_load_head_state(MODELS_DIR / "vision_head1_cls.pth"))
    model.head_appeal.load_state_dict(_load_head_state(MODELS_DIR / "vision_head2_reg.pth"))
    model.eval()

    out_path = MODELS_DIR / "vision_mobilenetv3.pth"
    torch.save(model.state_dict(), out_path)
    size_mb = out_path.stat().st_size / 1e6
    print(f"Saved: {out_path} ({size_mb:.2f} MB)")

    keys = list(model.state_dict().keys())
    print(f"Total keys: {len(keys)}")
    print(f"First keys: {keys[:6]}")
    print(f"head keys : {[k for k in keys if k.startswith('head')]}")


if __name__ == "__main__":
    main()
