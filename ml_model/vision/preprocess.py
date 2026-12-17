"""Image transforms for MobileNetV3-small training & inference."""
from __future__ import annotations

import logging
from pathlib import Path

from PIL import Image, UnidentifiedImageError
from torchvision import transforms

logger = logging.getLogger(__name__)

IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]


def get_train_transforms():
    return transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(224),
        transforms.RandomHorizontalFlip(p=0.5),
        transforms.ToTensor(),
        transforms.Normalize(
            mean=IMAGENET_MEAN,
            std=IMAGENET_STD,
        ),
    ])


def get_eval_transforms():
    return transforms.Compose([
        transforms.Resize(256),
        transforms.CenterCrop(224),
        transforms.ToTensor(),
        transforms.Normalize(
            mean=IMAGENET_MEAN,
            std=IMAGENET_STD,
        ),
    ])


def load_image(path, transform=None):
    """Load a PIL image, apply `transform`, return a tensor (or PIL image if no transform).

    Returns None (with a logged warning) for missing or corrupted images so callers
    can skip bad samples without crashing a training/eval loop.
    """
    try:
        with Image.open(path) as img:
            img = img.convert("RGB")
            if transform is not None:
                return transform(img)
            return img
    except FileNotFoundError:
        logger.warning("Image not found: %s", path)
    except (UnidentifiedImageError, OSError) as exc:
        logger.warning("Corrupted/unreadable image %s: %s", path, exc)
    return None
