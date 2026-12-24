"""Recommendations page — personalized match_score."""

# Streamlit Cloud menjalankan app dari CWD repo root — pastikan `frontend/`
# ada di sys.path agar `from api_client import ...` / `components` bekerja.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st  # noqa: E402

from api_client import APIError, get_client
from components import (
    donor_badge_line,
    donor_selector,
    inject_css,
    pet_card,
    render_pet_modal,
    section_title,
    show_api_error,
    simulation_banner,
)

st.set_page_config(page_title="Recommendations · PawFund", page_icon="🎯", layout="wide")
inject_css()

section_title("🎯 Personalized Recommendations")

simulation_banner()

client = get_client()

# Modal hewan (foto besar / detail) bila dipicu dari sebuah kartu.
render_pet_modal()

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
donor_badge_line(donor)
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

grid_cols = st.columns(2)
slot = 0
for idx, item in enumerate(items, 1):
    pet_id = item["pet_id"]

    # Fetch full pet details (recommendations return lightweight objects)
    try:
        pet = client.get_pet(pet_id)
    except APIError:
        continue

    with grid_cols[slot % 2]:
        pet_card(
            pet,
            show_actions=True,
            key_prefix="rec",
            rank=idx,
            match_score=item.get("match_score"),
            reason=item.get("reason"),
        )
    slot += 1

# =========================================================================
# Footer
# =========================================================================
st.markdown("---")
st.caption(f"Donor ID: {donor_id} · Total donated: RM {donor.get('total_donated', 0):.2f}")
if st.button("→ Browse full catalog instead"):
    st.switch_page("pages/2_Catalog.py")
