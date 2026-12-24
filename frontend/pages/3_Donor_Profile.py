"""Donor Profile — register, login, lupa password, dan lihat profil."""

# Streamlit Cloud menjalankan app dari CWD repo root — pastikan `frontend/`
# ada di sys.path agar `from api_client import ...` / `components` bekerja.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st  # noqa: E402

from api_client import APIError, get_client
from components import (
    donor_badge_card,
    inject_css,
    section_title,
    show_api_error,
    simulation_banner,
)

st.set_page_config(page_title="Donor Profile · PawFund", page_icon="👤", layout="wide")
inject_css()
section_title("👤 Donor Profile")

simulation_banner()

client = get_client()


def _sign_in(donor: dict) -> None:
    """Simpan identitas donor ke session → dipakai sidebar & halaman lain."""
    st.session_state.current_donor_id = donor["id"]
    st.session_state.current_donor_name = donor["name"]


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

if current_donor:
    st.success(f"✅ Signed in as **{current_donor['name']}** (ID: {current_donor['id']})")

# =========================================================================
# Tabs: Register + Login + Forgot Password + View
# =========================================================================
tab_reg, tab_login, tab_forgot, tab_view = st.tabs(
    ["📝 Register", "🔑 Login", "🔒 Forgot Password", "👤 View Profile"]
)

# -------------------------------------------------------------------------
# Register
# -------------------------------------------------------------------------
with tab_reg:
    st.markdown("### Create your donor account")
    st.caption("Register to get personalized pet recommendations and start donating.")

    with st.form("donor_register_form", clear_on_submit=False):
        col1, col2 = st.columns(2)

        with col1:
            name = st.text_input("Your name *", placeholder="e.g. Aisyah")
            email = st.text_input("Email *", placeholder="e.g. aisyah@example.com")
            password = st.text_input("Password * (min. 6 characters)", type="password")
            confirm = st.text_input("Confirm password *", type="password")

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
        if len(password) < 6:
            errors.append("Password must be at least 6 characters")
        if password != confirm:
            errors.append("Passwords do not match")

        if errors:
            for e in errors:
                st.error(e)
        else:
            try:
                with st.spinner("Registering..."):
                    donor = client.create_donor(
                        name=name.strip(),
                        email=email.strip(),
                        password=password,
                        preferred_species=(
                            preferred_species if preferred_species != "any" else None
                        ),
                        preferred_cause=preferred_cause or None,
                    )

                _sign_in(donor)
                st.success(f"✅ Registered as **{donor['name']}** (ID: {donor['id']})")
                st.balloons()
                st.info("Now you can browse recommendations and donate!")
                st.rerun()

            except APIError as e:
                if e.code == "EMAIL_ALREADY_EXISTS":
                    st.error(
                        f"❌ Email **{email}** is already registered. "
                        "Please log in via the '🔑 Login' tab."
                    )
                else:
                    show_api_error(e)
            except Exception as e:
                st.error(f"Unexpected error: {e}")

# -------------------------------------------------------------------------
# Login
# -------------------------------------------------------------------------
with tab_login:
    st.markdown("### Log in to your donor account")
    st.caption("Sign back in with your email and password.")

    with st.form("donor_login_form", clear_on_submit=False):
        login_email = st.text_input("Email", placeholder="e.g. aisyah@example.com")
        login_password = st.text_input("Password", type="password")
        do_login = st.form_submit_button(
            "🔑 Login", use_container_width=True, type="primary"
        )

    if do_login:
        try:
            with st.spinner("Logging in..."):
                donor = client.login_donor(login_email.strip(), login_password)
            _sign_in(donor)
            st.success(f"✅ Welcome back, **{donor['name']}**!")
            st.rerun()
        except APIError as e:
            if e.code == "DONOR_NOT_FOUND":
                st.error("❌ Email is not registered yet. Please register first.")
            elif e.code == "INVALID_PASSWORD":
                st.error("❌ Incorrect password. Try again or use '🔒 Forgot Password'.")
            elif e.code == "NO_PASSWORD_SET":
                st.warning(
                    "⚠️ This account has no password set. "
                    "Use the '🔒 Forgot Password' tab to create a new one."
                )
            else:
                show_api_error(e)
        except Exception as e:
            st.error(f"Unexpected error: {e}")

