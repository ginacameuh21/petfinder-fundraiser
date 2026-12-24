"""Shared Streamlit components untuk frontend PawFund."""

from html import escape
from pathlib import Path
from typing import Optional, Union

import streamlit as st

# Direktori foto (repo root / data / uploads) — dipakai mode in-process.
_UPLOAD_DIR = Path(__file__).resolve().parent.parent / "data" / "uploads"

# Gambar latar hero (halaman utama) — di-blur oleh CSS.
_HERO_IMAGE_NAME = "camp.jpeg"

# Warna badge per label urgensi: (background, foreground, ikon).
_BADGE_STYLE = {
    "Critical": ("#FEE2E2", "#DC2626", "🔴"),
    "High": ("#FFEDD5", "#EA580C", "🟠"),
    "Medium": ("#FEF9C3", "#CA8A04", "🟡"),
    "Low": ("#DCFCE7", "#16A34A", "🟢"),
}

_CUSTOM_CSS = """
<style>
/* ---------------- Global ---------------- */
.stApp {
  background: linear-gradient(180deg, #FFF8F1 0%, #FFFFFF 360px);
}
html, body, [class*="css"] {
  font-family: 'Segoe UI', 'Inter', system-ui, -apple-system, sans-serif;
}
.block-container {
  padding-top: 2.4rem; padding-bottom: 3rem;
  max-width: 1400px; margin-left: auto; margin-right: auto;
}

/* ---------------- Sidebar ---------------- */
[data-testid="stSidebar"] {
  background: #FFFBF6;
  border-right: 1px solid rgba(232,163,61,0.18);
}

/* ---------------- Hero ---------------- */
/* Hero = `st.container(key="pf_hero")` → kelas `.st-key-pf_hero` (stVerticalBlock).
   Foto latar = elemen `st.image` ASLI yang diposisikan absolut MENGISI SELURUH
   kotak hero (HTML/CSS di dalam st.markdown tidak bisa: sanitizer Streamlit
   membuang atribut `style` inline dan setiap `data:` URI). Teks hero dibiarkan
   dalam aliran normal di dalam flex hero sehingga selalu terpusat dan TIDAK
   terpengaruh posisi gambar. */
.st-key-pf_hero {
  position: relative;
  min-height: 300px;
  border-radius: 22px;
  overflow: hidden;
  margin-bottom: 24px;
  box-shadow: 0 18px 40px rgba(255,107,107,0.28);
  /* Fallback bila gambar latar tidak tersedia: gradien hangat. */
  background: linear-gradient(135deg, #FF9A6B 0%, #FF6B6B 48%, #E8A33D 100%);
  /* stVerticalBlock sudah flex-column → cukup pusatkan + hilangkan jarak antar anak. */
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 0 !important;
  padding: 0 44px;
}
/* Elemen gambar adalah anak PERTAMA hero (st.image dipanggil sebelum st.markdown),
   dan seluruh rantai pembungkusnya berupa `<div>`. Pakukan element-container
   milik gambar beserta SELURUH div di dalamnya agar memenuhi kotak hero dengan
   `position:absolute`. Dengan begitu foto keluar dari aliran flex → teks hero
   tetap di posisi semula (terpusat) dan foto menutupi SELURUH kotak hero. */
.st-key-pf_hero > [data-testid="stElementContainer"]:first-child,
.st-key-pf_hero > [data-testid="stElementContainer"]:first-child div {
  position: absolute !important;
  inset: 0 !important;
  width: 100% !important;
  height: 100% !important;
  max-width: none !important;
  margin: 0 !important;
  padding: 0 !important;
}
/* Foto mengisi pembungkusnya (kini sebesar hero) lalu di-blur. `!important`
   mengalahkan `style` inline yang ditulis Streamlit pada elemen gambar. */
.st-key-pf_hero [data-testid="stImage"] img {
  position: static !important;
  display: block !important;
  width: 100% !important;
  height: 100% !important;
  max-width: none !important;
  object-fit: cover !important;
  border-radius: 0 !important;
  filter: brightness(0.88) saturate(1.05);
  transform: scale(1.06);
}
/* Tombol fullscreen pada foto latar tidak perlu (foto dekoratif). */
.st-key-pf_hero [data-testid="stImage"] button { display: none !important; }
/* Lapisan gelap hangat agar teks putih tetap terbaca di atas foto. */
.st-key-pf_hero::before {
  content: "";
  position: absolute; inset: 0; z-index: 1; pointer-events: none;
  background: linear-gradient(120deg, rgba(43,33,24,0.66) 0%, rgba(255,107,107,0.36) 55%, rgba(232,163,61,0.40) 100%);
}
/* Teks hero: aliran normal di dalam flex hero → tetap di posisi semula,
   tidak terdorong oleh gambar (gambar sudah keluar dari aliran). Padding
   vertikal menjaga tinggi hero bila `min-height` tidak diterapkan. */
.pf-hero-content {
  position: relative; z-index: 2;
  width: 100%; color: #fff;
  padding: 48px 0;
}
.pf-hero-content h1 {
  font-size: 2.7rem; font-weight: 800; margin: 0 0 8px 0;
  color: #fff; letter-spacing: -0.6px; line-height: 1.1;
}
.pf-hero-content p {
  font-size: 1.15rem; margin: 0; opacity: 0.96;
  max-width: 660px; line-height: 1.5;
}
.pf-hero-content .pf-pills { margin-top: 20px; display: flex; gap: 10px; flex-wrap: wrap; }
.pf-pill {
  background: rgba(255,255,255,0.22);
  border: 1px solid rgba(255,255,255,0.38);
  padding: 6px 15px; border-radius: 999px;
  font-size: 0.85rem; font-weight: 600; color: #fff;
}

/* ---------------- Cards ---------------- */
div[data-testid="stVerticalBlockBorderWrapper"] {
  border-radius: 18px !important;
  border: 1px solid rgba(232,163,61,0.22) !important;
  /* Padding bawaan Streamlit hanya ~15px → terlalu mepet. Perbesar agar ada
     ruang aman antara garis kartu dan elemen di dalamnya. */
  padding: 22px 24px 24px !important;
  box-shadow: 0 4px 16px rgba(0,0,0,0.05);
  background: #fff;
  /* PENTING: jangan pakai `transform` untuk efek angkat. `transform` pada leluhur
     membuat containing block untuk `position: fixed`, sehingga overlay fullscreen
     bawaan st.image (position: fixed) terkurung di dalam kartu dan tidak tampil
     penuh layar. Pakai `top` + `position: relative` sebagai gantinya. */
  position: relative;
  top: 0;
  transition: top .18s ease, box-shadow .18s ease, border-color .18s ease;
}
div[data-testid="stVerticalBlockBorderWrapper"]:hover {
  top: -4px;
  box-shadow: 0 16px 34px rgba(0,0,0,0.12);
  border-color: rgba(255,107,107,0.45) !important;
}

/* ---------------- Images ---------------- */
[data-testid="stImage"] { margin-bottom: 6px; }
[data-testid="stImage"] img {
  display: block;
  border-radius: 14px;
  object-fit: cover;
  width: 100%;
}
.pf-noimg {
  background: #F6F1EA; border-radius: 14px; padding: 52px 0;
  text-align: center; color: #B9AA98; font-weight: 600;
}
/* ---------------- Currency flags ---------------- */
/* Bendera kecil di pemilih mata uang. Kontainer `st.container(key="pf_currency_list")`
   mendapat kelas `.st-key-pf_currency_list`; aturan ini MENGALAHKAN aturan
   stImage global di atas (width:100%) sehingga bendera tetap kecil. */
[class*="st-key-pf_currency_list"] [data-testid="stImage"] { margin-bottom: 0 !important; }
[class*="st-key-pf_currency_list"] [data-testid="stImage"] img {
  width: 30px !important;
  height: 20px !important;
  max-width: 30px !important;
  min-width: 30px !important;
  border-radius: 3px !important;
  object-fit: cover !important;
  display: block !important;
  margin-top: 4px;
}
/* Kunci lebar KOLOM bendera (anak pertama setiap baris) agar tidak menyusut di
   layar lebar. Tanpa ini kolom mengecil → gambar bendera terpotong/hilang. */
[class*="st-key-pf_currency_list"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child {
  flex: 0 0 36px !important;
  width: 36px !important;
  min-width: 36px !important;
  max-width: 36px !important;
}
/* Tombol fullscreen pada bendera tidak perlu (gambar dekoratif kecil). */
[class*="st-key-pf_currency_list"] [data-testid="stImage"] button { display: none !important; }
/* Daftar mata uang tidak butuh "frame" kotak kartu. Aturan kartu global di atas
   (`div[data-testid="stVerticalBlockBorderWrapper"]`) memberi border/background/
   padding ke SEMUA wrapper — termasuk container daftar, tiap kolom bendera, dan
   tiap kolom checkbox. Semua frame itu dihapus di sini (beserta efek hover-nya). */
[class*="st-key-pf_currency_list"] [data-testid="stVerticalBlockBorderWrapper"],
[class*="st-key-pf_currency_list"] [data-testid="stVerticalBlockBorderWrapper"]:hover {
  border: none !important;
  border-radius: 0 !important;
  background: transparent !important;
  box-shadow: none !important;
  padding: 0 !important;
  top: 0 !important;
}
/* Wrapper container terluar (garis besar + area scroll) berada DI ATAS elemen
   ber-key, jadi tak terjangkau selector keturunan di atas → sasar lewat :has(). */
[data-testid="stVerticalBlockBorderWrapper"]:has([class*="st-key-pf_currency_list"]),
[data-testid="stVerticalBlockBorderWrapper"]:has([class*="st-key-pf_currency_list"]):hover {
  border: none !important;
  border-radius: 0 !important;
  background: transparent !important;
  box-shadow: none !important;
  padding: 0 !important;
  top: 0 !important;
}

/* ---------------- Card typography ---------------- */
.pf-card-head {
  display: flex; align-items: center; justify-content: space-between;
  gap: 10px; margin-top: 4px;
}
.pf-card-name { font-size: 1.35rem; font-weight: 800; color: #2B2118; }
.pf-card-meta { font-size: 0.85rem; color: #8A7A66; margin-top: 4px; }
.pf-card-story {
  font-size: 0.9rem; color: #5B4E42; margin-top: 14px; line-height: 1.55;
}
.pf-badge {
  display: inline-block; padding: 4px 12px; border-radius: 999px;
  font-size: 0.78rem; font-weight: 700; letter-spacing: .2px;
  white-space: nowrap;
}
.pf-rank {
  display: inline-block; background: linear-gradient(135deg,#FF8A5B,#FF6B6B);
  color: #fff; font-weight: 800; border-radius: 10px;
  padding: 2px 11px; font-size: 0.9rem; margin-right: 8px;
}

/* ---------------- Stat chips ---------------- */
.pf-stats { display: flex; gap: 8px; margin: 12px 0 4px; }
.pf-stat {
  flex: 1; min-width: 0; background: #FFF8F1; border-radius: 12px; padding: 10px 8px;
  text-align: center; border: 1px solid rgba(232,163,61,0.20);
}
.pf-stat-val { display: block; font-size: 1.15rem; font-weight: 800; color: #E8590C; }
.pf-stat-lbl {
  display: block; font-size: 0.66rem; text-transform: uppercase;
  letter-spacing: .3px; color: #8A7A66; white-space: nowrap;
  overflow: hidden; text-overflow: ellipsis;
}

/* ---------------- Buttons ---------------- */
.stButton > button {
  border-radius: 10px;
  border: 1px solid rgba(255,107,107,0.35);
  font-weight: 600;
  transition: all .15s ease;
}
.stButton > button:hover {
  border-color: #FF6B6B;
  color: #FF6B6B;
}
.stButton > button[kind="primary"] {
  background: linear-gradient(135deg,#FF8A5B,#FF6B6B);
  border: none; color: #fff;
}
.stButton > button[kind="primary"]:hover { color: #fff; opacity: .92; }

/* ---------------- Section title ---------------- */
.pf-section {
  font-size: 1.5rem; font-weight: 800; color: #2B2118;
  margin: 8px 0 4px 0;
}

/* ---------------- Donor badge (gamification) ---------------- */
.pf-badgecard {
  border-radius: 16px; padding: 16px 18px; margin: 6px 0 14px;
  background: linear-gradient(135deg,#FFF3E6,#FFE8D6);
  border: 1px solid rgba(232,163,61,0.35);
}
.pf-badgecard-stars { font-size: 1.7rem; letter-spacing: 3px; line-height: 1.1; color: #E8590C; }
.pf-badgecard-title { font-weight: 800; color: #2B2118; font-size: 1.1rem; margin-top: 2px; }
.pf-badgecard-sub { color: #8A7A66; font-size: 0.85rem; margin-top: 2px; }
.pf-inline-badge {
  display: inline-flex; align-items: center; gap: 8px;
  background: #FFF3E6; border: 1px solid rgba(232,163,61,0.35);
  border-radius: 999px; padding: 4px 14px; font-weight: 700;
  color: #B45309; font-size: 0.9rem; margin-bottom: 8px;
}
</style>
"""


