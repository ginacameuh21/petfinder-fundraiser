"""Analisis distribusi kedua dataset untuk menentukan strategi hybrid."""
import pandas as pd
from pathlib import Path

PROJECT_ROOT = Path.cwd()
ADOPTION_DIR = PROJECT_ROOT / "petfinder-adoption-prediction"
PAW_DIR = PROJECT_ROOT / "petfinder-pawpularity-score"

# Path yang benar (Adoption train.csv di subfolder train/)
ADOPTION_TRAIN_CSV = ADOPTION_DIR / "train" / "train.csv"
PAW_TRAIN_CSV = PAW_DIR / "train.csv"

print(f"PROJECT_ROOT: {PROJECT_ROOT}")
print(f"Adoption train.csv: {ADOPTION_TRAIN_CSV}")
print(f"  exists: {ADOPTION_TRAIN_CSV.exists()}")
print(f"Pawpularity train.csv: {PAW_TRAIN_CSV}")
print(f"  exists: {PAW_TRAIN_CSV.exists()}")
print()

# ============================================================================
print("=" * 70)
print("ADOPTION PREDICTION — train.csv")
print("=" * 70)

df_adopt = pd.read_csv(ADOPTION_TRAIN_CSV)
print(f"\nTotal rows: {len(df_adopt)}")
print(f"Columns ({len(df_adopt.columns)}): {list(df_adopt.columns)}")

print("\n--- Health distribution (TARGET untuk head-1 classifier) ---")
print(df_adopt["Health"].value_counts(dropna=False).sort_index())
print("\nPersentase:")
print((df_adopt["Health"].value_counts(normalize=True) * 100).round(2).sort_index())
print("\nMapping: 0=Not Specified, 1=Healthy, 2=Minor Injury, 3=Serious Injury")

print("\n--- AdoptionSpeed distribution ---")
print(df_adopt["AdoptionSpeed"].value_counts().sort_index())

print("\n--- Health × Type cross-tab ---")
print(pd.crosstab(df_adopt["Health"], df_adopt["Type"], margins=True))
print("Type: 1=Dog, 2=Cat")

print("\n--- Description stats ---")
descs = df_adopt["Description"].dropna()
print(f"Non-null descriptions: {len(descs)} ({len(descs)/len(df_adopt)*100:.1f}%)")
print(f"Avg length: {descs.str.len().mean():.1f} chars")
print("\nSample 3 descriptions:")
for d in descs.head(3):
    print(f"  - {str(d)[:150]}...")

print("\n--- PhotoAmt stats ---")
print(df_adopt["PhotoAmt"].describe())
print(f"Pets with >=1 photo: {(df_adopt['PhotoAmt'] >= 1).sum()}")

# ============================================================================
print("\n" + "=" * 70)
print("PAWPULARITY — train.csv")
print("=" * 70)

df_paw = pd.read_csv(PAW_TRAIN_CSV)
print(f"\nTotal rows: {len(df_paw)}")
print(f"Columns ({len(df_paw.columns)}): {list(df_paw.columns)}")
print("\n--- Pawpularity score distribution ---")
print(df_paw["Pawpularity"].describe())
print("\nHistogram (bins):")
print(pd.cut(df_paw["Pawpularity"], bins=[0, 20, 40, 60, 80, 100]).value_counts().sort_index())

# ============================================================================
print("\n" + "=" * 70)
print("IMAGE COUNTS + HEALTH=3 WITH IMAGES")
print("=" * 70)

for name, path in [
    ("Adoption train_images", ADOPTION_DIR / "train_images"),
    ("Pawpularity train", PAW_DIR / "train"),
]:
    if path.exists():
        imgs = list(path.glob("*.jpg"))
        print(f"\n{name}: {len(imgs)} jpg files")
        if imgs:
            print(f"  Sample: {[f.name for f in imgs[:2]]}")
    else:
        print(f"\n⚠️ {name}: NOT FOUND at {path}")

# Cek Health=3 WITH images (paling penting untuk strategi)
adopt_img_dir = ADOPTION_DIR / "train_images"
if adopt_img_dir.exists():
    adopt_imgs = list(adopt_img_dir.glob("*.jpg"))
    if adopt_imgs:
        pet_ids_with_img = set(f.stem.split("-")[0] for f in adopt_imgs)
        print(f"\nAdoption unique PetIDs with images: {len(pet_ids_with_img)}")
        
        for health_val, health_name in [(1, "Healthy"), (2, "Injured"), (3, "Critical")]:
            ids = set(df_adopt[df_adopt["Health"] == health_val]["PetID"])
            with_img = ids & pet_ids_with_img
            print(f"\nHealth={health_val} ({health_name}):")
            print(f"  Total in CSV: {len(ids)}")
            print(f"  WITH images:  {len(with_img)}")

# Overlap check
print("\n" + "=" * 70)
print("OVERLAP CHECK")
print("=" * 70)
adopt_ids = set(df_adopt["PetID"])
paw_ids = set(df_paw["Id"])
print(f"Adoption PetIDs: {len(adopt_ids)}")
print(f"Pawpularity IDs: {len(paw_ids)}")
print(f"Overlap (should be 0): {len(adopt_ids & paw_ids)}")