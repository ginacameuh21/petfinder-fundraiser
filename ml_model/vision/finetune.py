"""F2-3b Step 1 — Partial fine-tune model: unfreeze last N conv blocks + 2 heads."""
from __future__ import annotations

import torch
import torch.nn as nn
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

FEATURE_DIM = 576


class PawFundVisionFinetune(nn.Module):
    """MobileNetV3-small dengan `unfreeze_last_n_blocks` blok terakhir dibuka + 2 head.

    MobileNetV3-small punya 13 feature block (0..12). Buka block terakhir (11, 12)
    untuk partial fine-tune; sisanya tetap frozen (pretrained ImageNet).
    """

    def __init__(self, unfreeze_last_n_blocks: int = 2):
        super().__init__()
        self.backbone = mobilenet_v3_small(
            weights=MobileNet_V3_Small_Weights.IMAGENET1K_V1
        )

        # Freeze seluruh features terlebih dahulu.
        for p in self.backbone.features.parameters():
            p.requires_grad = False

        # Buka `unfreeze_last_n_blocks` blok terakhir.
        n_blocks = len(self.backbone.features)
        unfreeze_from = n_blocks - unfreeze_last_n_blocks
        for i in range(unfreeze_from, n_blocks):
            for p in self.backbone.features[i].parameters():
                p.requires_grad = True

        self.head_condition = nn.Linear(FEATURE_DIM, 1)
        self.head_appeal = nn.Linear(FEATURE_DIM, 1)

    def forward(self, x: torch.Tensor) -> dict:
        features = self.backbone.features(x)
        features = self.backbone.avgpool(features)
        features = torch.flatten(features, 1)
        return {
            "p_condition_logit": self.head_condition(features).squeeze(-1),
            "appeal_logit": self.head_appeal(features).squeeze(-1),
        }