def inject_css() -> None:
    """Suntikkan CSS tema kustom ke halaman (termasuk gaya hero)."""
    st.markdown(_CUSTOM_CSS, unsafe_allow_html=True)


def hero(title: str, subtitle: str, pills: Optional[list[str]] = None) -> None:
    """Render hero banner: foto latar blur + gradien hangat overlay.

    Foto latar berupa elemen `st.image` ASLI (bukan cara HTML/CSS di dalam
    st.markdown). Diposisikan sebagai latar + di-blur oleh CSS `.st-key-pf_hero`
    di `_CUSTOM_CSS`; teks hero ditumpuk di atasnya.
    """
    pill_html = ""
    if pills:
        pill_html = '<div class="pf-pills">' + "".join(
            f'<span class="pf-pill">{escape(p)}</span>' for p in pills
        ) + "</div>"
    bg_path = _UPLOAD_DIR / _HERO_IMAGE_NAME
    with st.container(key="pf_hero"):
        if bg_path.is_file():
            st.image(bg_path.read_bytes(), use_container_width=True)
        st.markdown(
            f'<div class="pf-hero-content"><h1>{escape(title)}</h1>'
            + f"<p>{escape(subtitle)}</p>{pill_html}</div>",
            unsafe_allow_html=True,
        )


