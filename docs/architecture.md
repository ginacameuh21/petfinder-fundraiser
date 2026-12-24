# PawFund — Technical Architecture (Tahap 1)

> **Versi dokumen:** 1.1 · **Status:** Terimplementasi (F0–F7 selesai; deploy = Plan C)
> Backend: **FastAPI** · Frontend: **Streamlit** · DB: **SQLite** · ML: **MobileNetV3 + TF-IDF/LogReg** (CPU-only)

---

## 1. Gambaran Arsitektur

```
┌────────────────────────┐  in-process (default)    ┌──────────────────────────────┐
│  Streamlit (frontend/) │ ──────────────────────► │  FastAPI (backend/)          │
│  - Halaman Shelter     │ ◄────────────────────── │  - Routers (pets, donors,    │
│  - Halaman Donatur     │                         │    donations, recommend, btc)│
└────────────────────────┘                         │  - Services (scoring, escrow)│
                                                   │  - Schemas (Pydantic)        │
                                                   └───────┬───────────────┬──────┘
                                                           │               │
                                        ┌──────────────────▼──┐   ┌────────▼─────────┐
                                        │ ml_model/ (infer)   │   │ SQLite (data/)   │
                                        │ - vision (MobileNet)│   │ pawfund.db       │
                                        │ - text (TF-IDF+LR)  │   └──────────────────┘
                                        │ - models/ (*.pth)   │
                                        └─────────────────────┘
```

**Prinsip:** Frontend tidak pernah memuat model ML; seluruh inferensi terjadi di proses backend
(in-process, CPU). **Mode default (Plan C):** Streamlit memanggil FastAPI **in-process** di dalam
proses yang sama (backend dijalankan sebagai bagian dari app Streamlit) → cukup **satu platform**.
**Mode opsional:** bila `PAWFUND_API_URL` diset, Streamlit berbicara dengan FastAPI via **HTTP**
(dipakai untuk pengembangan lokal dengan backend terpisah). Lihat §11.

### 1.1 Tanggung Jawab Modul

| Modul | Tanggung jawab |
|-------|----------------|
| `frontend/` | UI Streamlit: form upload, katalog, rekomendasi, donasi, dashboard. |
| `backend/` | Orkestrasi: validasi, scoring, ledger, escrow, BTC sim, akses DB. |
| `ml_model/` | Definisi arsitektur model, pipeline training, dan fungsi inference. |
| `models/` | Artefak terkompilasi: `vision_mobilenetv3_ft.pth`, `tfidf_vectorizer.pkl`, `text_urgency_cls.pkl`, `text_tone_cls.pkl`. |
| `data/` | `pawfund.db`, dataset mentah (`data/raw/`, di-ignore), dan hasil preprocessing. |
| `tests/` | Test unit & integrasi. |

---

## 2. Skema Database SQLite

**File:** `data/pawfund.db` · **Akses:** via SQLAlchemy / `sqlite3` dengan mode WAL.
Semua timestamp = teks ISO-8601 UTC. Foreign key diaktifkan (`PRAGMA foreign_keys=ON`).

### 2.1 Tabel `pets`

| Kolom | Tipe | Constraint | Keterangan |
|-------|------|------------|-----------|
| `id` | INTEGER | PK AUTOINCREMENT | ID hewan |
| `name` | TEXT | NOT NULL | Nama hewan |
| `species` | TEXT | NOT NULL, CHECK IN ('dog','cat','other') | Jenis |
| `breed` | TEXT | NULL | Ras |
| `age_months` | INTEGER | NULL, CHECK >= 0 | Usia (bulan) |
| `gender` | TEXT | CHECK IN ('male','female','unknown') DEFAULT 'unknown' | |
| `location` | TEXT | NULL | Lokasi shelter |
| `story` | TEXT | NOT NULL, CHECK(length 20..2000) | Cerita hewan |
| `photo_path` | TEXT | NOT NULL | Path relatif foto |
| `shelter_name` | TEXT | NOT NULL | Nama shelter (pemilik) |
| `shelter_contact` | TEXT | NULL | Kontak |
| `medical_condition` | TEXT | CHECK IN ('healthy','injured','critical') DEFAULT 'healthy' | |
| `days_in_shelter` | INTEGER | DEFAULT 0, CHECK >= 0 | Lama di shelter (**unit: hari / days**) |
| `target_amount` | REAL | DEFAULT 0, CHECK >= 0 | Target dana (RM) |
| `raised_amount` | REAL | DEFAULT 0, CHECK >= 0 | Dana terkumpul (RM) |
| `urgency_score` | REAL | NULL, CHECK 0..100 | Skor urgensi |
| `emotional_appeal` | REAL | NULL, CHECK 0..100 | Skor daya tarik emosional |
| `confidence` | REAL | NULL, CHECK 0..1 | Keyakinan model |
| `score_version` | TEXT | NULL | Versi model saat skor dibuat (**format semantik**, mis. `v1.0`, `v1.1`) |
| `status` | TEXT | CHECK IN ('available','funded','closed') DEFAULT 'available' | |
| `created_at` | TEXT | NOT NULL DEFAULT (datetime('now')) | |
| `updated_at` | TEXT | NULL | |

**Index:** `idx_pets_status(status)`, `idx_pets_urgency(urgency_score DESC)`, `idx_pets_species(species)`.

### 2.2 Tabel `donors`

| Kolom | Tipe | Constraint | Keterangan |
|-------|------|------------|-----------|
| `id` | INTEGER | PK AUTOINCREMENT | ID donatur |
| `name` | TEXT | NOT NULL | Nama donatur |
| `email` | TEXT | NOT NULL UNIQUE | Email (login sederhana) |
| `wallet_address` | TEXT | NULL | Alamat wallet simulasi |
| `preferred_species` | TEXT | NULL, CHECK IN ('dog','cat','other','any') | Preferensi jenis |
| `preferred_cause` | TEXT | NULL, CHECK IN ('medical','emergency','general') | Preferensi penyebab |
| `total_donated` | REAL | DEFAULT 0, CHECK >= 0 | Total donasi final (RM) |
| `created_at` | TEXT | NOT NULL DEFAULT (datetime('now')) | |

