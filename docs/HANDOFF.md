# HANDOFF — PawFund (Micro-Donation Matching Engine)

> Dokumen serah-terima untuk agen/sesi berikutnya. Tujuan: **melanjutkan tanpa mengulang
> pekerjaan** yang sudah selesai. Terakhir diperbarui: **2026-12-25**.

- **Repo:** `https://github.com/ginacameuh21/petfinder-fundraiser.git` — branch `master`
- **HEAD saat handoff:** jalankan `git log --oneline -1` untuk hash terkini (working tree **bersih**,
  sudah di-push ke `origin/master`). Hash tidak ditulis di sini agar dokumen tidak cepat basi.
- **Lokal:** `d:\petfinder-fundraiser\petfinder-fundraiser`
- **Venv:** `.venv` (lokal Python 3.12; Streamlit Cloud memakai Python **3.11**)
- **Status deploy:** LIVE di Streamlit Community Cloud (satu app, backend in-process)
- **Remote aktif:** `ginacameuh21/petfinder-fundraiser`

---

## 1. Tujuan akhir yang akan dicapai

Hackathon **PetFinder.my "AI Fur Good"** — sistem fundraising digital bertenaga data science/ML.
Deadline submission: **28 Feb 2027**. Submission = 1 Kaggle Writeup (≤1500 kata) + lampiran.

| # | Artefak | Status sekarang |
|---|---------|-----------------|
| 1 | **URL live** yang bisa dites judge dengan input baru | ✅ LIVE (Streamlit Cloud) |
| 2 | **Kaggle notebook** reproducible (end-to-end) | 🟡 ADA (`notebooks/pawfund_kaggle.ipynb`) — belum dipoles/diverifikasi ulang |
| 3 | **Kaggle writeup** ≤1500 kata | 🟡 ADA (`docs/writeup.md`) — **belum mencakup fitur baru** (gamifikasi, engagement/anti-abuse) |
| 4 | **Demo video** ≤3 menit + Media Gallery (cover, screenshot) | ⬜ BELUM direkam (skrip ada di `docs/demo_video_script.md`) |
| 5 | **Public GitHub** (kode di luar notebook) | ✅ Sudah online |

**Rubrik penilaian (100 poin)** — acuan prioritas:
Data Science & Modeling **30%** · Impact & Viability **30%** · Functionality & UX **20%** ·
Operating Cost & Margin **10%** · Writeup & Demo Video **10%**.
**Awards $5k:** Budget Deployment (biaya ~0) · Community Engagement (aksi terverifikasi + anti-bot) ·
Premium Feature (fitur mikro berbayar untuk pet owner).

---

## 2. Yang SUDAH dikerjakan (JANGAN diulang)

### F0–F8-1 — Produk inti + deployment (SELESAI)

| Fase | Isi | Commit |
|------|-----|--------|
| F0–F2 | Setup, pipeline dataset, model ML (MobileNetV3-small vision multi-head + TF-IDF/LogisticRegression teks) | (histori) |
| F3 | Backend API: pets, scoring, donors | (histori) |
| F4 | Donations + escrow (release/refund) | (histori) |
| F5 | Frontend Streamlit: upload, catalog, recommendations, donor + donate | `3cbdcbd`, `930dd8b` |
| F6 | Simulasi Bitcoin (E-14/E-15/E-16) | `1c14651` |
| F7-1 | Safeguards: rate limit + fraud heuristic + access log | `3a2beb4` |
| F7-3 | E2E journey + benchmark + evidence | `2baecb1` |
| F8-1 | Deployment prep + **Plan C** (1 app Streamlit, backend in-process) | `474fabd`, `4e87c3c`, `f3638fd` |

### Pekerjaan setelah F8-1 (SELESAI, sudah di-push)