def section_title(text: str) -> None:
    """Judul seksi yang konsisten dengan tema."""
    st.markdown(f'<div class="pf-section">{escape(text)}</div>', unsafe_allow_html=True)


def simulation_banner():
    """Tampilkan peringatan SIMULASI (per architecture §6.3 / spec §6.5)."""
    st.warning(
        "⚠️ **SIMULATION — not real money.** "
        "All donations, escrow, and payments in this app are simulated. "
        "No money actually changes hands."
    )


def show_api_error(err):
    """Tampilkan APIError dengan rapi."""
    st.error(f"**Error [{err.code}]**: {err.message}")
    if err.details:
        with st.expander("Detail"):
            st.json(err.details)


def photo_source(photo_url: str) -> Optional[Union[bytes, str]]:
    """Sumber gambar untuk `st.image`.

    * Mode in-process (Streamlit Cloud, tanpa HTTP): baca bytes langsung dari
      `data/uploads/` → tidak butuh server backend terpisah.
    * Mode HTTP: pakai URL absolut ke backend.
    Mengembalikan None bila tidak ada gambar yang bisa ditampilkan.
    """
    if not photo_url:
        return None
    if photo_url.startswith("http"):
        return photo_url

    filename = photo_url.rstrip("/").split("/")[-1]
    path = _UPLOAD_DIR / filename
    if not path.is_file():
        # Fallback: nama file di DB mungkin berbeda versi (mis. `milo.jpg` vs
        # `milo_1.jpg`). Cari kandidat dengan *stem* yang sama.
        stem = Path(filename).stem.split("_")[0]
        candidates = sorted(
            p
            for p in _UPLOAD_DIR.glob(f"{stem}*")
            if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
        )
        if candidates:
            path = candidates[0]
    if path.is_file():
        return path.read_bytes()

    # File lokal tak ada: hanya berguna bila backend berjalan sebagai server HTTP.
    from api_client import absolute_url, is_inprocess

    if is_inprocess():
        return None
    return absolute_url(photo_url)


