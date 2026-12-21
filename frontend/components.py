"""Shared Streamlit components untuk frontend PawFund."""

from pathlib import Path
from typing import Optional, Union

import streamlit as st

# Direktori foto (repo root / data / uploads) — dipakai mode in-process.
_UPLOAD_DIR = Path(__file__).resolve().parent.parent / "data" / "uploads"


def simulation_banner():
    """Tampilkan peringatan SIMULASI (per architecture §6.3 / spec §6.5)."""
    st.warning(
        "⚠️ **SIMULASI — bukan uang nyata.** "
        "Semua donasi, escrow, dan pembayaran di aplikasi ini adalah simulasi. "
        "Tidak ada uang yang benar-benar berpindah tangan."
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
    if path.is_file():
        return path.read_bytes()

    # File lokal tak ada: hanya berguna bila backend berjalan sebagai server HTTP.
    from api_client import absolute_url, is_inprocess

    if is_inprocess():
        return None
    return absolute_url(photo_url)


def render_photo(photo_url: str) -> None:
    """Render foto pet; tidak menampilkan apa pun bila sumber gambar tak ada."""
    src = photo_source(photo_url)
    if src is not None:
        st.image(src, use_container_width=True)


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
        st.sidebar.info("No donor selected. Visit **Donor Profile** to register.")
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


def pet_card(pet: dict, show_actions: bool = False, client=None):
    """Tampilkan hewan sebagai card.

    Bila show_actions=True, sertakan tombol "Donate" yang menulis ke session_state.
    """
    st.subheader(f"{urgency_color(pet.get('urgency_label'))} {pet['name']}")
    cols = st.columns([1, 2])
    with cols[0]:
        if pet.get("photo_url"):
            render_photo(pet["photo_url"])
    with cols[1]:
        st.write(
            f"**Species:** {pet['species']}"
            + (f" · {pet.get('breed')}" if pet.get("breed") else "")
        )
        st.write(f"**Shelter:** {pet['shelter_name']}")
        if pet.get("location"):
            st.write(f"**Location:** {pet['location']}")

        if pet.get("urgency_score") is not None:
            st.write(f"**Urgency:** {pet['urgency_score']:.1f} ({pet.get('urgency_label')})")
            if pet.get("is_indicative"):
                st.caption("⚠️ Score indicative only (low confidence)")
        else:
            st.caption("⚠️ Not yet scored")

        if pet.get("emotional_appeal") is not None:
            st.write(f"**Emotional appeal:** {pet['emotional_appeal']:.1f}")

        if pet.get("confidence") is not None:
            st.write(f"**Confidence:** {pet['confidence']:.2f}")

        if pet.get("target_amount", 0) > 0:
            pct = (pet.get("raised_amount", 0) / pet["target_amount"]) * 100
            st.progress(
                min(pct / 100, 1.0),
                text=(
                    f"RM {pet.get('raised_amount', 0):.2f} / "
                    f"RM {pet['target_amount']:.2f} ({pct:.0f}%)"
                ),
            )

        st.caption(
            f"Story: {pet['story'][:200]}{'...' if len(pet['story']) > 200 else ''}"
        )

        if show_actions and client is not None:
            if st.button(f"💝 Donate to {pet['name']}", key=f"donate_{pet['id']}"):
                st.session_state.selected_pet_id = pet["id"]
                st.switch_page("pages/5_Donate.py")