**Index:** `idx_donors_email(email)` (unik).

### 2.3 Tabel `donations` (Ledger)

| Kolom | Tipe | Constraint | Keterangan |
|-------|------|------------|-----------|
| `id` | INTEGER | PK AUTOINCREMENT | ID transaksi |
| `pet_id` | INTEGER | NOT NULL, FK → pets(id) ON DELETE RESTRICT | |
| `donor_id` | INTEGER | NOT NULL, FK → donors(id) ON DELETE RESTRICT | |
| `amount` | REAL | NOT NULL, CHECK > 0 | Nominal **basis MYR** (hasil konversi bila donatur memakai mata uang asing) |
| `currency` | TEXT | CHECK IN ('MYR','BTC_SIM') DEFAULT 'MYR' | Selalu basis MYR (wallet) atau `BTC_SIM`; nilai asli ada di `original_currency` |
| `original_currency` | TEXT | NULL | Mata uang yang diisi donatur (ISO 4217). `MYR` bila donasi memang RM |
| `original_amount` | REAL | NULL | Nominal asli dalam `original_currency` |
| `fx_rate` | REAL | NULL | Kurs berlaku **saat donasi dibuat**: MYR per 1 unit `original_currency` |
| `payment_method` | TEXT | CHECK IN ('wallet','btc_sim') DEFAULT 'wallet' | |
| `btc_address` | TEXT | NULL | Alamat BTC dummy (jika btc_sim) |
| `tx_hash` | TEXT | NULL, UNIQUE | Hash dummy (idempotency key) |
| `status` | TEXT | CHECK IN ('pending','confirmed','held','released','refunded','failed') DEFAULT 'pending' | Siklus escrow |
| `is_simulated` | INTEGER | DEFAULT 1, CHECK IN (0,1) | Penanda simulasi. **Default `1`** — semua transaksi di MVP adalah simulasi; field ini disiapkan untuk *future-proofing* bila kelak ada pembayaran nyata. |
| `note` | TEXT | NULL | Catatan |
| `created_at` | TEXT | NOT NULL DEFAULT (datetime('now')) | |
| `updated_at` | TEXT | NULL | |

**Batasan bisnis (ditegakkan di service layer):**
- Micro-donation: `1.00 <= amount <= 5.00` untuk `payment_method='wallet'`.
- Donasi multi-mata-uang: `amount`/`currency` yang tersimpan **selalu basis MYR** agar
  ledger & progres konsisten. Bila donatur memilih mata uang asing, nilainya
  dikonversi memakai kurs yang berlaku **saat donasi dibuat** (`fx_rate`); nominal
  asli disimpan di `original_currency`/`original_amount` untuk jejak audit.
- `raised_amount` (pets) dihitung ulang = `SUM(amount)` untuk donasi berstatus final
  (`confirmed`, `held`, `released`) sesuai mode.

**Index:** `idx_donations_pet(pet_id)`, `idx_donations_donor(donor_id)`, `idx_donations_status(status)`.

### 2.4 Traceability versi

| Tabel | Kolom versi | Keterangan |
|-------|-------------|-----------|
| pets | `score_version` | Menandai versi model yang menghasilkan skor. |

**Tanpa CHECK pada nilai REAL** untuk skor agar tidak menggagalkan insert saat kalibrasi;
validasi rentang dilakukan di Pydantic/service.

---

## 3. API Endpoints

**Base URL:** `/api` · **Format:** JSON (`multipart/form-data` untuk upload foto).
**Auth:** sederhana berbasis header `X-Donor-Id` / `X-Shelter-Name` (bukan MVP-auth penuh).

### 3.1 Ringkasan Endpoint

| # | Method | Path | Fungsi |
|---|--------|------|--------|
| E-01 | GET | `/api/health` | Health check |
| E-02 | POST | `/api/pets` | Upload hewan (multipart) + scoring |
| E-03 | GET | `/api/pets` | Katalog hewan (filter & sort) |
| E-04 | GET | `/api/pets/{pet_id}` | Detail hewan |
| E-05 | POST | `/api/pets/{pet_id}/score` | Re-score manual |
| E-06 | POST | `/api/donors` | Registrasi donatur |
| E-07 | GET | `/api/donors/{donor_id}` | Detail donatur |
| E-08 | GET | `/api/recommendations` | Rekomendasi untuk donatur |
| E-09 | POST | `/api/donations` | Buat micro-donation |
| E-10 | GET | `/api/donations` | Daftar donasi (filter) |
| E-11 | GET | `/api/donations/{donation_id}` | Detail donasi |
| E-12 | POST | `/api/donations/{donation_id}/escrow/release` | Escrow → released |
| E-13 | POST | `/api/donations/{donation_id}/escrow/refund` | Escrow → refunded |
| E-14 | POST | `/api/btc/deposit` | Buat deposit BTC dummy (opsional) |
| E-15 | GET | `/api/btc/status/{tx_hash}` | Cek status BTC dummy |
| E-16 | POST | `/api/btc/confirm/{tx_hash}` | Simulasi konfirmasi BTC (dev-only) |

---

### E-01 · `GET /api/health`
- **Response 200:** `{ "status": "ok", "db": "up", "models_loaded": true }`
- **Errors:** `500` bila DB/model gagal dimuat.

---

### E-02 · `POST /api/pets` (multipart/form-data)
- **Request fields:** `name` (str), `species` (enum), `breed?`, `age_months?`, `gender?`,
  `location?`, `story` (str 20–2000), `medical_condition?`, `days_in_shelter?`,
  `target_amount?`, `shelter_name` (str), `shelter_contact?`, `photo` (file: JPG/PNG ≤ 5MB).