def render_photo(photo_url: str) -> None:
    """Render foto pet; tampilkan placeholder bila file tak ditemukan."""
    src = photo_source(photo_url)
    if src is not None:
        st.image(src, use_container_width=True)
    else:
        st.markdown(
            '<div class="pf-noimg">📷 Photo coming soon</div>', unsafe_allow_html=True
        )


def donor_selector(client):
    """Render donor selector di sidebar; return donor_id atau None.

    Donor ditentukan lewat login di halaman Donor Profile (menyimpan
    `current_donor_id` di session state), bukan lewat input angka manual.
    """
    st.sidebar.markdown("---")
    st.sidebar.subheader("👤 Current Donor")

    donor_id = st.session_state.get("current_donor_id")
    if donor_id:
        name = st.session_state.get("current_donor_name")
        if name:
            st.sidebar.success(f"Acting as: **{name}** (ID: {donor_id})")
        else:
            st.sidebar.info(f"Donor ID {donor_id} (not yet verified)")
        return donor_id

    st.sidebar.info("No donor selected. Visit **Donor Profile** to register or login.")
    if st.sidebar.button(
        "🔑 Login / Register",
        use_container_width=True,
        key="sidebar_login_btn",
    ):
        st.switch_page("pages/3_Donor_Profile.py")
    return None


