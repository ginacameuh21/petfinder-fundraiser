"""Combined text model inference for PawFund (F2-4 Step 4)."""
from __future__ import annotations

import joblib
import numpy as np

from ml_model.text.pipeline import clean_text, transform_texts


class PawFundTextModel:
    """TF-IDF + LogReg: urgency (3-class) + tone (binary)."""

    def __init__(self, vec_path, urgency_path, tone_path):
        self.vec = joblib.load(vec_path)
        self.urgency_cls = joblib.load(urgency_path)
        self.tone_cls = joblib.load(tone_path)

    def predict(self, text: str) -> dict:
        """Return urgency + tone predictions."""
        X = transform_texts(self.vec, [text])

        # Urgency (3-class)
        urgency_proba = self.urgency_cls.predict_proba(X)[0]
        urgency_idx = int(np.argmax(urgency_proba))
        urgency_label = self.urgency_cls.classes_[urgency_idx]
        p_urgent = urgency_proba[urgency_idx]

        # Tone (binary)
        tone_proba = self.tone_cls.predict_proba(X)[0]
        tone_idx = int(np.argmax(tone_proba))
        tone_label = bool(self.tone_cls.classes_[tone_idx])
        p_positive = tone_proba[self.tone_cls.classes_ == True][0]  # noqa: E712

        # Map urgency_label -> urgency score (0..1)
        urgency_map = {"low": 0.2, "medium": 0.6, "high": 1.0}
        urgency_score = urgency_map[str(urgency_label)]

        return {
            "urgency_label": str(urgency_label),
            "urgency_score": urgency_score,  # 0..1
            "urgency_proba": float(p_urgent),
            "tone_label": tone_label,
            "positive_tone": float(p_positive),
            "p_max": float(max(p_urgent, max(tone_proba))),
        }
