"""F2-3 Phase 1 — MobileNetV3-small backbone (frozen) untuk PawFund vision.

Backbone di-load dari torchvision dengan bobot pretrained ImageNet (IMAGENET1K_V1),
di-freeze, lalu dipakai sebagai ekstraktor fitur 576-dim (head-only training).
"""
from __future__ import annotations

import torch
import torch.nn as nn
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

FEATURE_DIM = 576  # MobileNetV3-small (bukan 1024 — itu large)


def get_backbone(freeze: bool = True) -> nn.Module:
    """Return MobileNetV3-small dengan `.features` + `.avgpool` accessible."""
    try:
        model = mobilenet_v3_small(weights=MobileNet_V3_Small_Weights.IMAGENET1K_V1)
        print("Backbone: MobileNetV3-small (pretrained IMAGENET1K_V1)")
    except Exception as exc:  # offline / download gagal → pipeline tetap jalan
        print(f"WARNING: gagal load bobot pretrained ({exc}); fallback random init")
        model = mobilenet_v3_small(weights=None)
    model.eval()
    if freeze:
        for param in model.parameters():
            param.requires_grad = False
    return model


def extract_features(backbone: nn.Module, x: torch.Tensor) -> torch.Tensor:
    """Forward batch gambar (B, 3, 224, 224) → fitur (B, 576) via no_grad."""
    with torch.no_grad():
        feats = backbone.features(x)
        feats = backbone.avgpool(feats)
        feats = torch.flatten(feats, 1)
    return feats


if __name__ == "__main__":
    model = get_backbone()
    dummy = torch.randn(2, 3, 224, 224)
    features = extract_features(model, dummy)
    print(f"Feature dim: {tuple(features.shape)}")
    assert tuple(features.shape) == (2, FEATURE_DIM), features.shape
