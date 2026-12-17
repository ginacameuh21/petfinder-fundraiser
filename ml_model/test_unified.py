"""F2-5 — End-to-end smoke test for unified inference (vision + text + meta)."""
from __future__ import annotations

import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from ml_model.inference import TextModel, VisionModel, predict_combined

UPLOADS = PROJECT_ROOT / "data" / "uploads"

# Load models once (singletons) — reused across scenarios.
vision_model = VisionModel()
text_model = TextModel()

# Scenario 1: healthy, low urgency, happy story
result1 = predict_combined(
    image_path=str(UPLOADS / "milo.jpg"),
    story="Milo is a healthy, playful cat who loves to chase toys and nap in sunny spots. " * 2,
    age_months=12,
    medical_condition="healthy",
    days_in_shelter=5,
    vision_model=vision_model,
    text_model=text_model,
)
print("Scenario 1 (healthy, low urgency):")
print(f"  urgency_score={result1['urgency_score']} ({result1['urgency_label']})")
print(f"  emotional_appeal={result1['emotional_appeal']}")
print(f"  confidence={result1['confidence']} (indicative={result1['is_indicative']})")

# Scenario 2: critical, urgent story
result2 = predict_combined(
    image_path=str(UPLOADS / "rocky.jpg"),
    story="Rocky urgently needs surgery after an accident. His condition is critical and we need help immediately to save his life. Please help!",
    age_months=3,
    medical_condition="critical",
    days_in_shelter=45,
    vision_model=vision_model,
    text_model=text_model,
)
print("\nScenario 2 (critical, high urgency):")
print(f"  urgency_score={result2['urgency_score']} ({result2['urgency_label']})")
print(f"  emotional_appeal={result2['emotional_appeal']}")
print(f"  confidence={result2['confidence']}")

# Scenario 3: missing signals (short story)
result3 = predict_combined(
    image_path=str(UPLOADS / "bella.jpg"),
    story="Cute dog.",
    age_months=24,
    medical_condition="healthy",
    days_in_shelter=2,
    vision_model=vision_model,
    text_model=text_model,
)
print("\nScenario 3 (short story, low confidence expected):")
print(f"  urgency_score={result3['urgency_score']} ({result3['urgency_label']})")
print(f"  confidence={result3['confidence']} (indicative={result3['is_indicative']})")

# Range checks
assert 0 <= result1["urgency_score"] <= 100
assert 0 <= result1["emotional_appeal"] <= 100
assert 0 <= result1["confidence"] <= 1
assert result2["urgency_score"] > result1["urgency_score"], "critical should score higher than healthy"
print("\nOK: all range checks passed")
print(f"OK: Scenario 2 urgency ({result2['urgency_score']}) > Scenario 1 ({result1['urgency_score']}) — ordering correct")

# Timing: single end-to-end prediction (models already loaded)
t0 = time.perf_counter()
_ = predict_combined(
    image_path=str(UPLOADS / "coco.jpg"),
    story="Coco is a friendly pup looking for a forever home. " * 3,
    age_months=8,
    medical_condition="injured",
    days_in_shelter=10,
    vision_model=vision_model,
    text_model=text_model,
)
elapsed_ms = (time.perf_counter() - t0) * 1000
print(f"\nInference timing (single prediction, models loaded): {elapsed_ms:.1f} ms")
