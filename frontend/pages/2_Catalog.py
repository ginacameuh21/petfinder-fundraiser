"""Catalog page — browse all available pets."""

# Streamlit Cloud menjalankan app dari CWD repo root — pastikan `frontend/`
# ada di sys.path agar `from api_client import ...` / `components` bekerja.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st  # noqa: E402

from api_client import APIError, get_client
from components import (
    photo_url_full,
    show_api_error,
    simulation_banner,
    urgency_color,
)

st.set_page_config(page_title="Catalog · PawFund", page_icon="📚", layout="wide")
st.title("📚 Pet Catalog")
st.caption("Browse all available pets. Use filters to find your match.")

simulation_banner()

client = get_client()

# =========================================================================
# Filter bar (top)
# =========================================================================
st.markdown("### Filters")

col1, col2, col3, col4 = st.columns(4)

with col1:
    species = st.selectbox(
        "Species",
        options=["all", "dog", "cat", "other"],
        index=0,
        key="catalog_species",
    )

with col2:
    urgency_range = st.slider(
        "Min urgency",
        min_value=0,
        max_value=100,
        value=0,
        step=5,
        key="catalog_min_urgency",
        help="0 = no filter. Higher = more urgent pets first.",
    )

with col3:
    sort_by = st.selectbox(
        "Sort by",
        options=["urgency_score", "emotional_appeal", "created_at"],
        index=0,
        key="catalog_sort",
    )

with col4:
    order = st.selectbox(
        "Order",
        options=["desc", "asc"],
        index=0,
        key="catalog_order",
    )

# =========================================================================
# Fetch data
# =========================================================================
page_size = 20
if "catalog_offset" not in st.session_state:
    st.session_state.catalog_offset = 0

try:
    with st.spinner("Loading pets..."):
        result = client.list_pets(
            species=None if species == "all" else species,
            min_urgency=urgency_range if urgency_range > 0 else None,
            sort=sort_by,
            order=order,
            limit=page_size,
            offset=st.session_state.catalog_offset,
        )
        pets = result.get("items", [])
        total = result.get("total", 0)
except APIError as e:
    show_api_error(e)
    st.stop()

# =========================================================================
# Expanded pet detail (from "Details" button)
# =========================================================================
expanded = st.session_state.get("expanded_pet")
if expanded:
    with st.container(border=True):
        cols = st.columns([1, 3])
        with cols[0]:
            if expanded.get("photo_url"):
                st.image(photo_url_full(expanded["photo_url"]), use_container_width=True)
        with cols[1]:
            st.markdown(f"### {urgency_color(expanded.get('urgency_label'))} {expanded['name']}")
            st.write(f"**Species:** {expanded['species']}")
            st.write(f"**Shelter:** {expanded['shelter_name']}")
            if expanded.get("location"):
                st.write(f"**Location:** {expanded['location']}")
            st.write(f"**Medical condition:** {expanded.get('medical_condition')}")
            if expanded.get("urgency_score") is not None:
                st.write(f"**Urgency:** {expanded['urgency_score']:.1f}")
            if expanded.get("emotional_appeal") is not None:
                st.write(f"**Appeal:** {expanded['emotional_appeal']:.1f}")
            st.write(f"**Story:** {expanded.get('story', '')}")
        if st.button("✖ Close details"):
            del st.session_state.expanded_pet
            st.rerun()

# =========================================================================
# Results header
# =========================================================================
if total == 0:
    st.info("No pets match your filters. Try adjusting them.")
    st.stop()

start_idx = st.session_state.catalog_offset + 1
end_idx = min(st.session_state.catalog_offset + page_size, total)
st.markdown(f"**Showing {start_idx}–{end_idx} of {total} pets**")

# =========================================================================
# Pet grid
# =========================================================================
# 2-column grid (nice on wide screen)
cols = st.columns(2)

for idx, pet in enumerate(pets):
    col = cols[idx % 2]
    with col:
        with st.container(border=True):
            # Header
            label = pet.get("urgency_label", "")
            color_icon = urgency_color(label)
            st.markdown(f"### {color_icon} {pet['name']}")
            st.caption(
                f"#{pet['id']} · {pet['species']}"
                + (f" · {pet.get('breed')}" if pet.get("breed") else "")
            )

            # Photo + info row
            photo_col, info_col = st.columns([1, 2])
            with photo_col:
                if pet.get("photo_url"):
                    st.image(photo_url_full(pet["photo_url"]), use_container_width=True)
                else:
                    st.write("📷 No photo")
            with info_col:
                st.write(f"**Shelter:** {pet['shelter_name']}")
                if pet.get("location"):
                    st.write(f"**Location:** {pet['location']}")

                # Scores
                if pet.get("urgency_score") is not None:
                    st.write(f"**Urgency:** {pet['urgency_score']:.1f} ({label})")
                if pet.get("emotional_appeal") is not None:
                    st.write(f"**Appeal:** {pet['emotional_appeal']:.1f}")

                # Progress
                if pet.get("target_amount", 0) > 0:
                    pct = pet.get("raised_amount", 0) / pet["target_amount"]
                    st.progress(
                        min(pct, 1.0),
                        text=f"RM {pet.get('raised_amount', 0):.0f} / {pet['target_amount']:.0f}",
                    )

            # Story excerpt
            story = pet.get("story", "")
            st.caption(story[:150] + ("..." if len(story) > 150 else ""))

            # Actions
            action_col1, action_col2 = st.columns(2)
            with action_col1:
                if st.button(
                    "💝 Donate", key=f"cat_donate_{pet['id']}", use_container_width=True
                ):
                    st.session_state.selected_pet_id = pet["id"]
                    st.switch_page("pages/5_Donate.py")
            with action_col2:
                if st.button(
                    "📋 Details", key=f"cat_detail_{pet['id']}", use_container_width=True
                ):
                    st.session_state.selected_pet_id = pet["id"]
                    st.session_state.expanded_pet = pet
                    st.rerun()

# =========================================================================
# Pagination
# =========================================================================
st.markdown("---")
col_p1, col_p2, col_p3 = st.columns([1, 1, 1])

with col_p1:
    if st.button(
        "← Previous",
        disabled=st.session_state.catalog_offset == 0,
        use_container_width=True,
    ):
        st.session_state.catalog_offset = max(
            0, st.session_state.catalog_offset - page_size
        )
        st.rerun()

with col_p2:
    total_pages = max(1, (total + page_size - 1) // page_size)
    current_page = st.session_state.catalog_offset // page_size + 1
    st.markdown(
        f"<center>Page {current_page} / {total_pages}</center>", unsafe_allow_html=True
    )

with col_p3:
    has_next = st.session_state.catalog_offset + page_size < total
    if st.button("Next →", disabled=not has_next, use_container_width=True):
        st.session_state.catalog_offset += page_size
        st.rerun()
