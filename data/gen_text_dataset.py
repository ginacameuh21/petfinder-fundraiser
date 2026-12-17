"""F2-1 — Text dataset dari deskripsi REAL Adoption Prediction (bukan sintetis).

Label urgency (3 kelas) di-*derive* dari kolom `Health` + keyword pada `Description`.
`positive_tone` di-*derive* dari keyword sentimen sederhana.

Output:
  data/processed/subsets/text_samples.csv
  kolom: text, urgency_label, positive_tone, source_pet_id

Heuristic — bukan ground truth. Lihat docs/architecture.md §4.3.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

SEED = 42
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ADOPTION_TRAIN_CSV = PROJECT_ROOT / "petfinder-adoption-prediction" / "train" / "train.csv"
OUT_DIR = PROJECT_ROOT / "data" / "processed" / "subsets"
OUT_PATH = OUT_DIR / "text_samples.csv"

N_PER_CLASS = 667  # ~2000 total

CRITICAL_KEYWORDS = [
    "surgery", "emergency", "critical", "accident",
    "life-threatening", "urgent", "amputated", "dialysis",
]
INJURED_KEYWORDS = [
    "injured", "wound", "sick", "ill", "treatment",
    "disease", "suffering", "trapped",
]
POSITIVE_WORDS = [
    "happy", "playful", "friendly", "loving", "gentle", "cuddly", "sweet",
    "healthy", "adopted", "affectionate", "good", "fun", "loves", "energetic",
    "calm", "trained", "adorable", "kind",
]
NEGATIVE_WORDS = [
    "sad", "abused", "injured", "sick", "afraid", "abandoned", "neglected",
    "scared", "suffering", "pain", "wound", "hungry", "emergency", "critical",
    "hurt", "trapped", "ill", "disease", "dying",
]


def derive_urgency(health: int, description: str) -> str:
    desc = str(description).lower()
    has_critical = any(kw in desc for kw in CRITICAL_KEYWORDS)
    has_injured = any(kw in desc for kw in INJURED_KEYWORDS)
    if health == 3 or has_critical:
        return "high"
    if health == 2 or has_injured:
        return "medium"
    return "low"


def derive_tone(description: str) -> bool:
    desc = str(description).lower()
    pos = sum(1 for w in POSITIVE_WORDS if w in desc)
    neg = sum(1 for w in NEGATIVE_WORDS if w in desc)
    return pos >= neg


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(ADOPTION_TRAIN_CSV)
    df["Description"] = df["Description"].fillna("").astype(str)
    df = df[df["Description"].str.strip().str.len() >= 20].copy()

    df["urgency_label"] = [
        derive_urgency(h, d) for h, d in zip(df["Health"], df["Description"])
    ]
    df["positive_tone"] = df["Description"].apply(derive_tone)

    print(f"Kandidat (Description >= 20 char): {len(df)}")
    print(f"  urgency pra-sampling: {df['urgency_label'].value_counts().to_dict()}")

    parts = []
    for label in ["low", "medium", "high"]:
        grp = df[df["urgency_label"] == label]
        n = min(N_PER_CLASS, len(grp))
        parts.append(grp.sample(n=n, random_state=SEED))
    out = pd.concat(parts).sample(frac=1.0, random_state=SEED).reset_index(drop=True)
    out = out[["Description", "urgency_label", "positive_tone", "PetID"]].rename(
        columns={"Description": "text", "PetID": "source_pet_id"}
    )
    out.to_csv(OUT_PATH, index=False)

    print(f"Text subset terpilih: {len(out)}")
    print(f"  urgency: {out['urgency_label'].value_counts().to_dict()}")
    print(f"  tone: {out['positive_tone'].value_counts().to_dict()}")
    print(f"  -> {OUT_PATH}")


if __name__ == "__main__":
    main()
