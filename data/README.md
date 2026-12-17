# Data — PawFund

Folder ini menampung dataset mentah, subset terpilih, dan aset runtime yang dipakai
pipeline ML + seed aplikasi. Semua angka di bawah dihasilkan oleh script di folder ini
(lihat **Cara regenerate**).

> **Ringkas:** strategi dataset = **hybrid** — head-1 vision (classifier biner) dilatih dari
> *Adoption Prediction*, head-2 vision (regressor `visual_appeal`) + label teks dari
> *Pawpularity* dan *Description* asli. Lihat `docs/architecture.md` §4.3.

---

## 1. Sumber dataset

| Dataset | Lokasi lokal | Dipakai untuk |
|---------|--------------|---------------|
| **PetFinder.my Adoption Prediction** (2019) | `petfinder-adoption-prediction/` — `train/train.csv` (14.993 baris), `train_images/` (58.311 jpg) | head-1 classifier (kolom `Health`), dataset teks (kolom `Description`) |
| **PetFinder.my Pawpularity** (2021) | `petfinder-pawpularity-score/` — `train.csv` (9.912 baris), `train/` (9.912 jpg) | head-2 regressor `visual_appeal` (kolom `Pawpularity`) |

Kedua dataset adalah *starter data opsional* resmi dari kompetisi sebelumnya di halaman
hackathon *PetFinder.my — AI Fur Good*. Folder dataset mentah **di-*ignore* Git**
(terlalu besar) — lihat `.gitignore`.

> **Catatan akuisisi:** Kaggle API tidak tersedia di lingkungan ini (tanpa
> `~/.kaggle/kaggle.json`), sehingga kedua dataset dipakai dari salinan lokal yang **sudah
> ada** di root proyek. Tidak ada unduhan ulang.

---

## 2. Mengapa strategi hybrid + classifier biner

Distribusi kolom `Health` (Adoption Prediction) sangat timpang:

| Value | Arti | Jumlah | Persentase |
|-------|------|--------|-----------|
| 1 | Healthy | 14.478 | 96.57% |
| 2 | Minor injury | 481 | 3.21% |
| 3 | Serious injury | 34 | **0.23%** |

**Masalah:** `Health=3` hanya **34 sampel** → mustahil melatih classifier 3 kelas
`[healthy, injured, critical]` yang reliabel (macro-F1 kelas `critical` akan sangat noisy,
oversampling berisiko overfit). Ini **bukan bug dataset** — mayoritas hewan yang diadopsi memang sehat.

**Keputusan:**
1. **head-1 = classifier BINARY** `[healthy, at_risk]` (`at_risk` = `Health ∈ {2,3}`),
   `class_weight='balanced'` untuk menangani rasio ~28:1.
2. Label **`critical` diturunkan rule-based** dari keyword `Description` (surgery/emergency/
   accident/…) di runtime — **bukan** dilatih. Didokumentasikan sebagai *heuristic*, bukan diagnosis medis.
3. **head-2 = regressor** `visual_appeal` dari skor Pawpularity (0–100 → ÷100).

**Rasional subset selection:**
- Adoption ~3.000 healthy + ~500 at_risk (semua yang ada) → ~3.500 (cukup untuk 70/15/15 + `class_weight`).
- Pawpularity ~2.000 disampling **stratified per bin skor** (<20/20-40/40-60/60-80/80-100)
  agar regressor melihat seluruh rentang, bukan hanya ekor rendah.
- Dataset teks ~2.000 dari `Description` **asli** (bukan sintetis) — label urgency & tone diturunkan heuristik.

---

## 3. Isi folder

```
data/
├── README.md                     # dokumen ini
├── seed.py                       # seed 5 pets + 2 donors (F1)
├── select_subsets.py             # F2-1: pilih subset Adoption + Pawpularity
├── gen_text_dataset.py           # F2-1: bangun subset teks dari Description
├── gen_dummy_images.py           # F2-1: 5 gambar placeholder untuk seed
├── processed/subsets/
│   ├── adoption_subset.csv       # ~3.5k baris (head-1 + teks)
│   ├── pawpularity_subset.csv    # ~2k baris (head-2)
│   └── text_samples.csv          # ~2k baris (classifier teks)
└── uploads/                      # foto runtime; 5 dummy seed IKUT di-commit
    ├── milo.jpg  bella.jpg  rocky.jpg  coco.jpg  shadow.jpg
```

---

## 4. Distribusi kelas (hasil script)

**`adoption_subset.csv`** — 3.497 baris
- `condition_binary`: `healthy` = 3.000, `at_risk` = 497
- `derived_condition` (rule-based, runtime): `healthy` = 1.985, `injured` = 1.275, `critical` = 237

**`pawpularity_subset.csv`** — 2.000 baris (stratified)
- Bin: `<20` = 400, `20-40` = 400, `40-60` = 400, `60-80` = 400, `80-100` = 400
- Mean skor subset = 50.15 (artefak sampling seimbang; mean dataset penuh ≈ 38, *skew* ke rendah)

**`text_samples.csv`** — 2.001 baris
- `urgency_label`: `low` = 667, `medium` = 667, `high` = 667
- `positive_tone`: `True` = 1.741, `False` = 260

**`uploads/`** — 5 dummy 400×400 (placeholder ilustrasi kepala hewan; menggantikan TODO O1).

---

## 5. Limitasi (wajib di writeup)

1. `Health=3` (critical) hanya 34 sampel → **tidak** bisa melatih classifier 3 kelas.
2. Label `critical`/`injured`/`high` yang di-*derive* dari keyword adalah **heuristic**,
   bukan ground truth medis maupun anotasi manusia.
3. `positive_tone` dari keyword sederhana → timpang (1.741 : 260); bukan model sentimen terlatih.
4. Subset Pawpularity di-*stratify* → mean 50 (bukan mean asli 38) demi cakupan rentang.
5. Dataset berasal dari 2019/2021 — tidak menggambarkan kondisi PetFinder.my saat ini.
6. Semua metrik model nanti = **"proof-of-pipeline"**, bukan estimasi performa dunia-nyata
   (lihat `docs/architecture.md` §4.4).

---

## 6. Cara regenerate

```bash
# dari root proyek, dengan .venv aktif
python data/select_subsets.py      # -> processed/subsets/adoption_subset.csv, pawpularity_subset.csv
python data/gen_text_dataset.py    # -> processed/subsets/text_samples.csv
python data/gen_dummy_images.py    # -> uploads/{milo,bella,rocky,coco,shadow}.jpg
```

Semua script **deterministik** (`SEED = 42`) dan **idempotent** (menimpa output yang sama).
Prasyarat: `petfinder-adoption-prediction/` dan `petfinder-pawpularity-score/` ada di root proyek.