| Fitur | Isi | Commit |
|-------|-----|--------|
| **i18n** | Seluruh teks UI → **bahasa Inggris** (tanpa teks Indonesia di UI) | `7270a1b` |
| **UI flags** | Frame bendera dihapus; daftar bendera bisa dilipat (`st.expander`) | `868fdc6`, `2b02767` |
| **Gamifikasi donatur** | Poin (`10/donasi + 5/RM`), bintang 1–5 (Newcomer→Legend), kartu badge + progress bar, **leaderboard donatur** | `0254b80` |
| **Community Engagement + anti-abuse** | Aksi terverifikasi (share pet / lengkapi profil / donasi berulang) → **dana sponsor** (simulasi, pool RM500) + poin; filter anti-abuse berlapis; audit `credited`/`rejected` | `5a5205e` |

Rincian commit terakhir (`5a5205e`) — 10 file, +562/−17:
`backend/db/models.py` (`EngagementEvent`), `backend/services/engagement.py`,
`backend/routers/engagement.py`, `backend/schemas/engagement.py`, `backend/main.py` (registrasi router),
`backend/services/gamification.py` (poin engagement masuk total+leaderboard),
`backend/schemas/donors.py` + `backend/routers/donors.py` (`engagement_points`),
`frontend/api_client.py` (`record_engagement`/`get_engagement_summary`),
`frontend/pages/3_Donor_Profile.py` (kartu 🌱 Community Engagement).

### WS2 — AI Profile/Poster Writer (SELESAI, belum di-commit)

Fitur premium mikro (*Premium Feature Award*): pet owner/shelter menulis deskripsi adopsi
(headline + deskripsi + social post + hashtag) **dan** merender **poster PNG** dari foto asli.
Monetisasi: **preview gratis** (teaser + hashtag) → **unlock penuh via mikro-pembayaran simulasi RM2**
(dicatat di ledger `writer_unlocks`, idempoten via UNIQUE `(donor_id, content_key)`).
Semua inference lokal CPU (biaya ~0) — **tanpa LLM/API berbayar**.

| Lapisan | File | Isi |
|---------|------|-----|
| Model | `backend/db/models.py` | `WriterUnlock` (donor_id, pet_id, content_key, tier, amount_myr, status, poster_path, created_at) + UNIQUE `(donor_id, content_key)` |
| Service | `backend/services/writer.py` | `generate_copy()` (template nada + sinyal ML: urgency/emotional/confidence), `preview_of()`, `render_poster()` (Pillow 1080×1350, pita gradient, font TrueType fallback), `content_key()`, `poster_filename()`; `PRICE_MYR = 2.0` |
| Skema | `backend/schemas/writer.py` | `WriterSignals`, `WriterPreview`, `WriterResult` |
| Router | `backend/routers/writer.py` | `GET /api/writer/preview` (30/min, gratis) & `POST /api/writer/generate` (10/min, premium); dukung `pet_id` (katalog) atau input bebas (`name/species/story` + upload foto opsional); poster disimpan di `UPLOAD_DIR` (auto ter-serve statis) |
| Frontend | `frontend/pages/7_Pet_Writer.py` + `frontend/api_client.py` (`writer_preview`/`writer_generate`) + tombol "✨ AI Poster Writer" di `frontend/app.py` | 2 tab (katalog / pet sendiri), tombol preview gratis + unlock RM2, render poster + tombol download |
| Registrasi | `backend/main.py` | `app.include_router(writer.router)` |
| Test | `tests/test_writer.py` | 6 test: preview gratis, validasi nama, generate → unlock+poster, idempoten, donor tak dikenal, preview katalog |

Idempotensi terbukti: pemanggilan ulang `content_key` sama → `already_unlocked=True`,
`amount_myr=0.0`, `receipt_id` identik (poster di-render ulang bila file hilang).

### Dokumentasi yang SUDAH ada

`docs/spec.md`, `docs/architecture.md` (sudah **Plan C / in-process**, §11 keputusan deploy),
`docs/deploy.md`, `docs/cost.md` (klaim biaya $0), `docs/writeup.md` (draft), `docs/tasks.md`,
`docs/demo_video_script.md` (skrip narasi 3 menit), `README.md` (root),
`docs/evidence/{benchmark,rate_limit_loop,api_flow,engagement_abuse}.txt`.

### WS3 — notebook diperkuat + validasi ML (SELESAI)

