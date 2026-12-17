"""F2-2 — Stratified train/val/test splits untuk dataset vision hybrid + teks.

Sesuai docs/architecture.md §4.4:
- Adoption   (3.497) → 70/15/15 stratified by `condition_binary`
- Pawpularity (2.000) → 70/15/15 stratified by `pawpularity_bin`
- Text       (2.001) → 80/20   stratified by `urgency_label`
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

SEED = 42
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SUBSET_DIR = PROJECT_ROOT / "data" / "processed" / "subsets"
OUT_DIR = PROJECT_ROOT / "data" / "processed" / "splits"

ADOPTION_SUBSET = SUBSET_DIR / "adoption_subset.csv"
PAW_SUBSET = SUBSET_DIR / "pawpularity_subset.csv"
TEXT_SUBSET = SUBSET_DIR / "text_samples.csv"


def _split_70_15_15(df: pd.DataFrame, strat_col: str):
    train, temp = train_test_split(
        df, test_size=0.30, stratify=df[strat_col], random_state=SEED
    )
    val, test = train_test_split(
        temp, test_size=0.5, stratify=temp[strat_col], random_state=SEED
    )
    return train, val, test


def _split_80_20(df: pd.DataFrame, strat_col: str):
    train, test = train_test_split(
        df, test_size=0.20, stratify=df[strat_col], random_state=SEED
    )
    return train, test


def _dist(series: pd.Series) -> dict:
    return {str(k): int(v) for k, v in series.value_counts().sort_index().items()}


def _assert_no_overlap(id_col: str, splits: dict) -> dict:
    names = list(splits.keys())
    ids = {n: set(splits[n][id_col]) for n in names}
    report = {}
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            inter = ids[a] & ids[b]
            report[f"{a}∩{b}"] = len(inter)
            assert not inter, f"Overlap {a}∩{b} = {len(inter)} (harus 0)"
    return report


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # --- Adoption (stratified by condition_binary) ---
    adopt = pd.read_csv(ADOPTION_SUBSET)
    a_train, a_val, a_test = _split_70_15_15(adopt, "condition_binary")
    for name, part in (("train", a_train), ("val", a_val), ("test", a_test)):
        part = part.copy()
        part["split"] = name
        part.to_csv(OUT_DIR / f"adoption_{name}.csv", index=False)
    adopt_ov = _assert_no_overlap(
        "PetID", {"train": a_train, "val": a_val, "test": a_test}
    )

    # --- Pawpularity (stratified by pawpularity_bin) ---
    paw = pd.read_csv(PAW_SUBSET)
    p_train, p_val, p_test = _split_70_15_15(paw, "pawpularity_bin")
    for name, part in (("train", p_train), ("val", p_val), ("test", p_test)):
        part = part.copy()
        part["split"] = name
        part.to_csv(OUT_DIR / f"pawpularity_{name}.csv", index=False)
    paw_ov = _assert_no_overlap(
        "Id", {"train": p_train, "val": p_val, "test": p_test}
    )

    # --- Text (stratified by urgency_label) ---
    text = pd.read_csv(TEXT_SUBSET)
    t_train, t_test = _split_80_20(text, "urgency_label")
    for name, part in (("train", t_train), ("test", t_test)):
        part = part.copy()
        part["split"] = name
        part.to_csv(OUT_DIR / f"text_{name}.csv", index=False)
    text_ov = _assert_no_overlap("source_pet_id", {"train": t_train, "test": t_test})

    # --- Stats ---
    stats = {
        "seed": SEED,
        "adoption": {
            "train": len(a_train),
            "val": len(a_val),
            "test": len(a_test),
            "condition_binary_dist": {
                "train": _dist(a_train["condition_binary"]),
                "val": _dist(a_val["condition_binary"]),
                "test": _dist(a_test["condition_binary"]),
            },
            "overlap": adopt_ov,
        },
        "pawpularity": {
            "train": len(p_train),
            "val": len(p_val),
            "test": len(p_test),
            "bin_dist": {
                "train": _dist(p_train["pawpularity_bin"]),
                "val": _dist(p_val["pawpularity_bin"]),
                "test": _dist(p_test["pawpularity_bin"]),
            },
            "overlap": paw_ov,
        },
        "text": {
            "train": len(t_train),
            "test": len(t_test),
            "urgency_dist": {
                "train": _dist(t_train["urgency_label"]),
                "test": _dist(t_test["urgency_label"]),
            },
            "tone_dist": {
                "train": _dist(t_train["positive_tone"]),
                "test": _dist(t_test["positive_tone"]),
            },
            "overlap": text_ov,
        },
    }
    with open(OUT_DIR / "stats.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2)

    print("Splits created:")
    print(f"  adoption   : train={len(a_train)} / val={len(a_val)} / test={len(a_test)}")
    print(f"  pawpularity: train={len(p_train)} / val={len(p_val)} / test={len(p_test)}")
    print(f"  text       : train={len(t_train)} / test={len(t_test)}")
    print(f"  adoption condition_binary train: {_dist(a_train['condition_binary'])}")
    print(f"  pawpularity bin train          : {_dist(p_train['pawpularity_bin'])}")
    print(f"  text urgency train             : {_dist(t_train['urgency_label'])}")
    print(f"  text tone train                : {_dist(t_train['positive_tone'])}")
    print(f"  overlap adoption   : {adopt_ov}")
    print(f"  overlap pawpularity: {paw_ov}")
    print(f"  overlap text       : {text_ov}")
    print(f"  stats.json -> {OUT_DIR / 'stats.json'}")


if __name__ == "__main__":
    main()
