# PawFund — Cost Model

> **Rubrik yang dijawab:** *"estimated monthly hosting plus inference cost per 1,000 active
> users relative to expected funds raised."*
> Semua angka di bawah berbasis konfigurasi nyata proyek ini (Plan C — satu app Streamlit,
> backend in-process, model lokal CPU). Tidak ada API berbayar saat runtime.

---

## 1. Ringkasan

| Metrik | Nilai |
|--------|-------|
| **Biaya hosting** | **US$0/bulan** (Streamlit Community Cloud — Free tier) |
| **Biaya inference** | **US$0/bulan** (MobileNetV3-small + TF-IDF/LogReg berjalan lokal di CPU) |
| **Biaya API pihak ketiga** | **US$0** (tidak ada; semua inferensi lokal) |
| **Total biaya per 1.000 active users/bulan** | **US$0** |
| **Registry kode** | GitHub Free — US$0 |

PawFund dirancang agar **biaya operasional ≈ nol** pada skala hackathon. Ini keunggulan
langsung untuk kategori **Budget Deployment**: setiap rupiah donasi dapat disalurkan tanpa
dipotong biaya infrastruktur.

---

## 2. Sumber daya yang benar-benar dipakai

Angka diambil dari `docs/deploy.md` dan `docs/evidence/benchmark.txt`.

| Sumber daya | Nilai terukur | Batas free tier | Utilisasi |
|-------------|---------------|-----------------|-----------|
| RAM steady-state (backend + model loaded) | ~403 MB | ~1 GB/app | ~40% |
| RAM puncak (setelah 1 inference) | ~416 MB | ~1 GB/app | ~42% |
| Ukuran model runtime (4 file) | ~11 MB (disk) | — | — |
| Latensi `GET /api/pets` | p50 5.87 ms · p95 15.87 ms | — | — |
| Latensi `GET /api/recommendations` | p50 12.37 ms · p95 47.52 ms | — | — |
| Latensi `GET /api/health` | p50 3.45 ms | — | — |

Model vision (MobileNetV3-small, 9.84 MB, backbone frozen + head linear) dipilih justru supaya
inference cukup di CPU tanpa GPU.

---

## 3. Estimasi per 1.000 active users

Asumsi konservatif untuk skala hackathon (per bulan):

- 1.000 user aktif/bulan.
- Rata-rata 5 sesi/user/bulan → 5.000 sesi.
- Rata-rata 8 request API/sesi (katalog, detail, rekomendasi, donasi) → **~40.000 request/bulan**.
- ~10% user mengunggah 1 hewan → **~100 inference vision/bulan** (sisanya request ringan DB).

| Komponen | Volume/bulan | Biaya satuan | Subtotal |
|----------|--------------|--------------|----------|
| Hosting app | 1 app | $0 (free tier) | **$0.00** |
| Vision inference (CPU lokal) | ~100 | $0 | **$0.00** |
| Text inference (TF-IDF+LogReg, CPU lokal) | ~100–1.000 | $0 | **$0.00** |
| DB (SQLite, ephemeral) | — | $0 | **$0.00** |
| Blockchain / pembayaran | simulasi | $0 | **$0.00** |
| **TOTAL** | | | **$0.00** |

Beban ~40.000 request/bulan (≈1.3 ribu/hari) dan ~100 inference/bulan jauh di bawah kapasitas
free tier Streamlit Community Cloud. Bahkan pada **10.000 user aktif**, beban masih dalam
kategori yang sama (≈400 ribu request/bulan, ±400–500 inference/bulan) dan tetap **$0**
selama free tier tidak dilampaui.

---

## 4. Kenapa biaya bisa nol (desain, bukan kebetulan)

1. **Inference lokal, bukan API berbayar** — MobileNetV3-small + TF-IDF/LogReg berjalan
   in-process di CPU. Tidak ada panggilan LLM/vision API saat runtime (biaya variabel = $0).
2. **Model kecil & backbone frozen** — vision 9.84 MB, teks < 1.3 MB; hanya head linear yang
   dilatih → inference cepat dan ringan di memori (~403 MB).
3. **Satu platform** — backend FastAPI berjalan di dalam proses Streamlit; tidak ada server
   kedua yang perlu dibayar.
4. **SQLite** — tidak ada biaya database terkelola.
5. **Pembayaran disimulasikan** — tidak ada biaya transaksi gateway.

---

## 5. Risiko biaya & batasannya (jujur)

| Kondisi | Dampak |
|---------|--------|
| Trafik jauh melampaui free tier Streamlit | Perlu tier berbayar atau VPS murah (±US$5–7/bulan) |
| App "tidur" setelah ~12 jam idle | Cold start 30–60 s (bukan biaya, tapi UX) |
| Filesystem ephemeral | Upload/DB hilang saat restart → kembali ke seed (bukan biaya) |
| Full-dataset training / GPU | Hanya untuk *training* (dijalankan di Kaggle gratis), bukan runtime |

**Batas kejujuran:** angka di atas adalah **estimasi berbasis beban**, bukan tagihan nyata yang
terukur. Yang **terukur langsung** hanyalah RAM dan latensi (lihat §2). Karena biaya hosting
memang $0 pada free tier, "biaya per 1.000 user" = **$0** selama berada di dalam batas free tier.

---

## 6. Dibandingkan dana yang diharapkan terkumpul

Model bisnis (lihat `docs/spec.md` §6): donatur membayar RM1–RM5 per transaksi mikro; PetFinder.my
memegang dana dan menyalurkan **95% ke shelter** (fee platform 5%). Karena biaya infrastruktur
PawFund **$0**, maka **seluruh dana yang terkumpul (dikurangi fee platform) dapat disalurkan ke
shelter** — tidak ada pengurangan untuk hosting/inference.

| Skenario | Donasi bersih ke shelter | Biaya PawFund | Rasio biaya : dana |
|----------|--------------------------|---------------|--------------------|
| 1.000 user × 1 donasi RM2 | ~RM1.900 | $0 | 0% |
| 1.000 user × 3 donasi RM2 | ~RM5.700 | $0 | 0% |

*(Angka donasi adalah ilustrasi aritmetika dari model harga, bukan hasil konversi terukur —
lihat disclaimer di `docs/writeup.md`.)*
