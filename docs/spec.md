# PawFund — Functional Specification (Tahap 1)

> **Proyek:** Micro-Donation Matching Engine untuk hackathon *PetFinder.my — AI Fur Good*
> **Nama produk:** PawFund
> **Versi dokumen:** 1.1
> **Status:** Terimplementasi (F0–F7 selesai; deploy = Plan C — satu app Streamlit)

---

## 1. Ringkasan Produk

PawFund adalah *micro-donation matching engine* yang menghubungkan **shelter hewan** dengan
**donatur** melalui dua kemampuan inti:

1. **AI Scoring** — Shelter mengunggah foto + cerita hewan. Sistem memprediksi dua skor:
   `urgency_score` dan `emotional_appeal`, beserta `confidence` dari model.
2. **Matching & Micro-Donation** — Donatur melihat rekomendasi hewan yang paling sesuai minatnya,
   lalu menyumbang mikro (RM1–RM5) yang dicatat pada **ledger**.

Fitur opsional (simulasi, **bukan uang nyata**) mencakup **donasi Bitcoin dummy** dan
**simulasi escrow**.

### Prinsip Non-Fungsional (Wajib)
- **100% inferensi lokal** — semua model berjalan di CPU, tanpa API berbayar/pihak ketiga saat runtime.
- **Reproducible** — model ringan: MobileNetV3 (vision) + TF-IDF + Logistic Regression (teks).
- **Tanpa uang nyata** — seluruh alur pembayaran bersifat simulasi dan diberi label jelas di UI.

---

## 2. Struktur Folder yang Dirujuk

Semua artefak kode mengikuti struktur yang **sudah ada**:

```
petfinder-fundraiser/
├── backend/     # FastAPI: routes, services, db, schemas
├── frontend/    # Streamlit: halaman shelter & donatur
├── ml_model/    # Training & inference (vision + teks)
├── data/        # Dataset mentah & hasil preprocessing
├── models/      # Artefak model terkompilasi (*.pth / *.pkl)
├── docs/        # Dokumen ini
└── tests/       # Unit & integration test
```

---

## 3. Daftar Fitur

### 3.1 MVP (Must Have)

| ID    | Fitur | Deskripsi | Aktor |
|-------|-------|-----------|-------|
| F-01  | Upload hewan | Shelter mengunggah foto (JPG/PNG) + cerita + metadata (nama, jenis, usia, kondisi medis, target dana). | Shelter |
| F-02  | AI Scoring otomatis | Setelah upload, sistem memprediksi `urgency_score`, `emotional_appeal`, dan `confidence` secara lokal. | Sistem |
| F-03  | Katalog hewan | Daftar hewan dengan filter (jenis, lokasi, rentang skor) dan pengurutan. | Donatur |
| F-04  | Rekomendasi personal | Menampilkan hewan yang paling cocok berdasarkan preferensi donatur (jenis, penyebab, skor). | Donatur |
| F-05  | Micro-donation | Donasi RM1–RM5 yang disimpan sebagai entri ledger. | Donatur |
| F-06  | Ledger & progres | Pencatatan transaksi dan progres `raised_amount / target_amount` per hewan. | Sistem |
| F-07  | Profil donatur | Registrasi sederhana + preferensi donasi. | Donatur |

### 3.2 Opsional (Simulasi)

| ID    | Fitur | Deskripsi | Aktor |
|-------|-------|-----------|-------|
| O-01  | Donasi Bitcoin (dummy) | Membuat alamat BTC dummy + transaksi berstatus `pending`; tidak ada uang nyata. | Donatur |
| O-02  | Simulasi Escrow | Transaksi bergerak dari `held` → `released` setelah target tercapai / diverifikasi. | Sistem |
| O-03  | Dashboard shelter | Ringkasan total dana, jumlah donatur, status escrow per hewan. | Shelter |
| O-04  | Re-score manual | Shelter dapat memicu ulang scoring (mis. cerita diperbarui). | Shelter |

> **Catatan:** O-01 dan O-02 hanya ditampilkan bila *feature flag* `ENABLE_SIMULATION=true` aktif.

---

## 4. Alur Pengguna

### 4.1 Alur Shelter

```
[Login/Kelola Shelter]
        │
        ▼
[Isi form hewan: foto + cerita + metadata]
        │
        ▼
[POST /api/pets] ──► [Backend simpan record (status=available)]
        │
        ▼
[ML Inference lokal: vision + teks] ──► urgency_score, emotional_appeal, confidence
        │
        ▼
[Skor tersimpan & hewan tampil di katalog]
        │
        ▼
[Dashboard shelter: pantau raised_amount & status escrow donasi]
```