`notebooks/pawfund_kaggle.ipynb` (23 sel) sekarang juga:
- mengevaluasi **held-out test split** untuk head-1 & head-2 (bukan hanya val);
- punya **§9 Error analysis** baru: contoh false-negative head-1, residual terbesar head-2,
  misclassification teks, + **tabel ringkasan hasil** (baseline vs model);
- §10 Limitations ditambah butir jujur (head-1 lemah; teks sebagian melingkar label keyword).

Metrik test (seed 42, dihitung ulang lokal dari `data/processed/features/*.npy`):

| Model (test) | Metrik | Baseline | Model |
|---|---|---|---|
| Vision head-1 `[healthy, at_risk]` (525) | macro-F1 | 0.46 | **0.49** |
| Vision head-2 `visual_appeal` (300) | RMSE | 0.29 | **0.26** |
| Text urgency `[low,med,high]` (401) | macro-F1 | 0.17 | **0.74** |
| Text tone `[pos,neg]` (401) | macro-F1 | 0.47 | **0.67** |

### WS4 — writeup dipoles + evidence (SELESAI kecuali video)

- `docs/writeup.md` diperbarui (**1494 kata**, ≤1500): tabel validasi → metrik **test-set** nyata +
  paragraf kelemahan model; seksi baru **Community engagement / gamifikasi / premium feature**
  (AI Poster Writer RM2 + idempotensi); butir anti-abuse engagement di seksi safeguards.
- `docs/evidence/engagement_abuse.txt` baru — log nyata (TestClient, DB bersih): 10 credited,
  2 rejected (`DUPLICATE`, `DONOR_DAILY_CAP`), pool −RM13.50.
- ⬜ **Demo video** + Media Gallery masih manual (skrip siap di `docs/demo_video_script.md`).

### Verifikasi terakhir yang dijalankan

- HEAD `f3638fd`: `.venv\Scripts\python.exe -m pytest -q` → **97 passed, 1 skipped** (155 s).
  1 skip = `tests/test_f7_1.py::test_ip_block_after_threshold` (sengaja, `skipif(True)`).
- Sesi WS2: `.venv\Scripts\python.exe -m pytest -q` → **108 passed, 1 skipped** (95 s).
  1 skip = `tests/test_f7_1.py::test_ip_block_after_threshold` (sengaja, `skipif(True)`).
- Commit `5a5205e` (sesi engagement) — `py_compile` OK untuk semua file yang diubah; TestClient
  membuktikan: `share_pet` credited (+5 / RM0.50), duplikat → `rejected DUPLICATE`,
  `complete_profile` credited (+10), summary `verified_actions=2, blocked_actions=1,
  sponsor_funds=1.50, pool_left=498.50`, donor `points=15, engagement_points=15`.
  AppTest halaman Donor Profile → **0 exception**.

---

## 3. Yang BELUM dikerjakan (lanjutkan dari sini)

Urutan 4 workstream yang **sudah disepakati dengan user**:

| WS | Tugas | Output | Prioritas |
|----|-------|--------|-----------|
| **WS1** | Community Engagement + anti-abuse | ✅ **SELESAI** (`5a5205e`) | — |
| **WS2** | **AI Profile/Poster Writer** — fitur premium mikro berbayar untuk pet owner (generate deskripsi/poster hewan) | ✅ **SELESAI** (belum di-commit) | — |
| **WS3** | Perkuat notebook & validasi ML | `notebooks/pawfund_kaggle.ipynb` (baseline, metrik, error analysis) | ✅ **SELESAI** (belum di-commit) |
| **WS4** | Polish demo & writeup | `docs/writeup.md` + Media Gallery + demo video | 🟡 **writeup+evidence SELESAI**; video ⬜ manual |
| — | (opsional) `docs/validation.md` & `docs/security.md` | `docs/` | 🟡 LOW |

Catatan penting:
- **Writeup sekarang sudah mencakup** gamifikasi, community engagement + anti-abuse, dan AI Poster
  Writer (premium RM2) — 1494 kata. Klaim biaya ~0 tetap ada (**Budget Deployment Award**).
