# PawFund — Task Breakdown (Tahap 1)

> **Versi dokumen:** 1.0 · **Status:** Fase Perencanaan
> Daftar tugas terurut dengan **dependensi** dan **estimasi waktu** (jam kerja).
> Estimasi mencakup implementasi + verifikasi lokal; asumsi 1 pengembang fokus.

**Referensi:** [spec.md](./spec.md) · [architecture.md](./architecture.md)

**Legenda status:** `⬜ todo` · `🟨 in-progress` · `✅ done` · `⛔ blocked`

---

## Ringkasan Fase

| Fase | Fokus | Estimasi |
|------|-------|----------|
| F0 | Setup & fondasi proyek | 4 jam |
| F1 | Data & database | 5 jam |
| F2 | Modul ML (vision + teks) | 13 jam |
| F3 | Backend API (MVP) | 14 jam |
| F4 | Ledger & escrow | 6 jam |
| F5 | Frontend Streamlit | 12 jam |
| F6 | Simulasi Bitcoin (opsional) | 4 jam |
| F7 | Testing & hardening | 10 jam |
| F8 | Dokumentasi & demo | 5 jam |
| **Total** | | **≈ 73 jam** |

---

## F0 — Setup & Fondasi (4 jam)

| ID | Tugas | Dependensi | Estimasi | Output | Folder |
|----|-------|-----------|----------|--------|--------|
| T-001 | `⬜` Inisialisasi virtualenv + `requirements.txt` (fastapi, uvicorn, streamlit, sqlalchemy, pillow, scikit-learn, torch/torchvision, **slowapi**, python-multipart) | — | 1 jam | `requirements.txt` | root |
| T-002 | `⬜` Konfigurasi environment (`.env.example`, `config.py` untuk env vars §7 architecture) | T-001 | 1 jam | `backend/config.py` | `backend/` |
| T-003 | `⬜` Skeleton FastAPI app (`main.py`, `lifespan`, router registry, `/api/health`) | T-002 | 1.5 jam | `backend/main.py` | `backend/` |
| T-004 | `⬜` Struktur folder internal (`backend/routers`, `services`, `db`, `schemas`; `ml_model/`) | T-003 | 0.5 jam | struktur direktori | — |

---

## F1 — Data & Database (5 jam)

| ID | Tugas | Dependensi | Estimasi | Output | Folder |
|----|-------|-----------|----------|--------|--------|
| T-101 | `⬜` Definisi model ORM/SQLAlchemy untuk `pets`, `donors`, `donations` (kolom + constraint sesuai architecture §2) | T-004 | 2 jam | `backend/db/models.py` | `backend/` |
| T-102 | `⬜` Skrip inisialisasi DB + aktivasi `PRAGMA foreign_keys` & WAL + pembuatan index | T-101 | 1 jam | `backend/db/init_db.py` | `backend/` |
| T-103 | `⬜` Layer session/CRUD dasar + util koneksi | T-101 | 1 jam | `backend/db/session.py` | `backend/` |
| T-104 | `⬜` Seed data contoh (3–5 hewan, 2 donatur) untuk pengujian | T-102 | 1 jam | `data/seed.py` | `data/` |

---

## F2 — Modul ML (vision + teks) (13 jam)

