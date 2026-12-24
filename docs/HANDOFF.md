# HANDOFF — PawFund (Micro-Donation Matching Engine)

> Dokumen serah-terima untuk agen/sesi berikutnya. Tujuan: **melanjutkan tanpa mengulang
> pekerjaan** yang sudah selesai. Terakhir diperbarui: **2026-12-24**.

- **Repo:** `https://github.com/ginacameuh21/petfinder-fundraiser.git` — branch `master`
- **HEAD saat handoff:** `981a7fd` (working tree **bersih**, sudah di-push ke `origin/master`).
  Untuk **HEAD terkini** selalu jalankan `git log --oneline -1` — dokumen ini tidak di-bump tiap commit.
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

### Dokumentasi yang SUDAH ada

`docs/spec.md`, `docs/architecture.md` (sudah **Plan C / in-process**, §11 keputusan deploy),
`docs/deploy.md`, `docs/cost.md` (klaim biaya $0), `docs/writeup.md` (draft), `docs/tasks.md`,
`docs/demo_video_script.md` (skrip narasi 3 menit), `README.md` (root),
`docs/evidence/{benchmark,rate_limit_loop,api_flow}.txt`.

### Verifikasi terakhir yang dijalankan

- HEAD `f3638fd`: `.venv\Scripts\python.exe -m pytest -q` → **97 passed, 1 skipped** (155 s).
  1 skip = `tests/test_f7_1.py::test_ip_block_after_threshold` (sengaja, `skipif(True)`).
- Commit `5a5205e` (sesi ini) — `py_compile` OK untuk semua file yang diubah; TestClient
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
| **WS2** | **AI Profile/Poster Writer** — fitur premium mikro berbayar untuk pet owner (generate deskripsi/poster hewan) | halaman + endpoint + model pemakaian ulang | 🔴 HIGH (Premium Feature Award) |
| **WS3** | Perkuat notebook & validasi ML | `notebooks/pawfund_kaggle.ipynb` (baseline, metrik, error analysis) | 🔴 HIGH (DS&Modeling 30%) |
| **WS4** | Polish demo & writeup | `docs/writeup.md` + Media Gallery + demo video | 🔴 REQUIRED |
| — | (opsional) `docs/validation.md` & `docs/security.md` | `docs/` | 🟡 LOW |

Catatan penting:
- **`docs/writeup.md` belum menyebut gamifikasi & community engagement** — harus ditambahkan,
  termasuk anti-abuse (dedupe, cap/donor, cap/klien via hash IP, pool terbatas) untuk
  **Community Engagement Award**, dan klaim biaya ~0 untuk **Budget Deployment Award**.
- **Belum ada evidence anti-abuse engagement** (mis. `docs/evidence/engagement_abuse.txt`).
  Contoh sudah terbukti di log TestClient; tinggal dipindah ke file evidence.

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

1. **WS2 — AI Profile/Poster Writer**: halaman baru (mis. `frontend/pages/7_Pet_Writer.py`) +
   endpoint backend, memakai ulang model teks/vision yang sudah ada (biaya ~0). Model monetisasi:
   mikro-pembayaran (simulasi) untuk generate deskripsi/poster berkualitas.
2. **WS3 — notebook**: pastikan `notebooks/pawfund_kaggle.ipynb` end-to-end (seed 42, split
   stratified, macro-F1 / RMSE + baseline, error analysis).
3. **WS4 — writeup & demo**: perbarui `docs/writeup.md` (tambah gamifikasi + engagement +
   angka biaya), susun Media Gallery, rekam video sesuai `docs/demo_video_script.md`.
4. Tambah evidence anti-abuse engagement ke `docs/evidence/`.
5. **Commit + push** hanya bila user meminta.

**Perintah verifikasi cepat:**

```powershell
cd d:\petfinder-fundraiser\petfinder-fundraiser
.\.venv\Scripts\python.exe -m pytest -q          # harapan: 97 passed, 1 skipped
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py   # harapan: "Backend online"
git log --oneline -3                              # harapan: HEAD = 5a5205e
```

---

## 6. Jangan dilakukan (biar tidak mengulang)

- ❌ Membuat Space HF / menambah kembali `Dockerfile` — sudah dibatalkan secara sadar (Plan C).
- ❌ Menjalankan `uvicorn` untuk mode normal — backend berjalan in-process.
- ❌ Menyentuh `st.secrets` di level import, atau menaruh perintah Streamlit sebelum `st.set_page_config`.
- ❌ Menghapus `sys.path.insert(repo_root)` di `frontend/api_client.py`.
- ❌ Mengerjakan ulang UI flags / i18n / gamifikasi / community engagement — semua **sudah selesai**.
- ❌ Commit/push tanpa permintaan eksplisit dari user.
