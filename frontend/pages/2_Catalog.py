"""Catalog page — browse all available pets."""

# Streamlit Cloud menjalankan app dari CWD repo root — pastikan `frontend/`
# ada di sys.path agar `from api_client import ...` / `components` bekerja.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st  # noqa: E402

from api_client import APIError, get_client
from components import (
    inject_css,
    pet_card,
    section_title,
    show_api_error,
    simulation_banner,
)

st.set_page_config(page_title="Catalog · PawFund", page_icon="📚", layout="wide")
inject_css()

section_title("📚 Pet Catalog")
st.caption("Browse every pet waiting for help. Filter to find your perfect match.")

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
page_size = 12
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
    st.markdown("### 🔍 Selected pet")
    detail_col, _ = st.columns([1, 1])
    with detail_col:
        pet_card(expanded, show_actions=True, key_prefix="detail")
    if st.button("✖ Close details"):
        del st.session_state.expanded_pet
        st.rerun()
    st.markdown("---")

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
# Pet grid (2 columns)
# =========================================================================
cols = st.columns(2)

for idx, pet in enumerate(pets):
    col = cols[idx % 2]
    with col:
        pet_card(
            pet,
            show_actions=True,
            show_details=True,
            key_prefix="cat",
        )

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
