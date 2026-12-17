"""Unified inference module for PawFund: vision + text + meta -> scores.

Spec sources:
- docs/spec.md §5  (score definitions: urgency_score, emotional_appeal, confidence)
- docs/architecture.md §4.2 (ML module contract)

Vision signal = MobileNetV3-small partial fine-tune (F2-3b): head-1 binary classifier
[healthy, at_risk] -> p_condition = P(at_risk); head-2 regressor -> visual_appeal.
Text signal = TF-IDF + LogReg (F2-4): urgency 3-class + tone binary.
"""
from __future__ import annotations

import logging
from pathlib import Path

import joblib
import numpy as np
import torch
from PIL import Image

from ml_model.vision.finetune import PawFundVisionFinetune
from ml_model.vision.preprocess import get_eval_transforms, load_image

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_VISION_MODEL = PROJECT_ROOT / "models" / "vision_mobilenetv3_ft.pth"
DEFAULT_VEC = PROJECT_ROOT / "models" / "tfidf_vectorizer.pkl"
DEFAULT_URGENCY = PROJECT_ROOT / "models" / "text_urgency_cls.pkl"
DEFAULT_TONE = PROJECT_ROOT / "models" / "text_tone_cls.pkl"


class VisionModel:
    """MobileNetV3-small (partial FT) multi-head wrapper: classifier + regressor."""

    def __init__(self, model_path=None):
        self.device = torch.device("cpu")
        self.model = PawFundVisionFinetune(unfreeze_last_n_blocks=2)
        state = torch.load(
            model_path or DEFAULT_VISION_MODEL,
            map_location=self.device,
            weights_only=True,
        )
        missing, unexpected = self.model.load_state_dict(state, strict=False)
        if missing or unexpected:
            logger.warning(
                "Vision state_dict mismatch: %d missing, %d unexpected",
                len(missing), len(unexpected),
            )
        self.model.eval()
        self.transforms = get_eval_transforms()

    @torch.no_grad()
    def predict(self, image_path: str) -> dict:
        """Return {p_condition, visual_appeal, p_max}."""
        img = load_image(image_path, transform=self.transforms)
        if img is None:
            return {
                "p_condition": None,
                "visual_appeal": None,
                "p_max": 0.5,  # uninformative
                "error": "image_load_failed",
            }

        out = self.model(img.unsqueeze(0).to(self.device))
        p_condition = torch.sigmoid(out["p_condition_logit"]).item()
        visual_appeal = torch.sigmoid(out["appeal_logit"]).item()
        return {
            "p_condition": p_condition,          # P(at_risk)
            "visual_appeal": visual_appeal,      # 0..1
            "p_max": max(p_condition, 1.0 - p_condition),
        }


class TextModel:
    """TF-IDF + LogReg: urgency (3-class) + tone (binary). Contract per architecture §4.2."""

    def __init__(self, vec_path=None, urgency_path=None, tone_path=None):
        self.vec = joblib.load(vec_path or DEFAULT_VEC)
        self.urgency_cls = joblib.load(urgency_path or DEFAULT_URGENCY)
        self.tone_cls = joblib.load(tone_path or DEFAULT_TONE)

    def predict(self, story: str) -> dict:
        """Return {p_urgent, p_positive, p_max, urgency_label, tone_label}."""
        from ml_model.text.pipeline import transform_texts

        if not story or len(story.strip()) < 5:
            return {
                "p_urgent": 0.5,
                "p_positive": 0.5,
                "p_max": 0.5,
                "urgency_label": "medium",
                "tone_label": None,
                "error": "story_too_short",
            }

        X = transform_texts(self.vec, [story])

        # --- Urgency (3-class) --- spec §5.1: text_urgency = P(high) + 0.5 * P(medium)
        urg_proba = self.urgency_cls.predict_proba(X)[0]
        urg_classes = list(self.urgency_cls.classes_)
        p_high = float(urg_proba[urg_classes.index("high")]) if "high" in urg_classes else 0.0
        p_medium = float(urg_proba[urg_classes.index("medium")]) if "medium" in urg_classes else 0.0
        p_urgent = p_high + 0.5 * p_medium
        urgency_label = str(urg_classes[int(np.argmax(urg_proba))])

        # --- Tone (binary) --- P(positive)
        tone_proba = self.tone_cls.predict_proba(X)[0]
        tone_classes = list(self.tone_cls.classes_)
        pos_idx = tone_classes.index(True) if True in tone_classes else int(np.argmax(tone_classes))
        p_positive = float(tone_proba[pos_idx])
        tone_label = bool(tone_classes[int(np.argmax(tone_proba))])

        return {
            "p_urgent": round(p_urgent, 4),
            "p_positive": round(p_positive, 4),
            "p_max": round(max(p_urgent, p_positive), 4),
            "urgency_label": urgency_label,
            "tone_label": tone_label,
        }


