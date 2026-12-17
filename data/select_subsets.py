"""F2-1 — Subset selection untuk dataset vision hybrid.

Sumber:
  - Adoption Prediction : petfinder-adoption-prediction/train/train.csv  (+ train_images/)
      head-1 classifier -> label biner dari kolom `Health` (healthy vs at_risk)
  - Pawpularity         : petfinder-pawpularity-score/train.csv          (+ train/)
      head-2 regressor  -> skor `Pawpularity` sebagai visual_appeal

Output:
  data/processed/subsets/adoption_subset.csv     (~3000 healthy + ~500 at_risk)
  data/processed/subsets/pawpularity_subset.csv  (~2000, stratified per bin skor)

Tidak menyalin gambar — CSV hanya mereferensikan path folder asli.
Lihat docs/architecture.md §4.3.
"""
from __future__ import annotations

import random
from pathlib import Path

import pandas as pd

SEED = 42
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ADOPTION_DIR = PROJECT_ROOT / "petfinder-adoption-prediction"
PAW_DIR = PROJECT_ROOT / "petfinder-pawpularity-score"
ADOPTION_TRAIN_CSV = ADOPTION_DIR / "train" / "train.csv"
ADOPTION_IMG_DIR = ADOPTION_DIR / "train_images"
PAW_TRAIN_CSV = PAW_DIR / "train.csv"
PAW_IMG_DIR = PAW_DIR / "train"
OUT_DIR = PROJECT_ROOT / "data" / "processed" / "subsets"

N_HEALTHY = 3000
N_AT_RISK = 500
N_PAW = 2000

CRITICAL_KEYWORDS = [
    "surgery", "emergency", "critical", "accident",
    "life-threatening", "urgent", "amputated", "dialysis",
]
INJURED_KEYWORDS = [
    "injured", "wound", "sick", "ill", "treatment",
    "disease", "suffering", "trapped",
]


def derive_condition(health: int, description: str) -> str:
    """Rule-based: derived_condition (runtime label). Heuristic, bukan ground truth medis."""
    desc = str(description).lower()
    has_critical = any(kw in desc for kw in CRITICAL_KEYWORDS)
    has_injured = any(kw in desc for kw in INJURED_KEYWORDS)
    if health == 3 or has_critical:
        return "critical"
    if health == 2 or has_injured:
        return "injured"
    return "healthy"


def paw_bin(score: float) -> str:
    """Label bin skor Pawpularity untuk stratifikasi."""
    if score < 20:
        return "<20"
    if score < 40:
        return "20-40"
    if score < 60:
        return "40-60"
    if score < 80:
        return "60-80"
    return "80-100"


def _select_adoption(rng: random.Random) -> pd.DataFrame:
    df = pd.read_csv(ADOPTION_TRAIN_CSV)
    df["Description"] = df["Description"].fillna("")

    # Hanya Health 1/2/3 (0 = Not Specified -> dikeluarkan dari classifier subset).
    df = df[df["Health"].isin([1, 2, 3])].copy()

    pet_ids_with_img = {f.stem.split("-")[0] for f in ADOPTION_IMG_DIR.glob("*.jpg")}
    df = df[df["PetID"].isin(pet_ids_with_img)].copy()

    df["condition_binary"] = df["Health"].apply(lambda h: "healthy" if h == 1 else "at_risk")
    df["derived_condition"] = [
        derive_condition(h, d) for h, d in zip(df["Health"], df["Description"])
    ]
    df["filename_first_img"] = df["PetID"].astype(str) + "-1.jpg"

    print(f"  Adoption kandidat (Health 1/2/3 + ada gambar): {len(df)}")
    print(f"    condition_binary: {df['condition_binary'].value_counts().to_dict()}")
    print(f"    derived_condition: {df['derived_condition'].value_counts().to_dict()}")

    healthy = df[df["condition_binary"] == "healthy"]
    at_risk = df[df["condition_binary"] == "at_risk"]

    n_h = min(N_HEALTHY, len(healthy))
    n_a = min(N_AT_RISK, len(at_risk))
    sel_h = healthy.sample(n=n_h, random_state=SEED)
    sel_a = at_risk.sample(n=n_a, random_state=SEED)

    out = pd.concat([sel_h, sel_a]).sample(frac=1.0, random_state=SEED).reset_index(drop=True)
    out = out[
        ["PetID", "filename_first_img", "condition_binary", "derived_condition",
         "Description", "Health", "AdoptionSpeed"]
    ].rename(columns={"Description": "description", "Health": "health",
                      "AdoptionSpeed": "adoption_speed"})
    print(f"  Adoption subset terpilih: {len(out)} "
          f"(healthy={n_h}, at_risk={n_a})")
    return out


def _select_pawpularity(rng: random.Random) -> pd.DataFrame:
    df = pd.read_csv(PAW_TRAIN_CSV)
    ids_with_img = {f.stem for f in PAW_IMG_DIR.glob("*.jpg")}
    df = df[df["Id"].isin(ids_with_img)].copy()
    df["pawpularity_bin"] = df["Pawpularity"].apply(paw_bin)
    df["filename"] = df["Id"].astype(str) + ".jpg"

    # Stratified per bin: alokasi proporsional lalu minimal 1 per bin.
    per_bin = max(1, N_PAW // df["pawpularity_bin"].nunique())
    parts = [
        grp.sample(n=min(per_bin, len(grp)), random_state=SEED)
        for _, grp in df.groupby("pawpularity_bin")
    ]
    out = pd.concat(parts)
    # Top-up acak bila kurang dari N_PAW.
    if len(out) < N_PAW:
        remaining = df.drop(index=out.index)
        extra = remaining.sample(n=min(N_PAW - len(out), len(remaining)), random_state=SEED)
        out = pd.concat([out, extra])
    out = out.sample(frac=1.0, random_state=SEED).reset_index(drop=True)
    out = out[["Id", "filename", "Pawpularity", "pawpularity_bin"]].rename(
        columns={"Pawpularity": "pawpularity_score"}
    )
    print(f"  Pawpularity subset terpilih: {len(out)}")
    print(f"    per bin: {out['pawpularity_bin'].value_counts().to_dict()}")
    return out


def main() -> None:
    rng = random.Random(SEED)
    random.seed(SEED)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("== Select Adoption subset ==")
    adopt = _select_adoption(rng)
    adopt_path = OUT_DIR / "adoption_subset.csv"
    adopt.to_csv(adopt_path, index=False)
    print(f"  -> {adopt_path}")

    print("== Select Pawpularity subset ==")
    paw = _select_pawpularity(rng)
    paw_path = OUT_DIR / "pawpularity_subset.csv"
    paw.to_csv(paw_path, index=False)
    print(f"  -> {paw_path}")

    print("\nSelesai.")


if __name__ == "__main__":
    main()