- **Response 201 (sukses penuh):**
```json
{
  "id": 12,
  "name": "Milo",
  "species": "cat",
  "urgency_score": 82.5,
  "emotional_appeal": 74.1,
  "confidence": 0.88,
  "urgency_label": "Critical",
  "is_indicative": false,
  "score_version": "v1.0",
  "status": "available",
  "created_at": "2026-12-17T08:00:00Z"
}
```
- **Response 201 (model tidak tersedia — lihat catatan desain):** record **tetap dibuat**, skor `null`, disertai `warning`:
```json
{
  "id": 12,
  "name": "Milo",
  "species": "cat",
  "urgency_score": null,
  "emotional_appeal": null,
  "confidence": null,
  "urgency_label": null,
  "is_indicative": true,
  "score_version": null,
  "status": "available",
  "created_at": "2026-12-17T08:00:00Z",
  "warning": "MODEL_UNAVAILABLE",
  "message": "Pet record created. Scores will be populated when models are available. Re-score via POST /api/pets/12/score"
}
```
- **Errors:** `400` file invalid; `415` tipe file tak didukung; `422` validasi gagal; `429` `RATE_LIMITED`.
- **Catatan desain (menggantikan 503):** resource berhasil dibuat → **selalu `201`**. Kegagalan
  scoring **tidak** mengembalikan `503` (itu melanggar semantik HTTP karena resource sudah tercipta),
  melainkan `warning: MODEL_UNAVAILABLE` di body agar client tetap menerima `id` untuk *re-score* (E-05).

---

### E-03 · `GET /api/pets`
- **Query:** `species?`, `status? (default available)`, `shelter_name?`, `min_urgency?`, `max_urgency?`,
  `location?`, `sort? (urgency_score|emotional_appeal|created_at)`, `order? (asc|desc)`,
  `limit? (default 20, max 100)`, `offset?`.
  - `shelter_name?` diperlukan oleh **dashboard shelter** ("list pets by shelter").
- **Response 200:** `{ "total": 42, "items": [ { ...pet… } ] }`
- **Errors:** `422` parameter tak valid.

---

### E-04 · `GET /api/pets/{pet_id}`
- **Response 200:** objek pet lengkap (termasuk `photo_url`, `raised_amount`, `target_amount`).
- **Errors:** `404` `PET_NOT_FOUND`.

---

### E-05 · `POST /api/pets/{pet_id}/score`
- **Request (opsional):** `{ "story": "teks baru…" }` (untuk memperbarui cerita sebelum re-score).
- **Response 200:** `{ "pet_id": 12, "urgency_score": 80.0, "emotional_appeal": 76.3, "confidence": 0.9, "urgency_label": "Critical", "is_indicative": false, "score_version": "v1.0" }`
- **Errors:** `404` `PET_NOT_FOUND`; `429` `RATE_LIMITED`;
  `503` `MODEL_UNAVAILABLE` (di sini `503` valid karena operasi **hanya** scoring — tidak ada resource baru dibuat).

---

### E-06 · `POST /api/donors`
- **Request body:**
```json
{ "name": "Aisyah", "email": "aisyah@example.com",
  "preferred_species": "cat", "preferred_cause": "medical" }
```
- **Response 201:** `{ "id": 3, "name": "Aisyah", "email": "...", "total_donated": 0, "created_at": "..." }`
- **Errors:** `409` `EMAIL_ALREADY_EXISTS`; `422` validasi gagal.

---

### E-07 · `GET /api/donors/{donor_id}`
- **Response 200:** profil + `total_donated` + `donation_count`.
- **Errors:** `404` `DONOR_NOT_FOUND`.

---

### E-08 · `GET /api/recommendations`
- **Query:** `donor_id` (wajib), `top_k? (default 10, max 50)`, `species?`, `min_urgency?`.
- **Response 200:**
```json
{
  "donor_id": 3,
  "items": [
    { "pet_id": 12, "name": "Milo", "match_score": 0.91,
      "urgency_score": 82.5, "emotional_appeal": 74.1, "reason": "Cocok: kucing + kasus medis" }
  ]
}
```
- **Errors:** `404` `DONOR_NOT_FOUND`; `422` `donor_id` hilang.

---

### E-09 · `POST /api/donations`
- **Request body:**
```json
{ "pet_id": 12, "donor_id": 3, "amount": 5.0, "currency": "MYR",
  "payment_method": "wallet", "note": "semoga cepat sembuh" }
```
- **Aturan:** `amount` dievaluasi dalam `currency` donatur (default `MYR`), lalu
  dikonversi ke MYR memakai kurs saat donasi dibuat. Rentang `1.00 <= amount <= 5.00`
  (wallet) berlaku pada **nilai MYR setelah konversi**. `currency` yang tak dikenal →
  `422 UNSUPPORTED_CURRENCY`.
- **Response 201:** `status` = **state akhir** setelah `LedgerService.on_donation_created()` dipanggil
  (sinkron di dalam handler):
  - jika `ESCROW_MODE=true` → `"held"` (auto-transisi `confirmed → held` sudah terjadi sebelum response dibentuk)
  - jika `ESCROW_MODE=false` → `"confirmed"`
- **Contoh (`ESCROW_MODE=true`):**
```json
{ "id": 101, "pet_id": 12, "donor_id": 3, "amount": 5.0, "currency": "MYR",
  "payment_method": "wallet", "status": "held", "escrow_mode": true,
  "original_currency": "MYR", "original_amount": 5.0, "fx_rate": 1.0,
  "is_simulated": true, "created_at": "..." }
```
- **Catatan:** transisi berjalan **sinkron**; tidak ada auto-transition async, sehingga state akhir
  sudah final saat response dibuat (tidak ada race condition). Client tidak perlu polling untuk `held`.
