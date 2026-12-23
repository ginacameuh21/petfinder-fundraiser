"""Upload Pet page — shelter submit + ML scoring."""

# Streamlit Cloud menjalankan app dari CWD repo root — pastikan `frontend/`
# ada di sys.path agar `from api_client import ...` / `components` bekerja.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st  # noqa: E402

from api_client import APIError, get_client
from components import (
    inject_css,
    render_photo,
    section_title,
    show_api_error,
    simulation_banner,
    urgency_color,
)

st.set_page_config(page_title="Upload Pet · PawFund", page_icon="🐾", layout="wide")
inject_css()
section_title("🐾 Upload Pet for AI Scoring")

simulation_banner()

client = get_client()

# =========================================================================
# Form
# =========================================================================
st.markdown("### 1. Pet information")

with st.form("upload_pet_form", clear_on_submit=False):
    col1, col2 = st.columns(2)

    with col1:
        name = st.text_input("Pet name *", placeholder="e.g. Milo")
        species = st.selectbox("Species *", ["dog", "cat", "other"])
        breed = st.text_input("Breed (optional)", placeholder="e.g. Persian")
        age_months = st.number_input(
            "Age (months)", min_value=0, max_value=300, value=12, step=1
        )
        gender = st.selectbox("Gender", ["unknown", "male", "female"])

    with col2:
        shelter_name = st.text_input("Shelter name *", placeholder="e.g. SPCA Selangor")
        shelter_contact = st.text_input(
            "Shelter contact (optional)", placeholder="Phone or email"
        )
        location = st.text_input("Location (optional)", placeholder="e.g. Kuala Lumpur")
        medical_condition = st.selectbox(
            "Medical condition",
            ["healthy", "injured", "critical"],
            help="Used by meta_urgency rule (§5.1)",
        )
        days_in_shelter = st.number_input(
            "Days in shelter",
            min_value=0,
            max_value=3650,
            value=0,
            step=1,
            help="Higher days → higher meta_urgency",
        )

    st.markdown("### 2. Story")
    story = st.text_area(
        "Pet story * (20-2000 chars)",
        placeholder="Tell us about this pet: personality, condition, why they need help...",
        height=150,
        max_chars=2000,
    )
    if story:
        st.caption(f"{len(story)} / 2000 chars")

    st.markdown("### 3. Photo")
    photo_file = st.file_uploader(
        "Upload pet photo * (JPG/PNG, max 5MB)",
        type=["jpg", "jpeg", "png"],
    )
    if photo_file is not None:
        st.image(photo_file, caption="Preview", width=300)

    col_a, col_b = st.columns(2)
    with col_a:
        target_amount = st.number_input(
            "Target fundraising amount (RM)",
            min_value=0.0,
            max_value=10000.0,
            value=100.0,
            step=10.0,
            help="0 = no target (won't auto-fund)",
        )
    with col_b:
        st.write("")  # spacer

    submit = st.form_submit_button(
        "🚀 Upload & Get AI Score", use_container_width=True, type="primary"
    )

# =========================================================================
# Handle submission
# =========================================================================
if submit:
    # Client-side validation
    errors = []
    if not name.strip():
        errors.append("Name is required")
    if not shelter_name.strip():
        errors.append("Shelter name is required")
    if len(story.strip()) < 20:
        errors.append("Story must be at least 20 characters")
    if len(story.strip()) > 2000:
        errors.append("Story must be at most 2000 characters")
    if photo_file is None:
        errors.append("Photo is required")

    if errors:
        for e in errors:
            st.error(e)
    else:
        with st.spinner("Uploading and scoring (this takes ~100ms)..."):
            try:
                photo_bytes = photo_file.getvalue()
                photo_mime = (
                    "image/png" if photo_file.type == "image/png" else "image/jpeg"
                )

                result = client.upload_pet(
                    name=name.strip(),
                    species=species,
                    story=story.strip(),
                    shelter_name=shelter_name.strip(),
                    photo_bytes=photo_bytes,
                    photo_filename=photo_file.name,
                    photo_mime=photo_mime,
                    breed=breed.strip() or None,
                    age_months=age_months,
                    gender=gender,
                    location=location.strip() or None,
                    medical_condition=medical_condition,
                    days_in_shelter=days_in_shelter,
                    target_amount=target_amount,
                    shelter_contact=shelter_contact.strip() or None,
                )

                st.success(f"✅ Pet #{result['id']} created and scored!")
                st.session_state.last_uploaded_pet = result
                st.rerun()

            except APIError as e:
                show_api_error(e)
            except Exception as e:
                st.error(f"Unexpected error: {e}")