# -------------------------------------------------------------------------
# Forgot password
# -------------------------------------------------------------------------
with tab_forgot:
    st.markdown("### Forgot your password?")
    st.caption(
        "Enter your registered email and a new password. (Demo: no email verification.)"
    )

    with st.form("donor_forgot_form", clear_on_submit=False):
        forgot_email = st.text_input("Registered email", placeholder="e.g. aisyah@example.com")
        new_password = st.text_input("New password (min. 6 characters)", type="password")
        new_confirm = st.text_input("Confirm new password", type="password")
        do_reset = st.form_submit_button(
            "🔒 Reset Password", use_container_width=True, type="primary"
        )

    if do_reset:
        errors = []
        if not forgot_email.strip():
            errors.append("Email is required")
        elif "@" not in forgot_email:
            errors.append("Email looks invalid")
        if len(new_password) < 6:
            errors.append("Password must be at least 6 characters")
        if new_password != new_confirm:
            errors.append("Passwords do not match")

        if errors:
            for e in errors:
                st.error(e)
        else:
            try:
                with st.spinner("Resetting password..."):
                    donor = client.reset_donor_password(
                        forgot_email.strip(), new_password
                    )
                st.success(
                    f"✅ Password for **{donor['name']}** has been reset. "
                    "Please log in via the '🔑 Login' tab."
                )
            except APIError as e:
                if e.code == "DONOR_NOT_FOUND":
                    st.error("❌ Email is not registered.")
                else:
                    show_api_error(e)
            except Exception as e:
                st.error(f"Unexpected error: {e}")

# -------------------------------------------------------------------------
# View profile
# -------------------------------------------------------------------------
with tab_view:
    if not current_donor_id:
        st.info(
            "👈 **Not logged in.** Please log in via the '🔑 Login' tab, "
            "or register first in the '📝 Register' tab."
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

            st.markdown("#### 🏅 Your badge")
            donor_badge_card(donor)

            st.markdown("---")
            st.markdown("#### 🌱 Community Engagement")
            st.caption(
                "Verified community actions unlock sponsor funds for the pets "
                "(simulated) and earn bonus points — protected by anti-abuse filters."
            )

            try:
                eng = client.get_engagement_summary(current_donor_id)
            except APIError as e:
                eng = None
                show_api_error(e)

            if eng:
                e1, e2, e3 = st.columns(3)
                with e1:
                    st.metric("Verified actions", eng.get("verified_actions", 0))
                with e2:
                    st.metric(
                        "Sponsor funds unlocked",
                        f"RM {float(eng.get('sponsor_funds_unlocked_myr', 0) or 0):.2f}",
                    )
                with e3:
                    st.metric(
                        "Sponsor pool left",
                        f"RM {float(eng.get('sponsor_pool_remaining_myr', 0) or 0):.2f}",
                    )
                blocked = int(eng.get("blocked_actions", 0) or 0)
                if blocked:
                    st.caption(
                        f"🛡️ {blocked} action(s) blocked by anti-abuse filters."
                    )

            def _submit_engagement(action_type, pet_id=None):
                try:
                    res = client.record_engagement(
                        current_donor_id, action_type, pet_id
                    )
                except APIError as e:
                    show_api_error(e)
                    return
                if res.get("status") == "credited":
                    st.toast(
                        f"✅ +{res.get('points', 0)} points · "
                        f"RM {float(res.get('contribution_myr', 0) or 0):.2f} unlocked",
                        icon="✅",
                    )
                    st.rerun()
                else:
                    st.warning(
                        f"⚠️ Not credited — blocked by anti-abuse "
                        f"(`{res.get('reason')}`)."
                    )

            col_eng1, col_eng2 = st.columns(2)
            with col_eng1:
                with st.expander("📢 Share a pet", expanded=False):
                    try:
                        _page = client.list_pets(
                            limit=25, sort="urgency_score", order="desc"
                        )
                        _pets = _page.get("items", [])
                    except APIError:
                        _pets = []
                    if not _pets:
                        st.caption("No pets available to share right now.")
                    else:
                        _opts = {
                            f"#{p['id']} · {p['name']}": p["id"] for p in _pets
                        }
                        _choice = st.selectbox(
                            "Pick a pet to share",
                            list(_opts.keys()),
                            key="eng_share_pet_select",
                        )
                        if st.button(
                            "📢 Share & unlock RM 0.50",
                            key="eng_share_btn",
                            use_container_width=True,
                        ):
                            _submit_engagement("share_pet", _opts[_choice])
            with col_eng2:
                if st.button(
                    "✅ Complete my profile (+RM 1.00)",
                    key="eng_profile_btn",
                    use_container_width=True,
                ):
                    _submit_engagement("complete_profile")
                if st.button(
                    "🔁 Pledge a recurring donation (+RM 1.50)",
                    key="eng_recurring_btn",
                    use_container_width=True,
                ):
                    _submit_engagement("recurring_donation")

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
            if st.button("🚪 Logout", type="secondary"):
                st.session_state.current_donor_id = None
                st.session_state.current_donor_name = None
                st.rerun()

        except APIError as e:
            show_api_error(e)