- **Errors:** `404` `PET_NOT_FOUND` / `DONOR_NOT_FOUND`; `422` `AMOUNT_OUT_OF_RANGE` /
  `UNSUPPORTED_CURRENCY`; `409` `PET_ALREADY_FUNDED`; `429` `RATE_LIMITED`.

---

### E-10 · `GET /api/donations`
- **Query:** `pet_id?`, `donor_id?`, `status?`, `limit?`, `offset?`.
- **Response 200:** `{ "total": 8, "items": [ …donation… ] }`

---

### E-11 · `GET /api/donations/{donation_id}`
- **Response 200:** objek donasi lengkap.
- **Errors:** `404` `DONATION_NOT_FOUND`.

---

### E-12 · `POST /api/donations/{donation_id}/escrow/release`
- **Request (opsional):** `{ "reason": "target tercapai" }`
- **Kondisi:** hanya bila `status == 'held'`. Keputusan **manual oleh shelter** (lihat §5.3) —
  bukan dihitung dari `SUM(released)`.
- **Response 200:** `{ "id": 101, "status": "released", "updated_at": "..." }`
- **Errors:** `404` `DONATION_NOT_FOUND`; `409` `INVALID_STATE_TRANSITION`.
- **Semantik:** `released` = dana **"dibuka"** (transisi logis, masuk ke `raised_amount`);
  **bukan** transfer nyata ke rekening shelter.

---

### E-13 · `POST /api/donations/{donation_id}/escrow/refund`
- **Kondisi:** hanya bila `status ∈ {held, confirmed}`.
- **Response 200:** `{ "id": 101, "status": "refunded", "updated_at": "..." }`
- **Errors:** `404` `DONATION_NOT_FOUND`; `409` `INVALID_STATE_TRANSITION`.

---

### E-14 · `POST /api/btc/deposit` (opsional, gate `ENABLE_SIMULATION`)
- **Request body:** `{ "donor_id": 3, "pet_id": 12, "amount_rm": 5.0, "currency": "MYR" }`
- **Aturan:** meski bernama `amount_rm`, bila `currency` bukan `MYR` nilainya dinyatakan
  dalam mata uang tersebut lalu dikonversi ke MYR memakai kurs saat donasi dibuat.
  Rentang `1.00 <= amount_rm <= 100.00` berlaku pada **nilai MYR setelah konversi**.
- **Response 201:**
```json
{ "tx_hash": "sim_5f3a1c…", "btc_address": "bc1q-sim-xxxx",
  "amount_rm": 5.0, "amount_btc_sim": 0.000021,
  "original_currency": "MYR", "original_amount": 5.0, "fx_rate": 1.0,
  "status": "pending", "is_simulated": true }
```
- **Errors:** `403` `SIMULATION_DISABLED`; `404` `PET_NOT_FOUND`; `422` validasi gagal /
  `UNSUPPORTED_CURRENCY`; `429` `RATE_LIMITED`.

---

### E-15 · `GET /api/btc/status/{tx_hash}` (opsional)
- **Response 200:** `{ "tx_hash": "…", "status": "pending|confirmed|failed", "confirmations_sim": 0 }`
- **Errors:** `404` `TX_NOT_FOUND`; `403` `SIMULATION_DISABLED`.

---

### E-16 · `POST /api/btc/confirm/{tx_hash}` (opsional, dev-only, gate `ENABLE_SIMULATION`)
Memindahkan donasi BTC simulasi dari `pending → confirmed` (untuk keperluan demo/testing).
- **Response 200:** `{ "tx_hash": "sim_5f3a1c…", "status": "confirmed", "updated_at": "2026-12-17T08:10:00Z" }`
- **Errors:** `403` `SIMULATION_DISABLED`; `404` `TX_NOT_FOUND`; `409` `INVALID_STATE_TRANSITION`.

---

### 3.2 Skema Error Standar

Semua error memakai bentuk seragam:

```json
{ "error": { "code": "AMOUNT_OUT_OF_RANGE", "message": "Nominal harus antara RM1 dan RM5.", "details": { "amount": 10.0 } } }
```

| HTTP | Kode umum |
|------|-----------|
| 400 | `BAD_REQUEST`, `INVALID_FILE` |
| 403 | `SIMULATION_DISABLED` |
| 404 | `PET_NOT_FOUND`, `DONOR_NOT_FOUND`, `DONATION_NOT_FOUND`, `TX_NOT_FOUND` |
| 409 | `EMAIL_ALREADY_EXISTS`, `PET_ALREADY_FUNDED`, `INVALID_STATE_TRANSITION`, `DUPLICATE_TX_HASH` |
| 415 | `UNSUPPORTED_MEDIA_TYPE` |
| 422 | `VALIDATION_ERROR`, `AMOUNT_OUT_OF_RANGE` |
| 429 | `RATE_LIMITED` |
| 500 | `INTERNAL_ERROR` |
| 503 | `MODEL_UNAVAILABLE`, `DB_UNAVAILABLE` |

---

## 4. Integrasi ML ke Backend

### 4.1 Alur Inference

```
POST /api/pets (multipart)
        │
        ▼
[Router: validasi via Pydantic + simpan file ke data/uploads/]
        │
        ▼
[PetService.create() → insert pets (skor NULL, status=available)]
        │
        ▼
[ScoringService.score(pet_id)]
        │
        ├──► [VisionModel.predict(photo_path)]   # MobileNetV3 (multi-head) → p_condition, visual_appeal
        │                                          #   head-1: classifier binary [healthy, at_risk]
        │                                          #   head-2: regressor → visual_appeal
        │
        ├──► [TextModel.predict(story)]          # TF-IDF + LogReg → p_urgent, p_positive
        │
        └──► [MetaRules(age, condition, days)]   # rule-based → meta_urgency
        │
        ▼
[compute_scores() → urgency_score, emotional_appeal, confidence]
        │
        ▼
[UPDATE pets SET urgency_score=…, emotional_appeal=…, confidence=…, score_version='v1.0']
        │
        ▼
[Response 201 dengan skor]
```