Langkah:
1. Shelter mengisi data hewan; foto diunggah sebagai `multipart/form-data`.
2. Backend menyimpan record dengan skor awal `NULL`, lalu memanggil modul ML.
3. Modul ML mengembalikan skor; backend menyimpan `score_version` dan `updated_at`.
4. Hewan muncul di katalog dengan label urgensi (mis. *Critical / High / Medium / Low*).
5. Shelter memantau donasi dan status escrow.

### 4.2 Alur Donatur

```
[Login/Registrasi donatur + preferensi]
        │
        ▼
[GET /api/recommendations?donor_id=...]
        │
        ▼
[Lihat daftar hewan rekomendasi (urut skor kecocokan)]
        │
        ▼
[Pilih nominal mikro RM1–RM5] ──► [POST /api/donations]
        │                                   │
        │                                   ▼
        │                     [Ledger: status=pending → confirmed]
        │                                   │
        │                                   ▼
        │                (opsional) [Escrow: held → released]
        │                                   │
        ▼                                   ▼
[Lihat konfirmasi + progres dana] ◄── [raised_amount diperbarui]
```

Langkah:
1. Donatur mendaftar dan mengisi preferensi (jenis hewan, jenis penyebab: medis/darurat/umum).
2. Sistem menampilkan rekomendasi terurut berdasarkan skor kecocokan.
3. Donatur memilih nominal RM1–RM5 dan metode (wallet simulasi / BTC dummy).
4. Transaksi dicatat pada ledger; `raised_amount` hewan bertambah (mode escrow: saat `released`).
5. Donatur melihat konfirmasi dan progres dana.

---

## 5. Definisi Skor

Ketiga skor diproduksi oleh modul ML lokal. Semua skor **deterministik untuk input identik**
pada versi model yang sama.

### 5.1 `urgency_score`

| Aspek | Definisi |
|-------|----------|
| **Rentang** | `0`–`100` (float) |
| **Arti** | Tingkat urgensi kebutuhan hewan. Semakin tinggi, semakin mendesak dibutuhkan dana. |
| **Label** | `0–24` Low, `25–49` Medium, `50–74` High, `75–100` Critical |
| **Sumber sinyal** | Visual (kondisi fisik hewan) + teks (kata kunci darurat) + metadata terstruktur |

**Cara menghitung (hibrida rule-based + ML):**

Sinyal visual berasal dari **MobileNetV3 multi-head** (lihat §5.2):
head-1 adalah **classifier BINARY** `[healthy, at_risk]`.

```
# --- Sinyal visual (head-1: binary classifier) ---
p_condition    = P(at_risk)                     # single float 0..1
visual_urgency = p_condition

# --- Sinyal teks (TF-IDF + Logistic Regression, 3 kelas low/medium/high) ---
text_urgency   = P(high) + 0.5 * P(medium)      # urgensi tertimbang dari teks
# (Ini formula continuous probability-weighted — BUKAN hard argmax.
#  Contoh: model outputs P(low)=0.10, P(medium)=0.45, P(high)=0.45 →
#  text_urgency = 0.45 + 0.5*0.45 = 0.675. Ini lebih informative dibanding
#  argmax-label mapping karena captures model uncertainty.)

# --- Sinyal metadata (rule-based, rumus di bawah) ---
meta_urgency   = meta_urgency(age_months, medical_condition, days_in_shelter)

urgency_raw   = w1*visual_urgency + w2*text_urgency + w3*meta_urgency
urgency_score = round(clip(urgency_raw, 0, 1) * 100, 2)
```

- Bobot awal (dapat dikalibrasi via `ml_model/config.py`): `w1=0.35`, `w2=0.40`, `w3=0.25`.
- `p_condition` = probabilitas kelas `at_risk` dari classifier visual biner
  (model **classifier**, bukan regressor).

**Catatan adaptasi dataset:** Dataset *Adoption Prediction* berisi 96.6% hewan sehat, 3.2%
injured, dan hanya **0.23% (34 sampel) critical**. Karena 34 sampel terlalu sedikit untuk
melatih classifier 3 kelas yang reliabel, head-1 memakai **binary classifier** `[healthy, at_risk]`.
Label "critical" diturunkan via **rule-based keyword heuristic** dari kolom `Description`
(lihat architecture.md §4.3) — **bukan** langsung output classifier. Label "Critical" pada tabel
di atas adalah hasil *threshold* `urgency_score`, bukan kelas model.

**Rumus `meta_urgency` (0..1):**