| ID | Tugas | Dependensi | Estimasi | Output | Folder |
|----|-------|-----------|----------|--------|--------|
| T-200 | `⬜` Akuisisi & pelabelan **hybrid dataset**: (1) `petfinder-adoption-prediction/train/train.csv` → Health binary (`healthy` vs `at_risk`), derived `critical` via keyword; (2) `petfinder-pawpularity-score/train.csv` → skor `visual_appeal`; (3) Subset selection: ~3.000 Adoption (balanced) + ~2.000 Pawpularity; (4) Generate 5 dummy pet images (O1). Lihat architecture §4.3. | T-004 | 2.5 jam | `data/processed/subsets/`, `data/select_subsets.py`, `data/gen_text_dataset.py`, `data/gen_dummy_images.py` | `data/` |
| T-201 | `⬜` Split train/val + normalisasi label (skor Pawpularity → `0..1`) | T-200 | 1 jam | `data/processed/` | `data/` |
| T-202 | `⬜` Pipeline preprocessing gambar (resize, normalize) + augmentasi | T-201 | 1.5 jam | `ml_model/vision/preprocess.py` | `ml_model/` |
| T-203 | `⬜` Training MobileNetV3-small **multi-head BINARY**: head-1 binary `[healthy, at_risk]` dengan `class_weight='balanced'`, head-2 regressor `visual_appeal`. CPU fine-tune dari pretrained. Split 70/15/15. Simpan `.pth`. | T-202 | 3.5 jam | `models/vision_mobilenetv3.pth` | `ml_model/`, `models/` |
| T-204 | `⬜` Pipeline teks: cleaning, tokenisasi, TF-IDF vectorizer | T-201 | 1.5 jam | `ml_model/text/pipeline.py` | `ml_model/` |
| T-205 | `⬜` Training Logistic Regression (urgensi & nada) → simpan `.pkl`. Ikuti **validation strategy** architecture §4.4 (split 80/20, metrik macro-F1, baseline majority) | T-204 | 1.5 jam | `models/text_tfidf.pkl`, `models/text_logreg.pkl` | `ml_model/`, `models/` |
| T-206 | `⬜` Modul inference (`VisionModel`, `TextModel`, `compute_scores`) sesuai kontrak §4.2 | T-203, T-205 | 2 jam | `ml_model/inference.py` | `ml_model/` |

**Milestone M1:** `ml_model/inference.py` dapat mengembalikan `urgency_score`, `emotional_appeal`, `confidence` dari (foto, cerita).

---

## F3 — Backend API MVP (14 jam)

| ID | Tugas | Dependensi | Estimasi | Output | Folder |
|----|-------|-----------|----------|--------|--------|
| T-301 | `⬜` Skema Pydantic (request/response + error standar §3.2) | T-101 | 2 jam | `backend/schemas/` | `backend/` |
| T-302 | `⬜` `ScoringService` (load model singleton saat startup, orkestrasi scoring) | T-206, T-301 | 2 jam | `backend/services/scoring.py` | `backend/` |
| T-303 | `⬜` Upload & penyimpanan foto (validasi tipe/ukuran, simpan ke `UPLOAD_DIR`) | T-301 | 1.5 jam | util file handling | `backend/` |
| T-304 | `⬜` Endpoint `POST /api/pets` (E-02) + E-04 `GET /api/pets/{id}` | T-302, T-303 | 2 jam | `backend/routers/pets.py` | `backend/` |
| T-305 | `⬜` Endpoint `GET /api/pets` (E-03) + filter/sort/paginasi | T-304 | 1.5 jam | `backend/routers/pets.py` | `backend/` |
| T-306 | `⬜` Endpoint `POST /api/pets/{id}/score` (E-05, re-score) | T-302 | 1 jam | `backend/routers/pets.py` | `backend/` |
| T-307 | `⬜` Endpoint donors E-06, E-07 | T-301, T-103 | 1.5 jam | `backend/routers/donors.py` | `backend/` |
| T-308 | `⬜` `RecommendationService` + endpoint E-08 (`match_score` §5.4) | T-305, T-307 | 2 jam | `backend/services/recommend.py` | `backend/` |
| T-309 | `⬜` Endpoint donations E-09, E-10, E-11 + validasi nominal mikro | T-307 | 2 jam | `backend/routers/donations.py` | `backend/` |

**Milestone M2:** Alur end-to-end via HTTP: upload → skor → rekomendasi → donasi tercatat.

---

## F4 — Ledger & Escrow (6 jam)