def urgency_color(label: Optional[str]) -> str:
    """Map urgency label ke indikator emoji."""
    return {
        "Critical": "🔴",
        "High": "🟠",
        "Medium": "🟡",
        "Low": "🟢",
    }.get(label or "", "⚪")


def urgency_badge(label: Optional[str]) -> str:
    """HTML badge berwarna untuk label urgensi."""
    bg, fg, icon = _BADGE_STYLE.get(label or "", ("#F1F5F9", "#64748B", "⚪"))
    text = f"{icon} {escape(label)}" if label else "⚪ Not scored"
    return (
        f'<span class="pf-badge" style="background:{bg};color:{fg};">{text}</span>'
    )


def _stars_str(stars: int, total: int = 5) -> str:
    """Representasi bintang terisi + kosong, mis. ★★★☆☆."""
    stars = max(0, min(total, int(stars or 0)))
    return "★" * stars + "☆" * (total - stars)


def donor_badge_card(donor: dict, total_stars: int = 5) -> None:
    """Kartu badge donatur: bintang, poin, dan progres ke bintang berikutnya."""
    stars = int(donor.get("stars", 0) or 0)
    points = int(donor.get("points", 0) or 0)
    label = donor.get("level_label") or "Newcomer"
    counted = int(donor.get("counted_donations", 0) or 0)

    st.markdown(
        f'<div class="pf-badgecard">'
        f'<div class="pf-badgecard-stars">{_stars_str(stars, total_stars)}</div>'
        f'<div class="pf-badgecard-title">{escape(label)} · {points} points</div>'
        f'<div class="pf-badgecard-sub">{counted} counted donations · '
        f'RM {float(donor.get("total_donated", 0) or 0):.2f} total donated</div>'
        f"</div>",
        unsafe_allow_html=True,
    )

    next_points = donor.get("next_star_points")
    if next_points is not None:
        progress = float(donor.get("star_progress", 0.0) or 0.0)
        next_label = donor.get("next_level_label") or "next tier"
        st.progress(
            min(1.0, max(0.0, progress)),
            text=f"Next: {next_label} at {int(next_points)} points",
        )
    else:
        st.caption("🌟 Top tier reached — thank you for your generosity!")


def donor_badge_line(donor: dict, total_stars: int = 5) -> None:
    """Badge ringkas satu baris untuk donatur (mis. di Catalog/Recommendations)."""
    stars = int(donor.get("stars", 0) or 0)
    points = int(donor.get("points", 0) or 0)
    label = donor.get("level_label") or "Newcomer"
    st.markdown(
        f'<div class="pf-inline-badge">'
        f'<span>{_stars_str(stars, total_stars)}</span>'
        f'<span>{escape(str(donor.get("name", "")))} · {escape(label)} · '
        f"{points} pts</span>"
        f"</div>",
        unsafe_allow_html=True,
    )