```python
def meta_urgency(age_months, medical_condition, days_in_shelter):
    condition_score = {"healthy": 0.2, "injured": 0.6, "critical": 1.0}[medical_condition]
    shelter_score   = min(days_in_shelter / 30, 1.0)          # 0 hari → 0.0 ; ≥30 hari → 1.0
    age_score       = 1.0 if age_months < 6 else (0.7 if age_months < 12 else 0.3)
    return 0.5 * condition_score + 0.3 * shelter_score + 0.2 * age_score
```

### 5.2 `emotional_appeal`

| Aspek | Definisi |
|-------|----------|
| **Rentang** | `0`–`100` (float) |
| **Arti** | Daya tarik emosional hewan di mata donatur (kelucuan, ekspresi, nada cerita). |
| **Label** | `0–24 Low`, `25–49 Fair`, `50–74 Good`, `75–100 High` |
| **Sumber sinyal** | Visual (ekspresi/estetika) + teks (nada emosional/positif) |

**Cara menghitung:**

```
visual_appeal = head2_regressor(foto)   # MobileNetV3 head-2: regressor → skor (0..1)
text_appeal   = P(positive)             # classifier biner teks (0..1)

appeal_raw = a1*visual_appeal + a2*text_appeal
emotional_appeal = round(clip(appeal_raw, 0, 1) * 100, 2)
```

- Bobot awal: `a1=0.55`, `a2=0.45`.
- `visual_appeal` dihasilkan oleh **head-2 (regressor)** dari model MobileNetV3 **yang sama**
  dengan head-1 classifier di §5.1 — arsitektur **multi-head, satu backbone** (lihat architecture.md §4.2).
  Jadi hanya ada **satu** model vision, satu kali training (shared backbone), satu kali loading.
- `urgency_score` dan `emotional_appeal` **independen** — hewan bisa sangat mendesak namun
  kurang menonjol secara emosional, atau sebaliknya.

### 5.3 `confidence`

| Aspek | Definisi |
|-------|----------|
| **Rentang** | `0.0`–`1.0` (float) |
| **Arti** | Tingkat keyakinan sistem terhadap skor yang diprediksi. |
| **Label** | `<0.60` Rendah, `0.60–0.79` Sedang, `≥0.80` Tinggi |

**Cara menghitung:**

```
confidence = mean(p_max_vision, p_max_text) * availability_factor
```

- `p_max_vision` = probabilitas kelas tertinggi pada **classifier visual binari**:
  `max(p_condition, 1 - p_condition)` where `p_condition = P(at_risk)`.
  *(p_max_vision memakai formulasi binari karena head-1 classifier bersifat binari
  `[healthy, at_risk]` per §5.1.)*
- `p_max_text` = probabilitas tertinggi pada dua output model teks biner:
  `max(P(urgent), P(positive))`.
- Rumus ini menghasilkan rentang teoretis `0.0`–`1.0` penuh (lebih intuitif untuk writeup).

**Rumus `availability_factor` (0..1):**

```python
def availability_factor(story, image_resolution):
    has_long_story = len(story.split()) >= 20
    has_high_res   = image_resolution[0] >= 400 and image_resolution[1] >= 400
    if has_long_story and has_high_res:
        return 1.0
    if has_long_story or has_high_res:
        return 0.7
    return 0.4
```

- `availability_factor` menurunkan confidence bila sinyal tidak lengkap
  (cerita `< 20` kata dan/atau foto resolusi `< 400×400`).
- **Aturan tampilan:** bila `confidence < 0.60`, UI menandai "skor indikatif" dan
  shelter disarankan melengkapi cerita/foto.
- **Range realistis:** karena `availability_factor ≥ 0.4`, nilai confidence yang mungkin
  berada di rentang **`0.4`–`1.0`**.

### 5.4 Skor Kecocokan (`match_score`) — untuk Rekomendasi

Digunakan oleh `GET /api/recommendations` (bukan disimpan permanen di DB).

| Aspek | Definisi |
|-------|----------|
| **Rentang** | `0`–`1` (float) |
| **Arti** | Kecocokan hewan dengan preferensi donatur. |

```
match_score = 0.35*pref_species + 0.25*pref_cause
            + 0.25*(urgency_score/100) + 0.15*(emotional_appeal/100)
```

- `pref_species` = 1 jika jenis hewan cocok preferensi, jika tidak 0.
- `pref_cause` = 1 jika kategori penyebab cocok (mis. `critical` ↔ "kasus darurat"), jika tidak 0.
- Jika donatur belum mengisi preferensi, bobot preferensi diabaikan dan sisanya dinormalisasi.

---

## 6. Money Flow & Who Pays

