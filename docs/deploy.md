# PawFund — Deployment Guide

Panduan deploy PawFund ke platform publik gratis agar judge bisa mengakses URL live
dan menguji dengan input baru.

## Arsitektur Deploy

| Komponen | Platform | Catatan |
|----------|----------|---------|
| **Backend** | HuggingFace Spaces (Docker SDK) | Free tier: 2 vCPU, 16 GB RAM, port **7860** |
| **Frontend** | Streamlit Community Cloud | Auto-deploy dari GitHub, free |
| **Database** | SQLite (`data/pawfund.db`) | Auto-seed saat startup bila kosong |
| **Models** | Di-commit ke GitHub (~11 MB) | 4 file runtime (lihat bawah) |

**Kenapa platform ini?**
- HF Spaces free tier punya RAM 16 GB (Render free hanya 512 MB — terlalu kecil untuk torch).
- Streamlit Cloud terintegrasi native dengan Streamlit.
- Total biaya: **$0** untuk skala hackathon.

## File yang Di-commit untuk Deploy

Model runtime (~11 MB total) sengaja di-*un-ignore* di `.gitignore`:
- `models/vision_mobilenetv3_ft.pth` (~9.84 MB)
- `models/tfidf_vectorizer.pkl` (~1 MB)
- `models/text_urgency_cls.pkl` (~220 KB)
- `models/text_tone_cls.pkl` (~74 KB)

Artefak training (`vision_head1_cls.pth`, `vision_head2_reg.pth`, `vision_mobilenetv3.pth`)
**tidak** di-commit (di-*ignore* juga oleh `.dockerignore`) karena tidak dipakai runtime.

---

## Backend Deploy (HuggingFace Spaces)

### 1. Buat Space
- Buka https://huggingface.co/new-space
- Name: `pawfund-backend`
- SDK: **Docker**
- Visibility: **Public** (judge perlu akses)
- Hardware: CPU basic (free)

### 2. Push kode ke Space

```bash
# Clone space kosong
git clone https://huggingface.co/spaces/USERNAME/pawfund-backend
cd pawfund-backend

# Salin isi repo (sesuaikan path sumber)
# Salin: backend/, ml_model/, data/, models/, requirements.txt, Dockerfile
# Bersihkan data runtime (opsional): data/pawfund.db*, data/access.log, data/uploads/*.jpg (kecuali 5 seed)

git add .
git commit -m "Initial deploy"
git push
```

> Catatan port: Dockerfile memakai `--port 7860` (default HF Spaces). Jangan ubah ke 8000.

### 3. Konfigurasi Space
- Settings tab → **Variables**:
  - `ENABLE_SIMULATION=true`
  - `ESCROW_MODE=true`
  - `LOG_LEVEL=INFO`

### 4. Tunggu build
- Build ~3–5 menit (instalasi torch berat).
- Pantau tab **Logs**. Saat state **Running** → backend live di
  `https://USERNAME-pawfund-backend.hf.space`.

### 5. Test backend live

```bash
curl https://USERNAME-pawfund-backend.hf.space/api/health
# {"status":"ok","db":"up","models_loaded":true}

curl https://USERNAME-pawfund-backend.hf.space/
# {"service":"PawFund API","version":"0.1.0","status":"ok",...}
```

Saat startup pertama, backend otomatis membuat tabel dan meng-seed **5 pets + 2 donors**
(jika DB kosong).

---

## Frontend Deploy (Streamlit Community Cloud)

### 1. Pastikan frontend ada di GitHub
Folder `frontend/` harus up-to-date di repo GitHub:

```bash
git add frontend/
git commit -m "Update frontend for deploy"
git push
```

### 2. Buat app Streamlit Cloud
- Buka https://share.streamlit.io → **New app**
- Connect akun GitHub
- Repository: `USERNAME/petfinder-fundraiser`, branch `master`
- **Main file path**: `frontend/app.py`
- Klik **Deploy**

### 3. Set secret API URL
Dashboard app → **Settings → Secrets**:

```toml
PAWFUND_API_URL = "https://USERNAME-pawfund-backend.hf.space"
```

Simpan → app reload. (Frontend membaca `st.secrets["PAWFUND_API_URL"]`, dengan fallback
ke env var lalu `http://localhost:8000`.)

### 4. Test frontend live
- Buka `https://USERNAME-petfinder-fundraiser.streamlit.app`
- Health check menampilkan "Backend online — models loaded"
- Upload pet → skor ML muncul; Donate → dana masuk escrow.

---

## CORS

Backend mengizinkan:
- `http://localhost:8501` (Streamlit lokal)
- `https://*.streamlit.app` (via `allow_origin_regex`, aman untuk `allow_credentials=True`)

Tidak ada konfigurasi tambahan yang diperlukan di sisi frontend.

---

## Analisis Biaya

| Layanan | Tier | Biaya/bulan |
|---------|------|-------------|
| HF Spaces (backend) | CPU basic free | $0 |
| Streamlit Cloud (frontend) | Free | $0 |
| GitHub (kode) | Free | $0 |
| **Total** | | **$0** |

Untuk 1.000 user aktif/hari:
- Compute: ~50.000 request × ~40 ms ≈ 0.55 jam/hari (jauh di bawah free tier).
- Storage: ~15 MB (model + DB) — dapat diabaikan.

(Benchmark lengkap ada di `docs/evidence/benchmark.txt`.)

---

## Troubleshooting

**Backend gagal start**
- Cek log untuk `MODEL_UNAVAILABLE`.
- Pastikan 4 file model ada di `models/`.
- Pastikan `requirements.txt` terinstal (cek tab Logs).

**Frontend "Backend not reachable"**
- Pastikan secret `PAWFUND_API_URL` = URL backend sebenarnya.
- Verifikasi `/api/health` merespons.
- Cek CORS (backend harus mengizinkan domain streamlit.app).

**Model lambat saat request pertama (~30 s)**
- Normal saat cold start HF Spaces. Request berikutnya cepat (~40 ms).
- (Opsional) ping berkala untuk menjaga space tetap hidup.

**Import error di Streamlit Cloud**
- `frontend/app.py` dan `pages/*.py` sudah menambahkan `frontend/` ke `sys.path`,
  jadi `from api_client import ...` tetap bekerja meski CWD = repo root.

---

## Testing Lokal Sebelum Deploy

```powershell
# Terminal 1 — backend
uvicorn backend.main:app --port 8000

# Terminal 2 — frontend (jalankan dari repo root, mensimulasikan Streamlit Cloud)
streamlit run frontend/app.py

# Buka http://localhost:8501
# Alur penuh: upload → catalog → recommendations → donate → release
```

### Verifikasi Docker (opsional)

```powershell
docker build -t pawfund-backend:test .
docker run -p 7860:7860 pawfund-backend:test
curl http://localhost:7860/api/health
# {"status":"ok","db":"up","models_loaded":true}
```