def _pet_summary(
    pet: dict,
    *,
    rank: Optional[int] = None,
    match_score: Optional[float] = None,
    reason: Optional[str] = None,
    full_story: bool = False,
) -> None:
    """Render blok ringkasan hewan (judul, meta, statistik, progres, cerita)."""
    # Judul + badge urgensi.
    rank_html = f'<span class="pf-rank">#{rank}</span>' if rank else ""
    st.markdown(
        f'<div class="pf-card-head">'
        f'<span class="pf-card-name">{rank_html}{escape(str(pet.get("name", "")))}</span>'
        f"{urgency_badge(pet.get('urgency_label'))}"
        f"</div>",
        unsafe_allow_html=True,
    )

    meta = " · ".join(
        filter(None, [pet.get("species"), pet.get("breed"), pet.get("location")])
    )
    if meta:
        st.markdown(f'<div class="pf-card-meta">{escape(meta)}</div>', unsafe_allow_html=True)
    if pet.get("shelter_name"):
        st.markdown(
            f'<div class="pf-card-meta">🏠 {escape(str(pet["shelter_name"]))}</div>',
            unsafe_allow_html=True,
        )

    # Chip statistik skor.
    stats: list[tuple[str, str]] = []
    if match_score is not None:
        stats.append(("Match", f"{match_score:.2f}"))
    if pet.get("urgency_score") is not None:
        stats.append(("Urgency", f'{pet["urgency_score"]:.0f}'))
    if pet.get("emotional_appeal") is not None:
        stats.append(("Appeal", f'{pet["emotional_appeal"]:.0f}'))
    if pet.get("confidence") is not None:
        stats.append(("Confidence", f'{pet["confidence"]:.2f}'))

    if not stats:
        # Belum diskor → tampilkan konteks agar kartu tetap informatif.
        if pet.get("days_in_shelter") is not None:
            stats.append(("Days in shelter", str(pet["days_in_shelter"])))
        if pet.get("age_months") is not None:
            months = int(pet["age_months"])
            stats.append(("Age", f"{months}mo" if months < 24 else f"{months // 12}yr"))
        if pet.get("medical_condition"):
            stats.append(("Medical", str(pet["medical_condition"]).title()))

    if stats:
        st.markdown(
            '<div class="pf-stats">'
            + "".join(
                f'<div class="pf-stat"><span class="pf-stat-val">{v}</span>'
                f'<span class="pf-stat-lbl">{k}</span></div>'
                for k, v in stats
            )
            + "</div>",
            unsafe_allow_html=True,
        )

    if pet.get("is_indicative"):
        st.caption("⚠️ Score indicative only (low confidence)")

    # Progres donasi.
    if pet.get("target_amount", 0) > 0:
        raised = pet.get("raised_amount", 0)
        pct = raised / pet["target_amount"]
        st.progress(
            min(pct, 1.0),
            text=f"RM {raised:.0f} of RM {pet['target_amount']:.0f}  ·  {pct*100:.0f}%",
        )

    # Cerita (dipotong di kartu, penuh di modal).
    story = pet.get("story", "") or ""
    if full_story:
        st.markdown(
            f'<div class="pf-card-story">{escape(story)}</div>', unsafe_allow_html=True
        )
    else:
        st.markdown(
            f'<div class="pf-card-story">{escape(story[:180])}'
            f'{"..." if len(story) > 180 else ""}</div>',
            unsafe_allow_html=True,
        )

    if reason:
        st.caption(f"💡 {reason}")


@st.dialog("🔍 Enlarged photo", width="large")
def _image_dialog(pet: dict) -> None:
    """Lightbox: tampilkan foto hewan ukuran besar."""
    st.markdown(f"#### {escape(str(pet.get('name', '')))}")
    src = photo_source(pet.get("photo_url"))
    if src is not None:
        st.image(src, use_container_width=True)
    else:
        st.info("No photo available for this pet.")
    if st.button("✖ Close", use_container_width=True, key=f"zoom_close_{pet.get('id')}"):
        st.session_state.pop("pet_modal", None)
        st.rerun()