Section ini menjawab rubrik *Impact & Viability*: **siapa yang membayar, bagaimana uang sampai
ke shelter, hook pembayaran/sponsor mana yang disimulasikan, dan mengapa donatur mau membayar.**

### 6.1 Aktor & Peran

| Aktor | Peran | Menerima/Membayar |
|-------|-------|-------------------|
| **Donatur** | Pembayar micro-donation | Membayar `RM1`–`RM5` per transaksi |
| **PetFinder.my** | Aggregator + pengumpul donasi; menyalurkan ke shelter | Memegang dana sementara; mengambil **platform fee 5%** untuk operasional |
| **Shelter** | Penerima akhir dana | Menerima **95%** dari total donasi |
| **Payment Gateway** | Hook pembayaran (disimulasikan) | Titik masuk dana donatur |
| **Escrow (opsional)** | Menahan dana hingga target/verifikasi | Menentukan kapan dana dilepas ke shelter |

### 6.2 Alur Uang (Real-world, referensi)

```
Donatur ──► Payment Gateway ──► PetFinder.my Trust Account ──► Shelter (setelah verifikasi)
                                        │
                                        └──► Platform fee 5% (operasional PetFinder.my)
```

- Dana ditahan di *trust account* PetFinder.my sampai target tercapai / kasus diverifikasi.
- PetFinder.my berperan sebagai **platform + fee collector**, bukan penerima manfaat akhir.

### 6.3 Alur Uang (Simulasi — PawFund)

| Komponen | Perilaku di PawFund |
|----------|---------------------|
| `payment_method='wallet'` | Simulasi payment gateway — **tidak ada uang nyata** |
| `ESCROW_MODE=true` | Dana "held" hingga target tercapai / shelter melepas (lihat architecture §5) |
| `payment_method='btc_sim'` | Alamat BTC dummy, status `pending` — **tidak ada BTC nyata** |
| Platform fee 5% | **Disimulasikan** sebagai perhitungan tampilan (`net_to_shelter = 0.95 * amount`), tidak ada transfer nyata |

> Semua nominal adalah simulasi. UI wajib menampilkan banner **"SIMULASI — bukan uang nyata"**.

### 6.4 Kenapa Donatur Mau Membayar

- **Micro-commitment** — RM1–RM5 = komitmen rendah, frekuensi tinggi; hambatan masuk kecil.
- **Transparansi progres** — `raised_amount / target_amount` terlihat langsung per hewan.
- **AI matching** — `match_score` memberi alasan personal: "hewan ini cocok dengan preferensi Anda".
- **Gamifikasi escrow** — "dana dilepas setelah target tercapai" memicu rasa pencapaian kolektif.
- **Social proof** — jumlah donatur & total terkumpul ditampilkan di tiap halaman hewan.

### 6.5 Yang Disimulasikan vs Real

| Komponen | Status |
|----------|--------|
| Payment gateway (wallet) | ✅ Simulasi |
| BTC deposit | ✅ Simulasi (dummy address) |
| Escrow (`held → released`) | ✅ Simulasi (state machine saja, tanpa transfer nyata) |
| Platform fee 5% | ✅ Simulasi (perhitungan tampilan) |
| ML scoring (`urgency_score`, `emotional_appeal`, `confidence`) | ❌ Real (model lokal) |
| Ledger (SQLite) | ❌ Real |

---

## 7. Batasan & Asumsi

| # | Batasan |
|---|---------|
| B1 | Format foto: JPG/PNG, maks 5 MB. |
| B2 | Panjang cerita: 20–2000 karakter. |
| B3 | Nominal micro-donation dibatasi `RM1.00`–`RM5.00` per transaksi. |
| B4 | Tidak ada integrasi pembayaran nyata; semua status pembayaran adalah simulasi. |
| B5 | Satu hewan hanya dimiliki satu shelter (relasi sederhana via `shelter_name`). |
| B6 | Semua waktu disimpan UTC dalam format ISO-8601 teks (SQLite). |

---

## 8. Definisi "Selesai" (Definition of Done)

- Semua fitur MVP (F-01 … F-07) berfungsi end-to-end melalui Streamlit.
- Skor ML dihasilkan lokal dan tersimpan; tidak ada panggilan API berbayar.
- Ledger konsisten: `raised_amount` = jumlah donasi berstatus **final**, di mana
  **final = `released` bila `ESCROW_MODE=true`**, atau **`confirmed` bila `ESCROW_MODE=false`**.
- Fitur opsional ter-gate di balik `ENABLE_SIMULATION` dan diberi label "SIMULASI".
- Test di `tests/` hijau untuk jalur kritis (upload → skor → donasi → ledger).
