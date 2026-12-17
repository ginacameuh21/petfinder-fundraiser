"""F2-4 Step 5 — Smoke test combined text inference."""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from ml_model.text.inference import PawFundTextModel

model = PawFundTextModel(
    vec_path=PROJECT_ROOT / "models" / "tfidf_vectorizer.pkl",
    urgency_path=PROJECT_ROOT / "models" / "text_urgency_cls.pkl",
    tone_path=PROJECT_ROOT / "models" / "text_tone_cls.pkl",
)

samples = [
    ("This sweet cat loves to play with yarn and needs a loving home.", "low"),
    ("Bella was rescued from the street last week and needs medical checkup.", "medium"),
    ("Rocky is in critical condition after a car accident, needs urgent surgery.", "high"),
    ("Urgent! Minta sesiapa yang boleh tolong...", "high"),
]

matches = 0
for text, expected in samples:
    result = model.predict(text)
    ok = result["urgency_label"] == expected
    matches += int(ok)
    print(f"[{expected}->{result['urgency_label']}] {'OK' if ok else 'MISS'} {text[:60]}")
    print(f"  urgency_score={result['urgency_score']:.2f}, "
          f"tone={result['tone_label']}, p_max={result['p_max']:.3f}")

print(f"\nMatched {matches}/{len(samples)} expected urgency classes")