| ID | Tugas | Dependensi | Estimasi | Output | Folder |
|----|-------|-----------|----------|--------|--------|
| T-401 | `⬜` `LedgerService.recompute_pet_raised()` + `recompute_donor_total()` (hitung dari ledger; dipanggil **setelah setiap transisi status** — architecture §5.2) | T-309 | 1.5 jam | `backend/services/ledger.py` | `backend/` |
| T-402 | `⬜` Mesin status transition escrow (§5.1) + guard `INVALID_STATE_TRANSITION` | T-401 | 2 jam | `backend/services/escrow.py` | `backend/` |
| T-403 | `⬜` Endpoint E-12 `escrow/release` & E-13 `escrow/refund` | T-402 | 1.5 jam | `backend/routers/donations.py` | `backend/` |
| T-404 | `⬜` Auto-update `pets.status` → `funded` saat `raised_amount ≥ target_amount` (**guard: hanya bila `target_amount > 0`** — lihat architecture §5.2) | T-401 | 1 jam | `backend/services/ledger.py` | `backend/` |

> **TODO (review F1 · O3):** `updated_at` pada `pets`/`donations` = `TEXT NULL` tanpa default (sesuai §2). Set nilainya ke ISO-8601 UTC di service layer — khususnya `LedgerService.recompute_pet_raised()` / `recompute_donor_total()` (T-401) dan setiap transisi status donasi (T-402).

---

## F5 — Frontend Streamlit (12 jam)

| ID | Tugas | Dependensi | Estimasi | Output | Folder |
|----|-------|-----------|----------|--------|--------|
| T-501 | `⬜` Skeleton Streamlit + konfigurasi `API_BASE_URL` + helper HTTP client | T-301 | 1.5 jam | `frontend/app.py`, `frontend/api_client.py` | `frontend/` |
| T-502 | `⬜` Halaman Shelter: form upload + preview foto + tampil hasil skor | T-304, T-501 | 2.5 jam | `frontend/pages/shelter_upload.py` | `frontend/` |
| T-503 | `⬜` Halaman Katalog: grid hewan + filter (jenis, skor) | T-305, T-501 | 2 jam | `frontend/pages/catalog.py` | `frontend/` |
| T-504 | `⬜` Halaman Donatur: registrasi + preferensi | T-307, T-501 | 1.5 jam | `frontend/pages/donor_profile.py` | `frontend/` |
| T-505 | `⬜` Halaman Rekomendasi: daftar `match_score` + alasan | T-308, T-501 | 2 jam | `frontend/pages/recommendations.py` | `frontend/` |
| T-506 | `⬜` Widget micro-donation (RM1–RM5) + konfirmasi + progres dana | T-309, T-501 | 2 jam | `frontend/pages/donate.py` | `frontend/` |
| T-507 | `⬜` Dashboard shelter: total dana, jumlah donatur, status escrow | T-403, T-501 | 0.5 jam | `frontend/pages/dashboard.py` | `frontend/` |

> **TODO (review F1 · O1):** `photo_path` pada seed (`uploads/milo.jpg`, dst.) menunjuk file yang **belum ada** di `data/uploads/` — jadi `photo_url` (`/static/uploads/{filename}`, §10) akan 404. Di T-503/T-505, tangani gambar gagal-muat: bila file tidak ada/404, tampilkan placeholder (jangan error). Opsional: generate 5 gambar dummy pada T-200 agar katalog seed tampil dengan foto nyata.

**Milestone M3:** Demo UI lengkap (shelter & donatur) berjalan end-to-end.

---

## F6 — Simulasi Bitcoin (opsional) (4 jam)

| ID | Tugas | Dependensi | Estimasi | Output | Folder |
|----|-------|-----------|----------|--------|--------|
| T-601 | `⬜` Util generator `tx_hash` & `btc_address` dummy + konversi rate | T-309 | 1 jam | `backend/services/btc_sim.py` | `backend/` |
| T-602 | `⬜` Endpoint E-14 `POST /api/btc/deposit` (gate `ENABLE_SIMULATION`) | T-601 | 1 jam | `backend/routers/btc.py` | `backend/` |
| T-603 | `⬜` Endpoint E-15 status + opsi `confirm` (dev-only) | T-601 | 1 jam | `backend/routers/btc.py` | `backend/` |
| T-604 | `⬜` UI Streamlit: form BTC sim + banner "SIMULASI" | T-602, T-506 | 1 jam | `frontend/pages/donate.py` | `frontend/` |

