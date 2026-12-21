# HANDOFF — PawFund (Micro-Donation Matching Engine)

> Dokumen serah-terima untuk agen/sesi berikutnya. Tujuan: **melanjutkan tanpa mengulang pekerjaan**
> yang sudah selesai. Terakhir diperbarui: 2026-12-21.

- **Repo:** `https://github.com/ginacameuh21/petfinder-fundraiser.git` — branch `master`
- **HEAD saat handoff:** `f3638fd` (working tree bersih)
- **Lokal:** `d:\petfinder-fundraiser\petfinder-fundraiser`
- **Venv:** `.venv` (lokal Python 3.12; Streamlit Cloud memakai Python **3.11**)
- **Status deploy:** LIVE di Streamlit Community Cloud (satu app, backend in-process)

---

## 1. Tujuan akhir yang akan dicapai

Hackathon **PetFinder.my "AI Fur Good"**. Submission butuh 4 artefak:

| # | Artefak | Status |
|---|---------|--------|
| 1 | **URL live** yang bisa dites judge dengan input baru | ✅ SELESAI |
| 2 | **Kaggle notebook** reproducible | ⬜ BELUM |
| 3 | **Kaggle writeup** ≤1500 kata | ⬜ BELUM |
| 4 | **Demo video** ≤3 menit | ⬜ BELUM |

Plus paket dokumentasi pendukung (README, cost, validation, security).

---

## 2. Yang SUDAH dikerjakan

### F0–F7 — Produk inti (SELESAI, 97 test lulus)

| Fase | Isi | Commit |
|------|-----|--------|
| F0–F2 | Setup, dataset pipeline, model ML (MobileNetV3 vision + TF-IDF/LogisticRegression teks) | (histori) |
| F3 | Backend API: pets, scoring, donors | (histori) |
| F4 | Donations + escrow (release/refund) | (histori) |
| F5-1..F5-4 | Frontend Streamlit: upload, catalog, recommendations, donor + donate | `3cbdcbd`, `930dd8b` |
| F6 | Simulasi Bitcoin (E-14/E-15/E-16) | `1c14651` |
| F7-1 | Safeguards: rate limit + fraud heuristic + access log | `3a2beb4` |
| F7-3 | 8 E2E journey + benchmark + evidence | `2baecb1` |

### F8-1 — Deployment Prep (SELESAI)

Commit `474fabd`:
- `IP_BLOCK_THRESHOLD` 20 → 60 (ramah demo)
- DB auto-seed saat lifespan startup (tabel + seed bila kosong)
- Root endpoint `/` untuk health check platform
- CORS `allow_origin_regex=r"https://.*\.streamlit\.app"`
- `.gitignore`: un-ignore **4 model runtime** (~11 MB) — `vision_mobilenetv3_ft.pth`,
  `tfidf_vectorizer.pkl`, `text_urgency_cls.pkl`, `text_tone_cls.pkl`
- 5 foto seed di-commit: `data/uploads/{milo,bella,rocky,coco,shadow}.jpg`

### F8-1 deviasi — Plan C: "satu app Streamlit, backend in-process" (SELESAI)

**Alasan:** HF Spaces sejak 2026 mewajibkan **PRO $9/bln** untuk Docker & Gradio; hanya *Static*
yang gratis (tidak bisa menjalankan Python). Solusi: backend FastAPI dijalankan **di dalam proses
app Streamlit** via `starlette.testclient.TestClient` → tetap **$0**, satu platform.

Commit `4e87c3c` + `f3638fd`:

| File | Perubahan |
|------|-----------|
| `frontend/api_client.py` | Deteksi mode otomatis (ada `PAWFUND_API_URL` → HTTP; kosong → in-process). Resolusi config **lazy**. Repo root ditambahkan ke `sys.path`. |
| `backend/main.py` | `IPBlockMiddleware` dinonaktifkan saat env `PAWFUND_INPROCESS=1` |
| `frontend/components.py` | Baru: `photo_source()` + `render_photo()` → baca foto dari `data/uploads/` (bukan URL) |
| `frontend/pages/1..6` | Ganti `photo_url_full` → `render_photo` |
| `requirements.txt` | Pin `torch==2.5.1+cpu`, `torchvision==0.20.1+cpu` + `--extra-index-url .../whl/cpu` |
| `.streamlit/config.toml` | BARU — tema terang (`base = "light"`) |
| `docs/deploy.md`, `.env.example` | Ditulis ulang untuk 1 app |
| `Dockerfile`, `.dockerignore` | **DIHAPUS** |

### Verifikasi terakhir (dijalankan di HEAD `f3638fd`)

- `.venv\Scripts\python.exe -m pytest -q` → **97 passed, 1 skipped** (155 s)
- 1 skip = `tests/test_f7_1.py::test_ip_block_after_threshold` (`@pytest.mark.skipif(True, ...)`, sengaja)
- AppTest `frontend/app.py` → **0 exception**, "Backend online — models loaded", tanpa error UI
- `python -m streamlit run frontend/app.py` → HTTP 200
- Evidence: `docs/evidence/{benchmark,rate_limit_loop,api_flow}.txt`

Benchmark F7-3 (dari evidence): `GET /api/health` p50 3.45 ms · `GET /api/pets` 5.87 ms ·
`GET /api/pets/{id}` 4.61 ms · `GET /api/recommendations` 12.37 ms.

---

