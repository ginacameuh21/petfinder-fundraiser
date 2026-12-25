"""AI Profile/Poster Writer — fitur premium mikro untuk shelter/pet owner.

Menghasilkan copy adopsi + poster PNG siap-bagikan dari foto & cerita hewan.
Preview gratis; versi penuh (poster + copy) dibuka lewat micro-payment SIMULASI
RM2 yang tercatat di ledger. Memakai ulang model lokal → biaya tambahan ~RM0.
"""

# Streamlit Cloud menjalankan app dari CWD repo root — pastikan `frontend/` ada
# di sys.path agar `from api_client import ...` / `components` bekerja.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st  # noqa: E402

from api_client import APIError, get_client
from components import (  # noqa: E402
    inject_css,
    photo_source,
    section_title,
    show_api_error,
    simulation_banner,
)

st.set_page_config(page_title="AI Poster Writer · PawFund", page_icon="✨", layout="wide")
inject_css()
section_title("✨ AI Profile & Poster Writer")

st.caption(
    "Turn a pet's photo and story into a polished adoption profile **and** a "
    "share-ready poster. Powered by the same local ML that scores urgency — "
    "no paid API, ~RM0 extra cost."
)

simulation_banner()

client = get_client()
donor_id = st.session_state.get("current_donor_id")


def _show_signals(signals: dict) -> None:
    label = signals.get("urgency_label")
    bits = []
    if label:
        bits.append(f"Urgency: **{label}**")
    if signals.get("emotional_appeal") is not None:
        bits.append(f"Appeal: **{signals['emotional_appeal']:.0f}**")
    if signals.get("confidence") is not None:
        bits.append(f"Confidence: **{signals['confidence']:.2f}**")
    if bits:
        st.caption("Signals · " + " · ".join(bits))


def _render_writer(mode: str, payload: dict, photo_bytes) -> None:
    """Tombol preview/unlock + tampilkan hasil untuk satu mode input."""
    preview = st.session_state.get(f"writer_preview_{mode}")
    result = st.session_state.get(f"writer_result_{mode}")

    col_prev, col_unlock = st.columns(2)

    with col_prev:
        if st.button(
            "🔎 Generate free preview",
            key=f"writer_preview_btn_{mode}",
            use_container_width=True,
        ):
            try:
                with st.spinner("Writing a preview..."):
                    st.session_state[f"writer_preview_{mode}"] = client.writer_preview(
                        photo_bytes=photo_bytes, **payload
                    )
                st.session_state.pop(f"writer_result_{mode}", None)
            except APIError as e:
                show_api_error(e)
            except Exception as e:  # noqa: BLE001
                st.error(f"Unexpected error: {e}")

    with col_unlock:
        if donor_id:
            if st.button(
                "🔓 Unlock full poster — RM 2.00 (simulated)",
                key=f"writer_unlock_btn_{mode}",
                use_container_width=True,
                type="primary",
            ):
                try:
                    with st.spinner("Charging RM 2.00 (simulated) & rendering poster..."):
                        st.session_state[f"writer_result_{mode}"] = client.writer_generate(
                            donor_id, photo_bytes=photo_bytes, **payload
                        )
                except APIError as e:
                    show_api_error(e)
                except Exception as e:  # noqa: BLE001
                    st.error(f"Unexpected error: {e}")
        else:
            st.info("🔑 Log in on the **Donor Profile** page to unlock the full poster.")

    if preview and not result:
        st.markdown("#### 🔎 Free preview")
        st.markdown(f"**{preview['headline']}**")
        st.write(preview.get("teaser", ""))
        if preview.get("hashtags"):
            st.caption(" ".join(preview["hashtags"]))
        _show_signals(preview.get("signals", {}))
        st.caption("🔒 Full description, social post, and the poster are locked.")

    if result:
        if result.get("already_unlocked"):
            st.success("✅ Already unlocked — no new charge (idempotent).")
        else:
            st.success(
                f"✅ Unlocked for RM {result.get('amount_myr', 0):.2f} (simulated) · "
                f"receipt #{result.get('receipt_id')}"
            )

        st.markdown("#### 📝 Adoption profile")
        st.markdown(f"**{result['headline']}**")
        st.write(result.get("description", ""))
        _show_signals(result.get("signals", {}))

        st.markdown("#### 📣 Social post")
        st.code(result.get("social_post", ""), language=None)

        poster_url = result.get("poster_url")
        if poster_url:
            st.markdown("#### 🖼️ Poster")
            src = photo_source(poster_url)
            if src is not None:
                col_a, col_b = st.columns([2, 1])
                with col_a:
                    st.image(src, use_container_width=True)
                with col_b:
                    st.download_button(
                        "⬇️ Download poster (PNG)",
                        data=src if isinstance(src, bytes) else b"",
                        file_name=Path(poster_url).name,
                        mime="image/png",
                        use_container_width=True,
                        key=f"writer_download_{mode}",
                    )
                    if result.get("hashtags"):
                        st.caption(" ".join(result["hashtags"]))
            else:
                st.warning("Poster rendered but could not be loaded for display.")