- **Bukti anti-abuse engagement** sudah nyata di `docs/evidence/engagement_abuse.txt`.
- **Sisa manual:** rekam **demo video ≤3 menit** + susun **Media Gallery**, lalu isi `VIDEO_ID` di
  `docs/writeup.md` (bagian Links).
- **Sisa opsional (LOW):** `docs/validation.md` & `docs/security.md` (metrik validasi sudah ada di
  notebook + writeup; security ada di `architecture.md` §9 & seksi Safeguards writeup).

---

## 4. Kendala / blocker

| # | Kendala | Detail & solusi |
|---|---------|-----------------|
| 1 | **Policy HF Spaces 2026** | Docker & Gradio wajib PRO ($9/bln); hanya Static gratis → memaksa Plan C. **Jangan kembalikan rencana HF Spaces.** |
| 2 | **`streamlit.exe` diblokir** Windows Application Control | Selalu pakai `.\.venv\Scripts\python.exe -m streamlit run frontend/app.py`. |
| 3 | **`psutil` tidak terinstall** | Ukur memori via `Get-Process -Id <pid> \| Select WorkingSet64,PeakWorkingSet64`. |
| 4 | **`docs/tasks.md` checkbox STALE** | F1–F7 masih `⬜` padahal selesai. Jangan percaya centang di file itu; percaya commit + pytest. |
| 5 | **Test F5-2/3/4 benar-benar jalan** | Karena `api_client` fallback in-process, `_backend_up()` selalu True → AppTest mengeksekusi FastAPI in-process saat collection (test lambat). |
| 6 | **Gotcha Streamlit (jangan diregresi)** | (a) `st.set_page_config` **harus** perintah Streamlit pertama di tiap halaman. (b) Jangan sentuh `st.secrets` saat modul di-import — pakai `load_if_toml_exists()`. (c) `frontend/api_client.py` **wajib** tetap menambahkan repo root ke `sys.path`. |
| 7 | **Stale DB lokal (gitignored, aman)** | `data/pawfund.db` berisi ~255 pets / ~255 donors hasil test. Tidak masuk git. |
| 8 | **Stale local HEAD vs remote** | Selalu `git fetch` dulu; remote = `ginacameuh21/petfinder-fundraiser`, branch `master`. |
| 9 | Sisa waktu | ~2 bulan dari Des 2026 sampai deadline 28 Feb 2027. |

---

## 5. Langkah berikutnya (urutan yang direkomendasikan)

1. **Demo video ≤3 menit + Media Gallery** (satu-satunya artefak submission yang belum ada).
   Rekam sesuai `docs/demo_video_script.md`, unggah, lalu isi `VIDEO_ID` di `docs/writeup.md` (Links).
2. (opsional LOW) `docs/validation.md` & `docs/security.md`.
3. **Commit + push** hanya bila user meminta — WS2/WS3/WS4 saat ini masih *working tree*.
   File baru: `backend/{routers,schemas,services}/writer.py`, `frontend/pages/7_Pet_Writer.py`,
   `tests/test_writer.py`, `docs/evidence/engagement_abuse.txt`.

**Perintah verifikasi cepat:**

```powershell
cd d:\petfinder-fundraiser\petfinder-fundraiser
.\.venv\Scripts\python.exe -m pytest -q          # harapan: 108 passed, 1 skipped
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py   # harapan: "Backend online"
git log --oneline -3                              # 3 commit terakhir di master
```

---

## 6. Jangan dilakukan (biar tidak mengulang)

- ❌ Membuat Space HF / menambah kembali `Dockerfile` — sudah dibatalkan secara sadar (Plan C).
- ❌ Menjalankan `uvicorn` untuk mode normal — backend berjalan in-process.
- ❌ Menyentuh `st.secrets` di level import, atau menaruh perintah Streamlit sebelum `st.set_page_config`.
- ❌ Menghapus `sys.path.insert(repo_root)` di `frontend/api_client.py`.
- ❌ Mengerjakan ulang UI flags / i18n / gamifikasi / community engagement — semua **sudah selesai**.
- ❌ Commit/push tanpa permintaan eksplisit dari user.