---

## F7 — Testing & Hardening (10 jam)

| ID | Tugas | Dependensi | Estimasi | Output | Folder |
|----|-------|-----------|----------|--------|--------|
| T-701 | `⬜` Unit test ML: `compute_scores` (rentang, label, confidence) | T-206 | 1.5 jam | `tests/test_scoring.py` | `tests/` |
| T-702 | `⬜` Unit test escrow: semua transisi valid & invalid | T-402 | 1.5 jam | `tests/test_escrow.py` | `tests/` |
| T-703 | `⬜` Integration test API: upload → skor → donasi → ledger (TestClient) | T-309, T-401 | 2.5 jam | `tests/test_api_mvp.py` | `tests/` |
| T-704 | `⬜` Test validasi: nominal di luar RM1–RM5, email duplikat, file invalid | T-309 | 1 jam | `tests/test_validation.py` | `tests/` |
| T-705 | `⬜` Test BTC sim (gate off → 403; alur sukses) | T-603 | 1 jam | `tests/test_btc_sim.py` | `tests/` |
| T-706 | `⬜` Hardening: logging, error handler global, health check DB/model | T-003 | 0.5 jam | `backend/main.py` | `backend/` |
| T-707 | `⬜` **Safeguards**: rate limiting (`slowapi`) + fraud heuristic + JSON access log — architecture §9 | T-309 | 2 jam | `backend/middleware/safeguards.py` | `backend/` |

---

## F8 — Dokumentasi & Demo (5 jam)

| ID | Tugas | Dependensi | Estimasi | Output | Folder |
|----|-------|-----------|----------|--------|--------|
| T-801 | `⬜` `README.md`: cara jalankan backend + frontend + train model | T-706 | 1.5 jam | `README.md` | root |
| T-802 | `⬜` Skrip seed demo 1 perintah (hewan + donatur + donasi contoh) | T-104, T-309 | 1 jam | `scripts/demo_seed.py` | root |
| T-803 | `⬜` Update `docs/spec.md` & `docs/architecture.md` dengan keputusan final | — | 1 jam | `docs/` | `docs/` |
| T-804 | `⬜` Latihan demo (script narasi 3 menit) + verify semua milestone | T-802 | 1.5 jam | catatan demo | `docs/` |

---

## Graf Dependensi (kritis)

```
T-001 → T-002 → T-003 → T-004 ─┬─► F1 (T-101…T-104)
                               └─► F2 (T-200…T-206)

F1 ──► F3 (T-301…T-309) ──► F4 (T-401…T-404)
F2 ──► T-302
F3 ──► F5 (T-501…T-507)
F4 ─► T-507, F6 (T-601…T-604)
F3+F4+F6 ─► F7 (T-701…T-707) ─► F8 (T-801…T-804)
```

**Jalur kritis:** T-001 → T-004 → T-200 → T-201 → T-203/T-205 → T-206 → T-302 → T-304 → T-309 → T-401 → T-403 → T-703 → T-804.

---

## Prioritas bila waktu terbatas (Must-Have Hackathon)

Bila waktu mepet, kerjakan **hanya jalur ini** (≈ 40 jam):

1. T-001, T-002, T-003, T-004
2. T-101, T-102, T-103, T-104
3. T-200, T-201, T-202, T-203, T-204, T-205, T-206
4. T-301, T-302, T-303, T-304, T-305, T-307, T-308, T-309
5. T-401, T-402, T-403
6. T-501, T-502, T-503, T-504, T-505, T-506
7. T-701, T-703

Fitur opsional (F6) dikerjakan **setelah** demo utama stabil.
