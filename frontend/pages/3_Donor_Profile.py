"""Donor Profile — register + view existing donor."""

# Streamlit Cloud menjalankan app dari CWD repo root — pastikan `frontend/`
# ada di sys.path agar `from api_client import ...` / `components` bekerja.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st  # noqa: E402

from api_client import APIError, get_client
from components import inject_css, section_title, show_api_error, simulation_banner

st.set_page_config(page_title="Donor Profile · PawFund", page_icon="👤", layout="wide")
inject_css()
section_title("👤 Donor Profile")

simulation_banner()

client = get_client()

# =========================================================================
# Current donor status
# =========================================================================
current_donor_id = st.session_state.get("current_donor_id")
current_donor = None

if current_donor_id:
    try:
        current_donor = client.get_donor(current_donor_id)
    except APIError:
        # Donor ID is stale (deleted?) — reset
        st.session_state.current_donor_id = None
        st.session_state.current_donor_name = None
        current_donor_id = None

# =========================================================================
# Two tabs: Register + View
# =========================================================================
tab1, tab2 = st.tabs(["📝 Register New Donor", "👤 View Profile"])

with tab1:
    st.markdown("### Create your donor account")
    st.caption("Register to get personalized pet recommendations and donate.")

    with st.form("donor_register_form", clear_on_submit=False):
        col1, col2 = st.columns(2)

        with col1:
            name = st.text_input("Your name *", placeholder="e.g. Aisyah")
            email = st.text_input("Email *", placeholder="e.g. aisyah@example.com")

        with col2:
            preferred_species = st.selectbox(
                "Preferred species (optional)",
                options=["any", "dog", "cat", "other"],
                index=0,
                help="We'll prioritize this species in recommendations",
            )
            preferred_cause = st.selectbox(
                "Preferred cause (optional)",
                options=["", "medical", "emergency", "general"],
                index=0,
                help="medical=injured pets, emergency=critical, general=healthy",
            )

        submit = st.form_submit_button(
            "✨ Register", use_container_width=True, type="primary"
        )

    if submit:
        errors = []
        if not name.strip():
            errors.append("Name is required")
        if not email.strip():
            errors.append("Email is required")
        elif "@" not in email:
            errors.append("Email looks invalid")

        if errors:
            for e in errors:
                st.error(e)
        else:
            try:
                with st.spinner("Registering..."):
                    donor_data = {
                        "name": name.strip(),
                        "email": email.strip(),
                    }
                    if preferred_species != "any":
                        donor_data["preferred_species"] = preferred_species
                    if preferred_cause:
                        donor_data["preferred_cause"] = preferred_cause

                    donor = client.create_donor(**donor_data)

                # ============================================================
                # CRITICAL: Set session state so sidebar picks it up
                # ============================================================
                st.session_state.current_donor_id = donor["id"]
                st.session_state.current_donor_name = donor["name"]

                st.success(f"✅ Registered as **{donor['name']}** (ID: {donor['id']})")
                st.balloons()
                st.info("Now you can browse recommendations and donate!")

                # Auto-refresh to update sidebar
                st.rerun()

            except APIError as e:
                if e.code == "EMAIL_ALREADY_EXISTS":
                    st.error(
                        f"❌ Email **{email}** is already registered. "
                        "Try logging in via 'View Profile' tab."
                    )
                else:
                    show_api_error(e)
            except Exception as e:
                st.error(f"Unexpected error: {e}")

with tab2:
    if not current_donor_id:
        st.info(
            "👈 **No donor selected.** Register first, or enter an existing "
            "Donor ID in the sidebar."
        )
    else:
        try:
            donor = client.get_donor(current_donor_id)

            st.markdown(f"### {donor['name']}")

            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Donor ID", donor["id"])
            with col2:
                st.metric("Total donated", f"RM {donor.get('total_donated', 0):.2f}")
            with col3:
                st.metric("Donations count", donor.get("donation_count", 0))

            st.markdown("---")
            st.markdown("#### Profile details")

            detail_data = {
                "Name": donor["name"],
                "Email": donor["email"],
                "Preferred species": donor.get("preferred_species") or "any",
                "Preferred cause": donor.get("preferred_cause") or "any",
                "Registered": (donor.get("created_at") or "—")[:19],
            }
            st.table(
                {"Field": list(detail_data.keys()), "Value": list(detail_data.values())}
            )

            st.markdown("---")
            st.markdown("#### Quick actions")
            col_a, col_b, col_c = st.columns(3)
            with col_a:
                if st.button("🎯 View Recommendations", use_container_width=True):
                    st.switch_page("pages/4_Recommendations.py")
            with col_b:
                if st.button("📚 Browse Catalog", use_container_width=True):
                    st.switch_page("pages/2_Catalog.py")
            with col_c:
                if st.button("💝 Make a Donation", use_container_width=True):
                    st.switch_page("pages/5_Donate.py")

            # Logout button
            st.markdown("---")
            if st.button("🚪 Switch donor (logout)", type="secondary"):
                st.session_state.current_donor_id = None
                st.session_state.current_donor_name = None
                st.rerun()

        except APIError as e:
            show_api_error(e)