@st.dialog("🐾 Pet details", width="large")
def _detail_dialog(pet: dict) -> None:
    """Modal detail hewan (menggantikan panel inline lama)."""
    src = photo_source(pet.get("photo_url"))
    if src is not None:
        st.image(src, use_container_width=True)
    else:
        st.markdown('<div class="pf-noimg">📷 No photo yet</div>', unsafe_allow_html=True)

    _pet_summary(pet, full_story=True)

    col1, col2 = st.columns(2)
    with col1:
        if st.button(
            "💝 Donate",
            type="primary",
            use_container_width=True,
            key=f"detail_donate_{pet.get('id')}",
        ):
            st.session_state.selected_pet_id = pet.get("id")
            st.session_state.pet_modal_goto = "pages/5_Donate.py"
            st.session_state.pop("pet_modal", None)
            st.rerun()
    with col2:
        if st.button(
            "✖ Close",
            use_container_width=True,
            key=f"detail_close_{pet.get('id')}",
        ):
            st.session_state.pop("pet_modal", None)
            st.rerun()


def render_pet_modal() -> None:
    """Buka modal hewan (foto/detail) bila diminta oleh sebuah kartu.

    Panggil sekali di level halaman (bukan di dalam kartu). Menangani juga
    navigasi tertunda (mis. tombol Donate di dalam modal) via `st.switch_page`.
    """
    goto = st.session_state.pop("pet_modal_goto", None)
    if goto:
        st.session_state.pop("pet_modal", None)
        st.switch_page(goto)

    modal = st.session_state.get("pet_modal")
    if not modal:
        return
    pet = modal.get("pet") or {}
    if modal.get("mode") == "image":
        _image_dialog(pet)
    else:
        _detail_dialog(pet)


def pet_card(
    pet: dict,
    show_actions: bool = False,
    show_details: bool = False,
    client=None,
    key_prefix: str = "card",
    rank: Optional[int] = None,
    match_score: Optional[float] = None,
    reason: Optional[str] = None,
) -> None:
    """Tampilkan hewan sebagai kartu visual.

    * show_actions=True → tombol "Donate".
    * show_details=True → tombol "Details" (membuka modal detail).
    * Kartu interaktif dengan foto → tombol "Enlarge" (membuka modal foto besar).
    * rank/match_score/reason → untuk halaman rekomendasi.
    """
    with st.container(border=True):
        if pet.get("photo_url"):
            render_photo(pet["photo_url"])
        else:
            st.markdown('<div class="pf-noimg">📷 No photo yet</div>', unsafe_allow_html=True)

        _pet_summary(pet, rank=rank, match_score=match_score, reason=reason)

        # Tombol aksi.
        buttons: list[str] = []
        if show_actions:
            buttons.append("donate")
        if show_details:
            buttons.append("details")
        if pet.get("photo_url") and (show_actions or show_details):
            buttons.append("enlarge")

        if buttons:
            cols = st.columns(len(buttons))
            for i, kind in enumerate(buttons):
                with cols[i]:
                    if kind == "donate":
                        if st.button(
                            "💝 Donate",
                            key=f"{key_prefix}_donate_{pet['id']}",
                            use_container_width=True,
                            type="primary",
                        ):
                            st.session_state.selected_pet_id = pet["id"]
                            st.switch_page("pages/5_Donate.py")
                    elif kind == "details":
                        if st.button(
                            "📋 Details",
                            key=f"{key_prefix}_detail_{pet['id']}",
                            use_container_width=True,
                        ):
                            st.session_state.pet_modal = {"pet": pet, "mode": "detail"}
                            st.rerun()
                    else:  # enlarge
                        if st.button(
                            "🔍 Enlarge",
                            key=f"{key_prefix}_zoom_{pet['id']}",
                            use_container_width=True,
                        ):
                            st.session_state.pet_modal = {"pet": pet, "mode": "image"}
                            st.rerun()