### 4.2 Kontrak Modul ML (`ml_model/`)

| Fungsi | Input | Output |
|--------|-------|--------|
| `VisionModel.load(models/vision_mobilenetv3_ft.pth)` | path artefak | instance model |
| `VisionModel.predict(image_path)` | file gambar | `{ "p_condition": float, "p_condition_prob": float, "visual_appeal": float, "p_max": float }` |
| `TextModel.load(models/tfidf_vectorizer.pkl, models/text_urgency_cls.pkl, models/text_tone_cls.pkl)` | path artefak | instance model |
| `TextModel.predict(story)` | str | `{ "p_urgent": float, "p_positive": float, "p_max": float }` |
| `compute_scores(vision, text, meta)` | dict 3 sumber | `{ "urgency_score": float, "emotional_appeal": float, "confidence": float }` |

**Model filenames (actual as of F2-5):**
- Vision: `models/vision_mobilenetv3_ft.pth` (9.84 MB, partial FT)
- Text urgency: `models/text_urgency_cls.pkl` (220 KB)
- Text tone: `models/text_tone_cls.pkl` (74 KB)
- TF-IDF: `models/tfidf_vectorizer.pkl` (~1 MB)
- **4 file runtime model (~11 MB) di-commit ke git** agar app dapat ter-deploy tanpa training ulang
  (perubahan F8-1). Dataset mentah (`data/raw/`) dan artefak besar lain tetap di-ignore via `.gitignore`.

**Arsitektur model vision = classifier binary multi-head, satu backbone:**
- **Head-1 (binary classifier, sigmoid 1 output):** `[healthy, at_risk]`.
  `p_condition = P(at_risk)` (single float 0..1);
  `p_max = max(p_condition, 1 - p_condition)` (dipakai untuk confidence);
  `p_condition_prob` = probabilitas mentah (placeholder untuk ekstensi multi-kelas).
- **Head-2 (regressor, output linier + sigmoid):** `visual_appeal ∈ [0, 1]`.
- **Rasional binary:** `Health=3` hanya 34 sampel (0.23%) → tidak cukup untuk classifier 3 kelas.
  Binary `[healthy, at_risk]` punya 14.478 vs 515 sampel — tractable dengan `class_weight='balanced'`.
- **Derived "critical" label:** via rule-based keyword heuristic dari `Description` (lihat §4.3).
  Ini **heuristic, bukan model** — tidak ada training, tidak ada macro-F1.
- Satu MobileNetV3 → **satu training (shared backbone), satu loading**; tidak ada model vision kedua.
- **Backbone vision:** MobileNetV3-**small** (pretrained ImageNet), feature dim **576** (bukan 1024 — itu `large`).
  Head-only training: backbone *frozen*, fitur di-*cache*, head linear `576→1` per head.

**Catatan integrasi:**
- Model di-*load* **sekali** saat startup FastAPI (`lifespan`) dan disimpan sebagai singleton
  agar tidak ada overhead reload per request.
- Bila artefak model tidak ditemukan: endpoint **E-02 tetap `201`** dengan `warning: MODEL_UNAVAILABLE`
  dan skor `NULL`; endpoint **E-05** (khusus scoring) mengembalikan `503 MODEL_UNAVAILABLE`.
  Record tetap dapat di-*re-score* (E-05) setelah model tersedia.
- Semua inferensi dibungkus `torch.no_grad()` / mode CPU eksplisit.
- **Derivasi `urgency_label`** — helper di service layer:
  `label = 'Critical' if score >= 75 else 'High' if score >= 50 else 'Medium' if score >= 25 else 'Low'`
  (label yang sama juga diturunkan untuk `emotional_appeal` dengan ambang `75/50/25` → High/Good/Fair/Low).
- **`is_indicative`** — flag yang dihitung sebagai `confidence < 0.60`; ditampilkan di response
  (E-02/E-05) agar UI menandai "skor indikatif". Nilai `true` juga bila skor `NULL`.

### 4.3 Sumber Data & Pelabelan (untuk Training)

**Ketersediaan dataset (terverifikasi):** halaman hackathon *PetFinder.my — AI Fur Good*
menyatakan dataset dari dua kompetisi sebelumnya **boleh dipakai sebagai starter data opsional**,
dan secara eksplisit mengizinkan **synthetic data** (larangan hanya untuk *scraping* situs live
PetFinder.my). Jadi Pawpularity **tersedia**; fallback sintetis juga sah.

- **Vision — dua dataset hybrid (satu backbone, dua head):**

  **Head-1 classifier `[healthy, at_risk]`** (kondisi medis):
  - Sumber: PetFinder.my *Adoption Prediction* (`train/train.csv`).
  - Label: kolom `Health` → biner
    - `healthy` = `Health == 1` → 14.478 sampel (96.6%)
    - `at_risk` = `Health in {2, 3}` → 515 sampel (3.4%)
  - Imbalance ~28:1 → wajib `class_weight='balanced'` (atau `WeightedRandomSampler`).
  - Subset training: ~3.000 healthy (sampled) + ~500 at_risk (semua) → ~3.500 total.
  - ⚠️ **`Health=3` (Critical) hanya 34 sampel (0.23%) — DIABAIKAN** untuk training classifier.
  - **Derived "critical" (runtime, bukan training)** — rule-based keyword dari `Description`:
    ```python
    critical_keywords = ["surgery", "emergency", "critical", "accident",
                         "life-threatening", "urgent", "amputated", "dialysis"]
    injured_keywords  = ["injured", "wound", "sick", "ill", "treatment",
                         "disease", "suffering", "trapped"]
    ```
    Diterapkan ke `Description` → menghasilkan ~500–2.000 sampel ber-"critical"-like.
    **Wajib didokumentasikan sebagai heuristic, bukan ground truth medis.**

  **Head-2 regressor `visual_appeal`:**
  - Sumber: PetFinder.my *Pawpularity* (`train.csv`).
  - Label: skor `Pawpularity` (0–100 → normalisasi ÷ 100).
  - 9.912 sampel, mean 38, std 20.6, skew ke rendah (normal).
  - Split 70/15/15 stratified per bin skor (lihat §4.4).

  **Training gabungan:** satu MobileNetV3 backbone, dua head output. Gambar dari Adoption →
  loss head-1 aktif, head-2 di-mask (tak ada label appeal); gambar dari Pawpularity → loss head-2
  aktif, head-1 di-mask. Batch dicampur (sampling dari kedua dataset tiap epoch).