def meta_urgency_rule(age_months, medical_condition, days_in_shelter) -> float:
    """spec §5.1 meta_urgency formula (0..1)."""
    condition_score = {"healthy": 0.2, "injured": 0.6, "critical": 1.0}.get(
        medical_condition or "healthy", 0.2
    )
    shelter_score = min((days_in_shelter or 0) / 30.0, 1.0)
    age = age_months if age_months is not None else 12
    age_score = 1.0 if age < 6 else (0.7 if age < 12 else 0.3)
    return 0.5 * condition_score + 0.3 * shelter_score + 0.2 * age_score


def availability_factor_rule(story: str, image_resolution) -> float:
    """spec §5.3 availability_factor formula (0..1)."""
    has_long_story = len((story or "").split()) >= 20
    has_high_res = (
        image_resolution is not None
        and image_resolution[0] >= 400
        and image_resolution[1] >= 400
    )
    if has_long_story and has_high_res:
        return 1.0
    if has_long_story or has_high_res:
        return 0.7
    return 0.4


def _neutral_if_none(value, default: float = 0.5) -> float:
    """Missing signal -> neutral value."""
    return default if value is None else float(value)


def compute_scores(
    vision_out: dict,
    text_out: dict,
    meta: dict,
    image_resolution=None,
    story: str = "",
) -> dict:
    """Combine vision + text + meta -> urgency_score, emotional_appeal, confidence.

    spec §5.1: urgency = w1*visual + w2*text + w3*meta  (w = 0.35, 0.40, 0.25)
    spec §5.2: appeal  = a1*visual_appeal + a2*text_appeal  (a = 0.55, 0.45)
    spec §5.3: confidence = mean(p_max_vision, p_max_text) * availability_factor
    """
    w1, w2, w3 = 0.35, 0.40, 0.25
    a1, a2 = 0.55, 0.45

    visual_urgency = _neutral_if_none(vision_out.get("p_condition"))
    text_urgency = _neutral_if_none(text_out.get("p_urgent"))
    meta_urg = meta_urgency_rule(
        meta.get("age_months"),
        meta.get("medical_condition"),
        meta.get("days_in_shelter"),
    )

    urgency_raw = w1 * visual_urgency + w2 * text_urgency + w3 * meta_urg
    urgency_score = round(min(max(urgency_raw, 0.0), 1.0) * 100, 2)

    visual_appeal = _neutral_if_none(vision_out.get("visual_appeal"))
    text_appeal = _neutral_if_none(text_out.get("p_positive"))
    appeal_raw = a1 * visual_appeal + a2 * text_appeal
    emotional_appeal = round(min(max(appeal_raw, 0.0), 1.0) * 100, 2)

    p_max_vision = _neutral_if_none(vision_out.get("p_max"))
    p_max_text = _neutral_if_none(text_out.get("p_max"))
    avail = availability_factor_rule(story, image_resolution)
    confidence = round((p_max_vision + p_max_text) / 2 * avail, 4)

    if urgency_score >= 75:
        urgency_label = "Critical"
    elif urgency_score >= 50:
        urgency_label = "High"
    elif urgency_score >= 25:
        urgency_label = "Medium"
    else:
        urgency_label = "Low"

    return {
        "urgency_score": urgency_score,
        "emotional_appeal": emotional_appeal,
        "confidence": confidence,
        "urgency_label": urgency_label,
        "is_indicative": confidence < 0.60,
    }


def predict_combined(
    image_path: str,
    story: str,
    age_months: int = None,
    medical_condition: str = "healthy",
    days_in_shelter: int = 0,
    vision_model: VisionModel = None,
    text_model: TextModel = None,
) -> dict:
    """End-to-end prediction: image + story + meta -> all scores.

    Pass pre-loaded `vision_model`/`text_model` singletons in production; loading
    fresh models on every call is slow.
    """
    if vision_model is None:
        vision_model = VisionModel()
    if text_model is None:
        text_model = TextModel()

    try:
        with Image.open(image_path) as im:
            image_resolution = im.size  # (W, H)
    except Exception:
        image_resolution = None

    vision_out = vision_model.predict(image_path)
    text_out = text_model.predict(story)

    meta = {
        "age_months": age_months,
        "medical_condition": medical_condition,
        "days_in_shelter": days_in_shelter,
    }

    scores = compute_scores(vision_out, text_out, meta, image_resolution, story)
    scores["debug"] = {
        "vision": vision_out,
        "text": text_out,
        "meta": meta,
        "weights_used": {"w": [0.35, 0.40, 0.25], "a": [0.55, 0.45]},
    }
    return scores
