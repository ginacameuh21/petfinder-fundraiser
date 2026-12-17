"""ScoringService — singleton model loader + scoring orchestration.

Dimuat sekali saat startup FastAPI (lifespan) lalu dipakai ulang per request
(architecture §4.2: satu MobileNetV3 + satu TF-IDF/LogReg set).
"""

from __future__ import annotations

import logging
from pathlib import Path

from ml_model.inference import TextModel, VisionModel, predict_combined

logger = logging.getLogger(__name__)


class ScoringService:
    def __init__(self, vision_model: VisionModel, text_model: TextModel):
        self.vision_model = vision_model
        self.text_model = text_model

    @classmethod
    def load(cls, model_dir: Path = Path("models")) -> "ScoringService":
        """Muat kedua model sekali. Raise FileNotFoundError bila artefak hilang."""
        model_dir = Path(model_dir)
        vision_path = model_dir / "vision_mobilenetv3_ft.pth"
        vec_path = model_dir / "tfidf_vectorizer.pkl"
        urgency_path = model_dir / "text_urgency_cls.pkl"
        tone_path = model_dir / "text_tone_cls.pkl"

        for p in (vision_path, vec_path, urgency_path, tone_path):
            if not p.exists():
                raise FileNotFoundError(f"Model file missing: {p}")

        vision = VisionModel(model_path=str(vision_path))
        text = TextModel(
            vec_path=str(vec_path),
            urgency_path=str(urgency_path),
            tone_path=str(tone_path),
        )
        logger.info("ScoringService: models loaded successfully")
        return cls(vision, text)

    def score_pet(
        self,
        image_path: str,
        story: str,
        age_months: int = None,
        medical_condition: str = "healthy",
        days_in_shelter: int = 0,
    ) -> dict:
        """Score satu hewan. Mengembalikan urgency_score, emotional_appeal,
        confidence, urgency_label, is_indicative (via ml_model.inference)."""
        return predict_combined(
            image_path=image_path,
            story=story,
            age_months=age_months,
            medical_condition=medical_condition,
            days_in_shelter=days_in_shelter,
            vision_model=self.vision_model,
            text_model=self.text_model,
        )