- **Text — deskripsi real dari Adoption (bukan sintetis):**
  - Sumber: kolom `Description`, 99.9% non-null (±14.980 kalimat), rata-rata 340 karakter.
  - Subset training: ~1.500–2.000 (efisiensi training).
  - Label urgency **derived dari `Health` + keywords** (bukan `Health` saja):
    - `"critical"` = `Health==3` OR ada *critical keyword* → ~500–2.000
    - `"injured"` = `Health==2` OR ada *injured keyword* → ~1.000–3.000
    - `"healthy"` = default → ~10.000+
  - `positive_tone`: keyword heuristic (mis. "happy/playful/adopted" → True; "sad/abused/injured" → False).
  - **Ini teks REAL dari PetFinder.my — bukan synthetic.**
- **Augmentasi:** vision → resize/normalize + horizontal flip + random crop; teks → variasi frasa.
- **⚠️ Keterbatasan (wajib di writeup):**
  1. `Health=3` (critical) hanya 34 sampel → tidak bisa melatih classifier 3 kelas.
  2. Label `critical` yang di-*derive* dari keyword adalah **heuristic**, bukan ground truth medis.
  3. Skor Pawpularity *skew* ke rendah (mean 38) → regressor bias ke nilai rendah.
  4. Dataset dari 2019/2021 — bukan menggambarkan kondisi PetFinder.my saat ini.
- Semua sumber data dicatat di `data/` sebagai bahan bagian *"Data used"* pada writeup.

### 4.4 Validation Strategy (untuk Notebook & Writeup)

**Vision — head-1 classifier BINARY `[healthy, at_risk]`:**
- Dataset: Adoption subset (~3.497: 3.000 healthy + 497 at_risk)
- Split: **70% train / 15% val / 15% test** (stratified by `condition_binary`)
  → ~2.448 train / ~524 val / ~525 test
- Metrik: **macro-F1 binary** = (F1_healthy + F1_at_risk) / 2
- Baseline: majority class "healthy" → accuracy ~86%, macro-F1 ~0.46
- Class imbalance: ~6:1 (healthy:at_risk) → **`class_weight='balanced'`** di loss
- Cross-val: 3-fold stratified (jika waktu cukup; untuk report variance)

**Vision — head-2 regressor `visual_appeal` (0..1):**
- Dataset: Pawpularity subset (~2.000, 400/bin stratified)
- Split: **70% train / 15% val / 15% test** (stratified by `pawpularity_bin`)
- Metrik: **RMSE**, **MAE**
- Baseline: predict mean (~0.50 pada subset) → RMSE ≈ std subset (~0.28)
- Catatan distribusi: stratified 400/bin mengubah mean subset (50) dari
  original (38) → model belajar prediksi rentang penuh, bukan bias ke low

**Text — urgency classifier 3-class `[low, medium, high]`:**
- Dataset: text_samples (~2.001, 667/kelas balanced)
- Split: **80% train / 20% test** (stratified by `urgency_label`)
  → ~1.600 train / ~401 test
- Metrik: **macro-F1** + per-class precision/recall
- Baseline: majority class → accuracy 33%, macro-F1 ~0.33
- Class balance: perfect (667/667/667) → tidak perlu class_weight

**Text — tone classifier BINARY `[positive, negative]`:**
- Dataset: text_samples same (~2.001)
- Distribusi: positive 1.741 (87%), negative 260 (13%) — IMBALANCED
- Metrik: **macro-F1** atau F1 untuk minority class (`negative`)
- Handling: **`class_weight='balanced'`** di Logistic Regression
- Catatan: imbalance ini adalah REALITAS (deskripsi hewan mostly positive)
  — rebalancing via oversample dapat distort distribusi → tidak dilakukan

**Error analysis:**
- Vision head-1: 2×2 confusion matrix + 5 contoh misclassified `at_risk`
- Vision head-2: scatter plot pred vs actual + 5 kasus error tinggi
- Text urgency: 3×3 confusion matrix + 5 misclassified samples
- Text tone: 2×2 confusion matrix + 5 false positives/negatives

**Sample size & honesty framing:**
- Dataset yang dipakai adalah **subset** (3.497 + 2.000 + 2.001), bukan full
  (14.993 + 9.912)
- Report metrics as "on subset" — bukan klaim general performance
- Di writeup, sebutkan eksplisit: *"metrics are on training subset;
  production performance on full dataset not measured"*
- Rekomendasi: full dataset training untuk production

**Derived "critical" label:**
- TIDAK ditraining — rule-based keyword heuristic
- Bukan ground truth medis → documented as limitation
- Tidak ada macro-F1 untuk derived label (tidak ada model)
- Urgency label "Critical" di runtime adalah hasil threshold skor + heuristic,
  bukan output classifier

**Arti "proof-of-pipeline":**
- ✅ "Pipeline end-to-end berjalan: input → inference → skor → output"
- ⚠️ "Metrics on subset (N=X) — bukan estimasi performa full dataset"
- ❌ Bukan klaim "model achieving X F1" tanpa konteks ukuran subset

