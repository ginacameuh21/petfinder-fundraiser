"""Shared Streamlit components untuk frontend PawFund."""

import base64
import io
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
.pf-hero {
  position: relative;
  border-radius: 22px;
  padding: 44px 42px;
  color: #fff;
  box-shadow: 0 18px 40px rgba(255,107,107,0.28);
  overflow: hidden;
  margin-bottom: 24px;
  /* Fallback bila gambar latar tidak tersedia: gradien hangat. */
  background: linear-gradient(135deg, #FF9A6B 0%, #FF6B6B 48%, #E8A33D 100%);
}
/* Lapisan gambar latar di-blur; diperbesar agar tepi blur tidak bocor. */
.pf-hero-bg {
  position: absolute; inset: -30px; z-index: 0; overflow: hidden;
}
.pf-hero-bg img {
  display: block; width: 100%; height: 100%; object-fit: cover;
  filter: blur(10px) brightness(0.92) saturate(1.05);
}
/* Lapisan gelap hangat agar teks putih tetap terbaca di atas foto. */
.pf-hero::before {
  content: "";
  position: absolute; inset: 0; z-index: 1;
  background: linear-gradient(120deg, rgba(43,33,24,0.72) 0%, rgba(255,107,107,0.38) 55%, rgba(232,163,61,0.42) 100%);
}
.pf-hero-content { position: relative; z-index: 2; }
.pf-hero h1 {
  font-size: 2.7rem; font-weight: 800; margin: 0 0 8px 0;
  color: #fff; letter-spacing: -0.6px; line-height: 1.1;
}
.pf-hero p {
  font-size: 1.15rem; margin: 0; opacity: 0.96;
  max-width: 660px; line-height: 1.5;
}
.pf-hero .pf-pills { margin-top: 20px; display: flex; gap: 10px; flex-wrap: wrap; }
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
</style>
"""


def inject_css() -> None:
    """Suntikkan CSS tema kustom ke halaman.

    Aturan latar hero (bila gambar tersedia) ditempelkan ke dalam blok <style> yang
    SAMA dengan tema global. Ini penting: blok <style> yang dicampur HTML lain dalam
    satu panggilan `st.markdown`, maupun atribut `style` inline, disaring oleh
    sanitizer Streamlit — sedangkan blok <style> murni (seperti tema global ini)
    tetap diterapkan.
    """
    css = _CUSTOM_CSS
    bg = _hero_background_uri()
    if bg:
        css = css.replace(
            "</style>",
            ".pf-hero .pf-hero-bg{"
            'background-image:url("' + bg + '");'
            "background-size:cover;background-position:center;}"
            "</style>",
        )
    st.markdown(css, unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def _hero_background_uri() -> str:
    """Data URI gambar latar hero (camp.jpeg).

    Gambar sumber besar → dikecilkan dulu agar payload yang dikirim Streamlit
    ringan (latar ini toh di-blur oleh CSS). Mengembalikan "" bila file tidak
    ada, sehingga hero jatuh ke gradien fallback.
    """
    path = _UPLOAD_DIR / _HERO_IMAGE_NAME
    if not path.is_file():
        return ""
    try:
        from PIL import Image

        img = Image.open(path).convert("RGB")
        target_w = 720
        if img.width > target_w:
            ratio = target_w / img.width
            img = img.resize((target_w, max(1, int(img.height * ratio))))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=66, optimize=True)
    except Exception:  # noqa: BLE001
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def hero(title: str, subtitle: str, pills: Optional[list[str]] = None) -> None:
    """Render hero banner: foto latar blur + gradien hangat overlay."""
    pill_html = ""
    if pills:
        pill_html = '<div class="pf-pills">' + "".join(
            f'<span class="pf-pill">{escape(p)}</span>' for p in pills
        ) + "</div>"
    # Gambar latar disuntik lewat aturan CSS di `inject_css()` (blok <style> murni).
    # Di sini hanya struktur HTML-nya; `.pf-hero-bg` adalah lapisan kosong yang
    # background-image-nya dipasang dari CSS global tersebut.
    st.markdown(
        '<div class="pf-hero"><div class="pf-hero-bg"></div>'
        + f'<div class="pf-hero-content"><h1>{escape(title)}</h1>'
        + f"<p>{escape(subtitle)}</p>{pill_html}</div></div>",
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

    User mengetik donor_id (dari pembuatan sebelumnya) atau memilih dari daftar
    bila nanti ditambah endpoint list_donors. Untuk sekarang: numeric input.
    """
    st.sidebar.markdown("---")
    st.sidebar.subheader("👤 Current Donor")

    current = st.session_state.get("current_donor_id")
    donor_id = st.sidebar.number_input(
        "Donor ID (0 = no donor)",
        min_value=0,
        value=current or 0,
        step=1,
        key="donor_selector_input",
        help="Enter a donor ID from the Donor Profile page, or create one first.",
    )
    if donor_id > 0:
        if donor_id != current:
            st.session_state.current_donor_id = donor_id
            try:
                donor = client.get_donor(donor_id)
                st.session_state.current_donor_name = donor["name"]
            except Exception:
                st.session_state.current_donor_name = None
        if st.session_state.get("current_donor_name"):
            st.sidebar.success(
                f"Acting as: **{st.session_state.current_donor_name}** (ID: {donor_id})"
            )
        else:
            st.sidebar.info(f"Donor ID {donor_id} (not yet verified)")
        return donor_id
    else:
        st.sidebar.info("No donor selected. Visit **Donor Profile** to register or login.")
        if st.sidebar.button(
            "🔑 Login / Register",
            use_container_width=True,
            key="sidebar_login_btn",
        ):
            st.switch_page("pages/3_Donor_Profile.py")
        st.session_state.current_donor_id = None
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
