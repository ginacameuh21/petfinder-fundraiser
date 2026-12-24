"""PawFund — Micro-Donation Matching Engine (Streamlit frontend)."""

# Streamlit Cloud menjalankan `streamlit run frontend/app.py` dengan CWD = repo root,
# sehingga direktori `frontend/` perlu eksplisit di sys.path agar
# `from api_client import ...` / `from components import ...` tetap bekerja.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import streamlit as st  # noqa: E402

st.set_page_config(
    page_title="PawFund — Micro-Donation Matching",
    page_icon="🐾",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Import client (membuat singleton via session_state)
from api_client import get_client  # noqa: E402
from components import (  # noqa: E402
    donor_selector,
    hero,
    inject_css,
    section_title,
    simulation_banner,
)

inject_css()

hero(
    "🐾 PawFund",
    "AI-powered micro-donation matching. We read every pet's photo and story to "
    "surface the animals who need help the most — helping shelters raise funds faster.",
    pills=["🤖 AI urgency scoring", "🐱 Cats & dogs & more", "💝 RM1–RM5 micro-donations"],
)

simulation_banner()

# Health check
client = get_client()
try:
    health = client.health()
    if health.get("models_loaded"):
        st.success("✅ Backend online — ML models loaded")
    else:
        st.warning("⚠️ Backend online — models NOT loaded (scoring unavailable)")
except Exception as e:
    st.error(f"❌ Backend not reachable at API_BASE_URL. Error: {e}")
    st.info("Start the backend first: `uvicorn backend.main:app --port 8000`")

# Diagnostic sementara: pastikan mode & versi backend yang benar-benar jalan.
with st.expander("🔧 Diagnostics (deploy/debug)", expanded=True):
    from api_client import api_base_url, is_inprocess  # noqa: E402

    st.write("Mode:", "in-process" if is_inprocess() else "HTTP")
    st.write("Base URL:", api_base_url())
    try:
        app_obj = client._client.app
        donor_routes = sorted(
            f"{','.join(sorted(m for m in (getattr(r, 'methods', None) or []) if m != 'HEAD'))} {r.path}"
            for r in app_obj.routes
            if r.path.startswith("/api/donors")
        )
        st.write("Donor routes di backend live:", donor_routes)
    except Exception as exc:  # noqa: BLE001
        st.write("Daftar route tidak tersedia (mode HTTP):", str(exc))
    try:
        probe = client._client.post(
            "/api/donors/login",
            json={"email": "probe@example.com", "password": "probe123"},
        )
        st.write("POST /api/donors/login →", probe.status_code)
        st.code(probe.text[:200], language="json")
    except Exception as exc:  # noqa: BLE001
        st.write("Probe gagal:", str(exc))

# Donor selector di sidebar
donor_selector(client)

# Quick navigation
st.markdown("---")
section_title("🚀 Quick Start")

col1, col2, col3 = st.columns(3)

with col1:
    with st.container(border=True):
        st.markdown("### 🏠 For Shelters")
        st.caption("Upload a pet and get instant AI urgency scoring.")
        if st.button("Upload a Pet", use_container_width=True, type="primary"):
            st.switch_page("pages/1_Upload_Pet.py")
        if st.button("Shelter Dashboard", use_container_width=True):
            st.switch_page("pages/6_Dashboard.py")

with col2:
    with st.container(border=True):
        st.markdown("### 🎯 For Donors")
        st.caption("Browse the catalog or get matches tuned to your preferences.")
        if st.button("Browse Catalog", use_container_width=True, type="primary"):
            st.switch_page("pages/2_Catalog.py")
        if st.button("My Recommendations", use_container_width=True):
            st.switch_page("pages/4_Recommendations.py")

with col3:
    with st.container(border=True):
        st.markdown("### 👤 Your Account")
        st.caption("Create a donor profile, then make a micro-donation.")
        if st.button("Donor Profile", use_container_width=True, type="primary"):
            st.switch_page("pages/3_Donor_Profile.py")
        if st.button("Make a Donation", use_container_width=True):
            st.switch_page("pages/5_Donate.py")

st.markdown("---")
st.caption("Built for PetFinder.my — AI Fur Good hackathon. All payments are simulated.")
st.caption("Build marker: auth-routes-v2 · 2026.12.24")