Referensi ini dipakai di:
- T-701 (test_scoring) — unit test untuk compute_scores
- T-703 (test_api_mvp) — integration test
- Notebook Tahap 8 — semua cell evaluasi
- Writeup Tahap 7 — section "Data Science & Modeling"

> Baseline "sensible" **wajib dilaporkan berdampingan** dengan skor model (permintaan rubrik), dan
> semua angka ini menjadi bahan langsung notebook + writeup.

---

## 5. Simulasi Escrow

### 5.1 Status Transition

```
                 (wallet/btc dibuat)
   ┌───────────┐        ┌────────────┐        ┌────────┐        ┌───────────┐
   │  pending  │───────►│ confirmed  │───────►│  held  │───────►│ released  │
   └─────┬─────┘        └─────┬──────┘        └────┬───┘        └───────────┘
         │                    │                    │
         │ gagal/expired      │ refund             │ refund
         ▼                    ▼                    ▼
   ┌───────────┐        ┌───────────┐        ┌───────────┐
   │  failed   │        │ refunded  │        │ refunded  │
   └───────────┘        └───────────┘        └───────────┘
```

| Dari | Ke | Pemicu | Aturan / Implementasi |
|------|----|--------|-----------------------|
| `pending` | `confirmed` | Pembayaran wallet sukses / BTC dummy masuk | Otomatis (wallet) di `LedgerService.on_donation_created()` / manual sim (BTC, E-16) |
| `pending` | `failed` | Timeout/gagal | `ENABLE_SIMULATION` |
| `confirmed` | `held` | **Otomatis setelah `confirmed`** bila `ESCROW_MODE=true` | Diimplementasikan di `LedgerService.on_donation_created()` |
| `confirmed` | `refunded` | Shelter menolak / dibatalkan | Endpoint E-13 |
| `held` | `released` | **Keputusan shelter** (tombol dashboard memanggil E-12) | Endpoint E-12 — **bukan** dari `SUM(released)` |
| `held` | `refunded` | Kasus dinyatakan tidak valid | Endpoint E-13 |

> **Trigger `confirmed → held` (P5):** transisi ini **otomatis** (bukan manual) — dijalankan di
> `LedgerService.on_donation_created()` segera setelah status menjadi `confirmed`, hanya bila
> `ESCROW_MODE=true`.

### 5.2 Efek terhadap `raised_amount`

- **Tanpa escrow** (`ESCROW_MODE=false`): `raised_amount` bertambah saat status → `confirmed`.
- **Dengan escrow** (`ESCROW_MODE=true`): `raised_amount` bertambah saat status → `released`.

**Kapan recompute dipicu (P4):**
`LedgerService.recompute_pet_raised(pet_id)` dan `recompute_donor_total(donor_id)` dipanggil
**setelah setiap transisi status** donations (`pending → confirmed → held → released → refunded`),
di dalam service layer — **bukan** increment manual dan **bukan** scheduled job. Menghitung ulang
dari ledger (bukan menambah/mengurangi counter) menjamin konsistensi & idempotensi.

**Auto-update status pet (P8):**
`pets.status` diubah menjadi `funded` **hanya bila `target_amount > 0`** dan
`raised_amount >= target_amount`. **Guard penting:** bila `target_amount = 0`, JANGAN auto-fund —
mencegah hewan langsung berstatus `funded` tepat setelah insert.

### 5.3 Aturan Release (menggantikan logika circular)

**Escrow release diputuskan manual oleh shelter** melalui tombol di dashboard, yang memanggil
E-12 untuk setiap donasi ber-status `held` → berubah menjadi `released`.

- Sistem **menampilkan** indikator progres `SUM(held) / target_amount`, tetapi **tidak**
  menjadikannya syarat otomatis. Ini menghindari logika circular: `SUM(released)` selalu `0`
  sebelum ada dana yang dilepas, sehingga syarat berbasis `released` tak akan pernah terpenuhi.
- **Semantik `released`:** dana **"dibuka"** — transisi logis yang menambah `raised_amount`.
  Ini **bukan** transfer nyata ke rekening shelter (tidak ada transfer dalam simulasi).
- Opsi auto (tidak dipakai di MVP, dapat ditambahkan kemudian): setelah donasi baru, jika
  `SUM(confirmed + held) >= target_amount` maka auto-release semua `held`.

---

## 6. Simulasi Bitcoin

**Sifat:** murni dummy. Tidak ada koneksi ke jaringan Bitcoin, tidak ada wallet nyata.

### 6.1 Alur

```
POST /api/btc/deposit
   │
   ├─1─► generate tx_hash = "sim_" + uuid4().hex[:16]
   ├─2─► generate btc_address = "bc1q-sim-" + random 12 hex
   ├─3─► konversi amount_rm → amount_btc_sim (pakai rate FIXED dari config, mis. RM300,000/BTC)
   ├─4─► INSERT donations (payment_method='btc_sim', currency='BTC_SIM',
   │                        status='pending', is_simulated=1, tx_hash, btc_address)
   └─5─► Response 201 (status=pending)

GET /api/btc/status/{tx_hash}
   └─► membaca donations by tx_hash → memetakan status ledger ke status BTC sim
       pending → pending | held → confirmed | released → confirmed | failed → failed
```

### 6.2 Aturan

| Aturan | Nilai |
|--------|-------|
| Rate konversi | Konstanta `BTC_SIM_RATE_RM_PER_BTC` di config (tidak real-time). |
| Konfirmasi | Disimulasikan: endpoint opsional `POST /api/btc/confirm/{tx_hash}` (dev-only) memindahkan `pending → confirmed`. |
| Gate | Semua endpoint BTC butuh `ENABLE_SIMULATION=true`, jika tidak → `403 SIMULATION_DISABLED`. |
| Label UI | Streamlit menampilkan banner **"SIMULASI — bukan uang nyata"**. |
| Idempotency | `tx_hash` UNIQUE; deposit dengan hash sama → `409 DUPLICATE_TX_HASH`. |

---