## 3. Yang BELUM dikerjakan

| ID | Tugas | Output | Prioritas |
|----|-------|--------|-----------|
| **F8-2** | Docs package | `README.md` (root, **belum ada**), `docs/cost.md`, `docs/validation.md`, `docs/security.md` | 🟡 HIGH |
| **T-803** | Update `docs/spec.md` + `docs/architecture.md` dengan keputusan final | `docs/` | bagian F8-2 |
| **T-802** | Seed demo 1 perintah | `scripts/demo_seed.py` (**belum ada**; folder `scripts/` **sudah ada** — isi: `benchmark.py`, `rate_limit_loop.py`, `api_flow.py`) | opsional |
| **F8-3** | Kaggle notebook reproducible | `notebooks/*.ipynb` (belum ada) | 🔴 REQUIRED |
| **F8-4** | Kaggle writeup ≤1500 kata | — | 🔴 REQUIRED |
| **F8-5** | Demo video ≤3 menit | — | 🔴 REQUIRED |

**Spesifik T-803 (agar tidak salah arah):**
- `docs/architecture.md` §1 baris ~27–28 masih menulis *"Streamlit hanya berbicara dengan FastAPI
  melalui HTTP"* → perbarui: default kini **in-process**, HTTP hanya mode opsional.
- §10 "Static Files (penyajian foto)" → frontend kini membaca file lokal dari `data/uploads/`,
  bukan via HTTP static.
- Tambahkan bagian keputusan deploy: **1 app Streamlit Cloud**, Docker/HF Spaces dibatalkan (+alasan).
- `docs/spec.md` baris 6 masih menulis *"**Status:** Fase Perencanaan (belum menulis kode)"* → sudah tidak akurat, perbarui.

---

## 4. Kendala / blocker

| # | Kendala | Detail & solusi |
|---|---------|-----------------|
| 1 | **Policy HF Spaces 2026** | Docker & Gradio wajib PRO ($9/bln); hanya Static gratis → memaksa Plan C. **Jangan kembalikan rencana HF Spaces.** |
| 2 | **`streamlit.exe` diblokir** Windows Application Control | Selalu pakai `python -m streamlit run ...`. |
| 3 | **`psutil` tidak terinstall** | Ukur memori via `Get-Process -Id <pid> \| Select WorkingSet64,PeakWorkingSet64`. |
| 4 | **`docs/tasks.md` checkbox STALE** | F1–F7 masih `⬜` padahal selesai. Jangan percaya centang di file itu; percaya commit + pytest. |
| 5 | **Test F5-2/3/4 kini benar-benar jalan** | Dulu di-skip ("Backend not running"). Karena `api_client` fallback in-process, `_backend_up()` selalu True → AppTest mengeksekusi FastAPI in-process saat collection. Test jadi lebih lama. |
| 6 | **Gotcha Streamlit (jangan diregresi)** | (a) `st.set_page_config` **harus** perintah Streamlit pertama di tiap halaman. (b) Jangan sentuh `st.secrets` saat modul di-import — pakai `load_if_toml_exists()`. (c) `frontend/api_client.py` **wajib** tetap menambahkan repo root ke `sys.path`, kalau tidak Streamlit Cloud gagal `ModuleNotFoundError: backend`. |
| 7 | Sisa lokal (gitignored, aman) | `data/uploads/` berisi ~700 gambar hasil test; `data/pawfund.db` berisi **839 pets / 818 donors** (diverifikasi ulang 2026-12-21). Tidak masuk git. |
| 8 | Sisa waktu | ~2,5 bulan dari Des 2026. |

---

## 5. Langkah berikutnya

1. **F8-2** — buat `README.md` (root), `docs/cost.md`, `docs/validation.md`, `docs/security.md`.
   Data siap pakai: benchmark F7-3, 97 passed/1 skipped, 8 E2E journey, safeguards §9.
2. **T-803** — edit `docs/architecture.md` §1/§10 + tambahkan bagian deploy (Plan C).
3. **T-802** (opsional) — `scripts/demo_seed.py`.
4. **F8-3** — notebook Kaggle: reproduksi dari `data/make_splits.py` + `ml_model/` + training.
5. **F8-4** — writeup ≤1500 kata (sertakan URL live + benchmark + cost $0).
6. **F8-5** — video demo ≤3 menit (upload pet → skor → katalog → rekomendasi → donate → release escrow).

**Perintah verifikasi cepat:**

```powershell
cd d:\petfinder-fundraiser\petfinder-fundraiser
.\.venv\Scripts\python.exe -m pytest -q     # harapan: 97 passed, 1 skipped
python -m streamlit run frontend/app.py      # harapan: "Backend online"
git log --oneline -3                         # harapan: HEAD = f3638fd
```

---

## 6. Jangan dilakukan (biar tidak mengulang)

- ❌ Membuat Space HF / menambah kembali `Dockerfile` — sudah dibatalkan secara sadar.
- ❌ Menjalankan `uvicorn` untuk mode normal — backend berjalan in-process.
- ❌ Menyentuh `st.secrets` di level import, atau menaruh perintah Streamlit sebelum `st.set_page_config`.
- ❌ Menghapus `sys.path.insert(repo_root)` di `frontend/api_client.py`.
- ❌ Mengubah logika endpoint bisnis — semuanya sudah lulus test.
- ❌ Commit/push tanpa permintaan eksplisit dari user.