tab_catalog, tab_custom = st.tabs(["📚 Use a catalog pet", "✍️ Describe your own pet"])

# -------------------------------------------------------------------------
# Catalog pet
# -------------------------------------------------------------------------
with tab_catalog:
    try:
        page = client.list_pets(limit=50, sort="urgency_score", order="desc")
        pets = page.get("items", [])
    except APIError as e:
        pets = []
        show_api_error(e)

    if not pets:
        st.info("No pets in the catalog yet. Add one via **Upload Pet** first, or use the other tab.")
    else:
        labels = {f"#{p['id']} · {p['name']} · {p['species']}": p for p in pets}
        choice = st.selectbox("Pick a pet", list(labels.keys()), key="writer_catalog_select")
        pet = labels[choice]

        col_img, col_info = st.columns([1, 2])
        with col_img:
            src = photo_source(pet.get("photo_url"))
            if src is not None:
                st.image(src, use_container_width=True)
            else:
                st.markdown("📷 No photo")
        with col_info:
            st.markdown(f"**{pet['name']}** · {pet.get('breed') or pet['species']}")
            if pet.get("urgency_label"):
                st.caption(f"Urgency: {pet['urgency_label']}")
            st.write((pet.get("story") or "")[:280])

        _render_writer("catalog", {"pet_id": pet["id"]}, None)

# -------------------------------------------------------------------------
# Free-form / own pet
# -------------------------------------------------------------------------
with tab_custom:
    st.caption("Describe your pet — optionally upload a photo for the poster.")

    col1, col2 = st.columns(2)
    with col1:
        name = st.text_input("Pet name *", key="writer_name")
        species = st.selectbox("Species *", ["dog", "cat", "other"], key="writer_species")
        breed = st.text_input("Breed (optional)", key="writer_breed")
        age_months = st.number_input(
            "Age (months)", min_value=0, max_value=300, value=12, step=1, key="writer_age"
        )
    with col2:
        shelter_name = st.text_input(
            "Shelter / owner name", value="Independent rescuer", key="writer_shelter"
        )
        medical_condition = st.selectbox(
            "Medical condition *",
            ["healthy", "injured", "critical"],
            key="writer_condition",
        )
        days_in_shelter = st.number_input(
            "Days in shelter", min_value=0, max_value=3650, value=14, step=1,
            key="writer_days",
        )
        uploaded = st.file_uploader(
            "Photo (optional, JPG/PNG)",
            type=["jpg", "jpeg", "png"],
            key="writer_photo",
        )

    story = st.text_area(
        "Story * (min. 20 characters)",
        height=140,
        placeholder="Tell us how you met this pet, their personality, and what care they need...",
        key="writer_story",
    )

    photo_bytes = uploaded.getvalue() if uploaded is not None else None

    payload = {
        "name": name,
        "species": species,
        "breed": breed or None,
        "age_months": int(age_months),
        "shelter_name": shelter_name,
        "medical_condition": medical_condition,
        "days_in_shelter": int(days_in_shelter),
        "story": story,
        "tone": "warm",
    }

    if not name.strip() or len(story.strip()) < 20:
        st.caption("Enter a name and a story of at least 20 characters to enable generation.")

    _render_writer("custom", payload, photo_bytes)