## 7. Konfigurasi (Environment Variables)

| Variabel | Default | Fungsi |
|----------|---------|--------|
| `DATABASE_URL` | `sqlite:///data/pawfund.db` | Lokasi DB |
| `ENABLE_SIMULATION` | `true` | Mengaktifkan fitur BTC & escrow |
| `ESCROW_MODE` | `true` | Mode escrow vs. langsung |
| `BTC_SIM_RATE_RM_PER_BTC` | `300000` | Rate dummy BTC |
| `MODEL_DIR` | `models/` | Lokasi artefak model |
| `UPLOAD_DIR` | `data/uploads/` | Lokasi penyimpanan foto |
| `MIN_MICRO` / `MAX_MICRO` | `1.0` / `5.0` | Batas nominal mikro (RM) |
| `LOG_LEVEL` | `INFO` | Level logging |

---

## 8. Non-Fungsional

| Aspek | Target |
|-------|--------|
| Latensi scoring | < 2 detik/request (CPU, MobileNetV3-small) |
| Ukuran model | Vision < 20 MB, teks < 5 MB |
| Konkurensi | SQLite WAL; backend single-process (hackathon scale) |
| Observability | Logging terstruktur JSON + endpoint `/api/health` |
| Reproduksibilitas | Artefak disimpan di `models/`; `score_version` dicatat per record |

---

## 9. Safeguards (anti-bot & anti-abuse)

Menjawab rubrik *Impact*: *"practical safeguards against bots or abuse"*.

### 9.1 Rate Limiting
- Library: **`slowapi`** (middleware FastAPI).
- Limit: **10 req/menit per IP** untuk endpoint sensitif: `POST /api/pets`,
  `POST /api/pets/{id}/score`, `POST /api/donations`, `POST /api/btc/deposit`.
- Response saat melebihi batas — **HTTP 429**:
```json
{ "error": { "code": "RATE_LIMITED", "message": "Terlalu banyak permintaan.", "retry_after": 60 } }
```

### 9.2 Input Validation
- **File:** whitelist MIME type (`image/jpeg`, `image/png`), maks 5 MB, cek **magic bytes**
  (bukan hanya ekstensi).
- **Teks:** panjang `20–2000` karakter, sanitasi (strip tag `<script>`/HTML).
- **Amount:** `1.00 ≤ amount ≤ 5.00` (wallet); `1.00 ≤ amount_rm ≤ 100.00` (btc_sim).
- **Email:** validasi format.

### 9.3 Fraud Heuristics
- Donor dengan **> 5 donasi dalam 1 jam** → transaksi tetap normal, tetapi **ditandai di log**
  (field `flag: "velocity"`).
- IP dengan **> 20 request/menit** → *temporary block* 5 menit.
- `tx_hash` duplikat → `409 DUPLICATE_TX_HASH` (sudah ada).

### 9.4 Idempotency
- `tx_hash` **UNIQUE** di tabel `donations` (sudah ada).
- Untuk wallet: dukung header opsional `Idempotency-Key` untuk mencegah double-submit.

### 9.5 Logging
- Struktur JSON per request:
  `{ "timestamp", "ip", "endpoint", "method", "status", "latency_ms", "donor_id?" }`.
- File: `data/access.log`.
- **PII di-mask** (email di-hash).

---

## 10. Penyajian Foto (mode deploy)

Di mode **Plan C** (satu app Streamlit), frontend membaca **file foto lokal** dari `data/uploads/`
secara langsung:

- Helper `frontend/components.py` menyediakan `photo_source()` + `render_photo()` yang membaca
  foto dari disk lokal (`data/uploads/`) — **bukan** lewat HTTP static.
- Lima halaman `frontend/pages/*` memanggil `render_photo(photo_path)` (sebelumnya `photo_url_full`).

Backend **tetap** menyediakan `photo_url` (relatif `"/static/uploads/{filename}"`) dan meng-*mount*
`UPLOAD_DIR` (default `data/uploads/`) ke `/static/uploads/`:

```python
app.mount("/static/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")
```

Mount ini dipertahankan untuk **kompatibilitas mode HTTP opsional** (`PAWFUND_API_URL` diset) dan
untuk field `photo_url` pada response API (`E-04`, dll.).

---

## 11. Keputusan Deployment (Plan C)

**Keputusan:** deploy sebagai **satu app Streamlit** (`frontend/app.py`) di **Streamlit Community
Cloud**, dengan **FastAPI berjalan in-process** di dalam proses Streamlit. Rencana Docker &
Hugging Face Spaces **dibatalkan**.

**Alasan:**
1. **Kebijakan HF Spaces 2026** — Docker & Gradio mewajibkan tier **PRO**; hanya **Static** yang
   gratis, dan Static tidak dapat menjalankan Python/backend.
2. **Satu platform, biaya $0** — serverless free tier Streamlit; tidak ada server kedua yang dibayar.
3. **Kesederhanaan** — tidak ada orkestrasi reverse-proxy/CORS antar-host.

**Konsekuensi teknis:**
- `frontend/api_client.py` mendeteksi mode otomatis: ada `PAWFUND_API_URL` → **HTTP**; kosong →
  **in-process** (memakai `TestClient`), dengan resolusi konfigurasi lazy.
- Saat `PAWFUND_INPROCESS=1`, `IPBlockMiddleware` dinonaktifkan (tidak ada klien IP nyata).
- Gotcha Streamlit (jangan diregresi): (a) `st.set_page_config` adalah perintah Streamlit pertama
  di setiap halaman; (b) jangan menyentuh `st.secrets` saat modul di-import (pakai
  `load_if_toml_exists()`); (c) `frontend/api_client.py` wajib menambahkan repo root ke `sys.path`
  agar Streamlit Cloud tidak gagal `ModuleNotFoundError: backend`.

Detail operasional: `docs/deploy.md` · Kendala & riwayat: `docs/HANDOFF.md`.