# =========================================================================
# Display last uploaded pet (if any)
# =========================================================================
if "last_uploaded_pet" in st.session_state:
    pet = st.session_state.last_uploaded_pet
    st.markdown("---")
    st.markdown("## 🎯 AI Scoring Results")

    if pet.get("warning") == "MODEL_UNAVAILABLE":
        st.warning(
            "⚠️ **Model unavailable** — pet created but not scored. "
            "Try re-scoring from the catalog later."
        )
    else:
        # Score cards
        col1, col2, col3 = st.columns(3)

        with col1:
            urgency = pet.get("urgency_score")
            label = pet.get("urgency_label")
            st.metric(
                f"{urgency_color(label)} Urgency Score",
                f"{urgency:.1f}/100" if urgency is not None else "—",
                help="Weighted: 0.35*visual + 0.40*text + 0.25*meta",
            )
            if label:
                st.caption(f"**{label}**")

        with col2:
            appeal = pet.get("emotional_appeal")
            st.metric(
                "💖 Emotional Appeal",
                f"{appeal:.1f}/100" if appeal is not None else "—",
                help="Weighted: 0.55*visual_appeal + 0.45*text_appeal",
            )

        with col3:
            conf = pet.get("confidence")
            st.metric(
                "📊 Confidence",
                f"{conf:.2f}" if conf is not None else "—",
                help="mean(p_max_vision, p_max_text) * availability_factor",
            )
            if pet.get("is_indicative"):
                st.caption("⚠️ Indicative only (confidence < 0.60)")

        # Detail expander
        with st.expander("🔍 Score explanation"):
            st.markdown(f"""
            **Pet:** {pet['name']} (ID: {pet['id']})  
            **Species:** {pet['species']} · **Shelter:** {pet['shelter_name']}  
            **Medical condition:** {pet['medical_condition']}  
            **Days in shelter:** {pet['days_in_shelter']}  
            **Score version:** {pet.get('score_version', '—')}
            
            **How scores are computed (spec §5):**
            - Urgency = 0.35 × vision + 0.40 × text + 0.25 × meta (rule-based)
            - Emotional appeal = 0.55 × vision + 0.45 × text
            - Confidence = mean(p_max_vision, p_max_text) × availability_factor
            
            **Labels:** Critical (≥75), High (50-74), Medium (25-49), Low (<25)
            """)

        # Photo + metadata
        st.markdown("### Pet record")
        col_a, col_b = st.columns([1, 2])
        with col_a:
            if pet.get("photo_url"):
                render_photo(pet["photo_url"])
        with col_b:
            st.write(f"**Name:** {pet['name']}")
            st.write(
                f"**Story:** {pet['story'][:300]}{'...' if len(pet['story']) > 300 else ''}"
            )
            st.write(f"**Target:** RM {pet.get('target_amount', 0):.2f}")
            st.write(f"**Raised:** RM {pet.get('raised_amount', 0):.2f}")
            if pet.get("target_amount", 0) > 0:
                pct = pet.get("raised_amount", 0) / pet["target_amount"]
                st.progress(min(pct, 1.0), text=f"{pct*100:.0f}% funded")

        # Navigation
        st.markdown("---")
        col_nav1, col_nav2 = st.columns(2)
        with col_nav1:
            if st.button("→ View in Catalog", use_container_width=True):
                st.switch_page("pages/2_Catalog.py")
        with col_nav2:
            if st.button("→ Go to Dashboard", use_container_width=True):
                st.switch_page("pages/6_Dashboard.py")

        # Clear button
        if st.button("Upload another pet"):
            del st.session_state.last_uploaded_pet
            st.rerun()
