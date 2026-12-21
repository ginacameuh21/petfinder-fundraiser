# PawFund — Deployment Guide

Panduan deploy PawFund agar judge bisa mengakses URL live dan menguji dengan input
baru.

## Arsitektur Deploy (Plan C — satu app)

| Komponen | Platform | Catatan |
|----------|----------|---------|
| **App (UI + API)** | Streamlit Community Cloud | Free; menjalankan `frontend/app.py` |
| **Backend FastAPI** | In-process di dalam app Streamlit | Bukan server terpisah — dipanggil langsung via `TestClient` |
| **Database** | SQLite (`data/pawfund.db`) | Auto-seed saat startup bila kosong |
| **Models** | Di-commit ke GitHub (~11 MB) | 4 file runtime (lihat bawah) |

**Kenapa satu app?**
- HuggingFace Spaces kini **mewajibkan PRO ($9/bln)** untuk Docker & Gradio; hanya *Static*
  yang gratis — dan Static tidak bisa menjalankan Python/FastAPI.
- Backend FastAPI tetap utuh dipakai sebagai library di dalam proses yang sama → tidak ada
  duplikasi logika, cukup **satu platform**.
- Total biaya: **$0** untuk skala hackathon.

> Mode HTTP (backend sebagai server terpisah) masih didukung: set `PAWFUND_API_URL`.
> Bila tidak di-set, app otomatis berjalan in-process.

## File yang Di-commit untuk Deploy

Model runtime (~11 MB total) sengaja di-*un-ignore* di `.gitignore`:
- `models/vision_mobilenetv3_ft.pth` (~9.84 MB)
- `models/tfidf_vectorizer.pkl` (~1 MB)
- `models/text_urgency_cls.pkl` (~220 KB)
- `models/text_tone_cls.pkl` (~74 KB)

Artefak training (`vision_head1_cls.pth`, `vision_head2_reg.pth`, `vision_mobilenetv3.pth`)
**tidak** di-commit karena tidak dipakai runtime.

Foto seed (`data/uploads/milo.jpg`, `bella.jpg`, `rocky.jpg`, `coco.jpg`, `shadow.jpg`)
di-commit agar katalog langsung berisi data contoh. Di mode in-process, frontend membaca
foto ini langsung dari `data/uploads/`.

---

## Deploy (Streamlit Community Cloud)

### 1. Pastikan repo ada di GitHub
Branch `master` sudah berisi `frontend/`, `backend/`, `models/`, `data/uploads/`, dan
`requirements.txt`.

### 2. Buat app Streamlit Cloud
- Buka https://share.streamlit.io → **New app**
- Connect akun GitHub
- Repository: `USERNAME/petfinder-fundraiser`, branch `master`
- **Main file path**: `frontend/app.py`
- **Advanced settings → Python version: 3.11** (wheel `torch==2.5.1+cpu` tersedia)
- Klik **Deploy**

### 3. Tunggu build
- Build ~3–5 menit (unduh torch CPU-only ~200 MB).
- App otomatis membuat tabel + meng-seed **5 pets + 2 donors** saat startup pertama.

### 4. Tidak ada secret yang wajib
Karena backend in-process, **tidak perlu** menyetel `PAWFUND_API_URL`. (Opsional: isi
Settings → Secrets hanya bila sengaja mengarahkan ke backend HTTP terpisah.)

### 5. Test app live
- Buka `https://USERNAME-petfinder-fundraiser.streamlit.app`
- Health check menampilkan "models loaded".
- Upload pet → skor ML muncul; Donate → dana masuk escrow; release/refund berfungsi.

---

## Catatan Sumber Daya

- **RAM**: backend steady ~403 MB, puncak setelah 1 inference ~416 MB. Free tier Streamlit
  Cloud ~1 GB/app → aman.
- **torch CPU-only**: `requirements.txt` mem-pin `torch==2.5.1+cpu` /
  `torchvision==0.20.1+cpu` + `--extra-index-url https://download.pytorch.org/whl/cpu`.
  Ini mencegah pip menarik wheel CUDA (~2.5 GB) yang akan melewati batas memori.
- **Sleep**: app tidur setelah ~12 jam tanpa akses. Buka pertama setelah tidur = cold start
  (~30–60 s untuk load model). Request berikutnya cepat.
- **Filesystem ephemeral**: upload baru & DB hilang saat container di-restart → app kembali
  ke data seed. Ini normal untuk demo.

---

## CORS

Tidak relevan di mode in-process (tidak ada panggilan jaringan). Bila memakai mode HTTP,
backend tetap mengizinkan `http://localhost:8501` dan `https://*.streamlit.app`.

---

## Analisis Biaya

| Layanan | Tier | Biaya/bulan |
|---------|------|-------------|
| Streamlit Cloud | Free | $0 |
| GitHub (kode) | Free | $0 |
| **Total** | | **$0** |

(Untuk 1.000 user aktif/hari, beban compute jauh di bawah batas free tier. Benchmark di
`docs/evidence/benchmark.txt`.)

---

## Troubleshooting

**Build gagal / kehabisan memori saat install**
- Pastikan `requirements.txt` memakai pin `+cpu` dan `--extra-index-url`
  `https://download.pytorch.org/whl/cpu`.
- Pastikan Python version app = 3.11.

**Model gagal dimuat**
- Cek log app untuk `MODEL_UNAVAILABLE`.
- Pastikan 4 file model ada di `models/` (ter-commit, bukan di-ignore).

**Foto tidak muncul**
- Pastikan 5 foto seed ada di `data/uploads/` (ter-commit).

**Import error**
- `frontend/app.py` dan `pages/*.py` menambahkan `frontend/` ke `sys.path`, jadi
  `from api_client import ...` tetap bekerja meski CWD = repo root.

**Cold start lambat**
- Normal setelah app tidur. Buka app beberapa menit sebelum sesi penjurian.

---

## Testing Lokal Sebelum Deploy

```powershell
# Jalankan dari repo root (mensimulasikan Streamlit Cloud, backend in-process)
python -m streamlit run frontend/app.py
# Buka http://localhost:8501
# Alur penuh: upload → catalog → recommendations → donate → release
```

### Mode HTTP (opsional, backend terpisah)

```powershell
# Terminal 1 — backend
uvicorn backend.main:app --port 8000

# Terminal 2 — frontend menunjuk ke backend
$env:PAWFUND_API_URL = "http://localhost:8000"
python -m streamlit run frontend/app.py
```
