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
from api_client import get_client, APIError  # noqa: E402
from components import donor_selector, show_api_error, simulation_banner  # noqa: E402

st.title("🐾 PawFund")
st.markdown("**Micro-Donation Matching Engine** — AI-powered pet fundraising")

simulation_banner()

# Health check
client = get_client()
try:
    health = client.health()
    if health.get("models_loaded"):
        st.success("✅ Backend online — models loaded")
    else:
        st.warning("⚠️ Backend online — models NOT loaded (scoring unavailable)")
except Exception as e:
    st.error(f"❌ Backend not reachable at API_BASE_URL. Error: {e}")
    st.info("Start the backend first: `uvicorn backend.main:app --port 8000`")

# Donor selector di sidebar
donor_selector(client)

# Quick navigation
st.markdown("---")
st.subheader("🚀 Quick Start")

col1, col2, col3 = st.columns(3)
with col1:
    st.markdown("### 🐾 For Shelters")
    st.write("**Upload** a pet to see urgency scoring")
    if st.button("→ Upload Pet", use_container_width=True):
        st.switch_page("pages/1_Upload_Pet.py")
    st.write("**Dashboard** — track funds & escrow")
    if st.button("→ Shelter Dashboard", use_container_width=True):
        st.switch_page("pages/6_Dashboard.py")

with col2:
    st.markdown("### 🎯 For Donors")
    st.write("**Browse** pets in the catalog")
    if st.button("→ Catalog", use_container_width=True):
        st.switch_page("pages/2_Catalog.py")
    st.write("**Get** personalized recommendations")
    if st.button("→ Recommendations", use_container_width=True):
        st.switch_page("pages/4_Recommendations.py")

with col3:
    st.markdown("### 👤 Account")
    st.write("**Register** as a donor")
    if st.button("→ Donor Profile", use_container_width=True):
        st.switch_page("pages/3_Donor_Profile.py")
    st.write("**Donate** to a pet")
    if st.button("→ Donate", use_container_width=True):
        st.switch_page("pages/5_Donate.py")

st.markdown("---")
st.caption("Built for PetFinder.my — AI Fur Good hackathon. All payments are simulated.")
