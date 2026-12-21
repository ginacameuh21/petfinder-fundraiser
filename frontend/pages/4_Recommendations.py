"""Recommendations page — personalized match_score."""

# Streamlit Cloud menjalankan app dari CWD repo root — pastikan `frontend/`
# ada di sys.path agar `from api_client import ...` / `components` bekerja.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st  # noqa: E402

from api_client import APIError, get_client
from components import (
    donor_selector,
    photo_url_full,
    show_api_error,
    simulation_banner,
    urgency_color,
)

st.set_page_config(page_title="Recommendations · PawFund", page_icon="🎯", layout="wide")
st.title("🎯 Personalized Recommendations")

simulation_banner()

client = get_client()

# Donor selector (sidebar) — also returns donor_id
donor_id = donor_selector(client)

if not donor_id:
    st.info(
        "👈 **Select or create a donor first.** Use the sidebar to enter your Donor ID, "
        "or visit the Donor Profile page to register."
    )
    st.stop()

# =========================================================================
# Load donor info
# =========================================================================
try:
    donor = client.get_donor(donor_id)
except APIError as e:
    show_api_error(e)
    st.stop()

# Donor preferences summary
st.markdown(f"### Hi, **{donor['name']}**!")
prefs_col1, prefs_col2 = st.columns(2)
with prefs_col1:
    species_pref = donor.get("preferred_species") or "any"
    st.info(f"**Preferred species:** {species_pref}")
with prefs_col2:
    cause_pref = donor.get("preferred_cause") or "any"
    st.info(f"**Preferred cause:** {cause_pref}")

st.caption(
    "💡 **How match_score works** (spec §5.4): "
    "0.35 × species match + 0.25 × cause match + 0.25 × urgency + 0.15 × appeal. "
    "Higher = better match for your preferences."
)

# =========================================================================
# Fetch recommendations
# =========================================================================
st.markdown("---")
st.markdown("### Recommendations for you")

col_topk, col_filter = st.columns(2)
with col_topk:
    top_k = st.selectbox(
        "How many recommendations?",
        options=[5, 10, 15, 20, 25],
        index=1,
        key="rec_top_k",
    )
with col_filter:
    species_override = st.selectbox(
        "Override species filter (optional)",
        options=["no override", "dog", "cat", "other"],
        index=0,
        key="rec_species_filter",
    )

species_param = None if species_override == "no override" else species_override

try:
    with st.spinner("Finding your best matches..."):
        result = client.get_recommendations(
            donor_id=donor_id,
            top_k=top_k,
            species=species_param,
        )
        items = result.get("items", [])
except APIError as e:
    show_api_error(e)
    st.stop()

if not items:
    st.info("No pets match your preferences yet. Try adjusting filters or check back later.")
    st.stop()

# =========================================================================
# Display recommendations
# =========================================================================
st.markdown(f"**Found {len(items)} matches** — sorted by match_score (best first)")

for idx, item in enumerate(items, 1):
    pet_id = item["pet_id"]

    # Fetch full pet details (recommendations return lightweight objects)
    try:
        pet = client.get_pet(pet_id)
    except APIError:
        continue

    with st.container(border=True):
        # Rank + header
        col_rank, col_main = st.columns([1, 10])
        with col_rank:
            st.markdown(f"## #{idx}")
            st.markdown(f"**{item['match_score']:.2f}**")
            st.caption("match")
        with col_main:
            label = pet.get("urgency_label") or ""
            st.markdown(f"### {urgency_color(label)} {item['name']}")
            st.caption(item.get("reason", ""))

        # Content
        col_photo, col_info = st.columns([1, 2])
        with col_photo:
            if pet.get("photo_url"):
                st.image(photo_url_full(pet["photo_url"]), use_container_width=True)
        with col_info:
            st.write(f"**Species:** {pet['species']} · **Shelter:** {pet['shelter_name']}")
            if pet.get("location"):
                st.write(f"**Location:** {pet['location']}")

            # Match score breakdown
            st.write(f"**Match score:** {item['match_score']:.3f}")
            if pet.get("urgency_score") is not None:
                st.write(f"**Urgency:** {pet['urgency_score']:.1f}" + (f" ({label})" if label else ""))
            if pet.get("emotional_appeal") is not None:
                st.write(f"**Appeal:** {pet['emotional_appeal']:.1f}")

            # Progress
            if pet.get("target_amount", 0) > 0:
                pct = pet.get("raised_amount", 0) / pet["target_amount"]
                st.progress(
                    min(pct, 1.0),
                    text=(
                        f"RM {pet.get('raised_amount', 0):.0f} / "
                        f"{pet['target_amount']:.0f} ({pct*100:.0f}%)"
                    ),
                )

            # Story
            st.caption(pet.get("story", "")[:200] + "...")

        # Actions
        col_a1, col_a2 = st.columns(2)
        with col_a1:
            if st.button(
                f"💝 Donate to {item['name']}",
                key=f"rec_donate_{pet_id}",
                use_container_width=True,
            ):
                st.session_state.selected_pet_id = pet_id
                st.switch_page("pages/5_Donate.py")
        with col_a2:
            if st.button(
                "🔄 Refresh recommendations",
                key=f"rec_refresh_{pet_id}",
                use_container_width=True,
            ):
                st.rerun()

# =========================================================================
# Footer
# =========================================================================
st.markdown("---")
st.caption(f"Donor ID: {donor_id} · Total donated: RM {donor.get('total_donated', 0):.2f}")
if st.button("→ Browse full catalog instead"):
    st.switch_page("pages/2_Catalog.py")
