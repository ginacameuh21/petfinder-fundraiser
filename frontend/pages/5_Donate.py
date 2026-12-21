"""Donate page — micro-donation to selected pet (wallet + BTC simulation)."""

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

st.set_page_config(page_title="Donate · PawFund", page_icon="💝", layout="wide")
st.title("💝 Make a Donation")

simulation_banner()

client = get_client()

# Donor from sidebar
donor_id = donor_selector(client)

# =========================================================================
# Check prerequisites
# =========================================================================
if not donor_id:
    st.warning(
        "👈 **No donor selected.** Please register or enter your Donor ID in the sidebar."
    )
    if st.button("→ Go to Donor Profile"):
        st.switch_page("pages/3_Donor_Profile.py")
    st.stop()

# Get selected pet from session state
selected_pet_id = st.session_state.get("selected_pet_id")

if not selected_pet_id:
    st.info(
        "**No pet selected.** Browse the catalog or recommendations first, "
        "then click 'Donate' on any pet to start."
    )
    col1, col2 = st.columns(2)
    with col1:
        if st.button("📚 Browse Catalog", use_container_width=True):
            st.switch_page("pages/2_Catalog.py")
    with col2:
        if st.button("🎯 View Recommendations", use_container_width=True):
            st.switch_page("pages/4_Recommendations.py")
    st.stop()

# Fetch pet
try:
    pet = client.get_pet(selected_pet_id)
except APIError as e:
    if e.code == "PET_NOT_FOUND":
        st.error("Selected pet was not found. It may have been removed.")
        del st.session_state.selected_pet_id
        st.stop()
    show_api_error(e)
    st.stop()

# =========================================================================
# Pet summary
# =========================================================================
st.markdown("### Your selected pet")

with st.container(border=True):
    col1, col2 = st.columns([1, 2])
    with col1:
        if pet.get("photo_url"):
            st.image(photo_url_full(pet["photo_url"]), use_container_width=True)
    with col2:
        label = pet.get("urgency_label") or ""
        st.markdown(f"#### {urgency_color(label)} {pet['name']}")
        st.write(f"**Species:** {pet['species']} · **Shelter:** {pet['shelter_name']}")
        st.write(
            f"**Story:** {pet['story'][:300]}{'...' if len(pet['story']) > 300 else ''}"
        )

        if pet.get("urgency_score") is not None:
            st.write(f"**Urgency:** {pet['urgency_score']:.1f} ({label})")

        if pet.get("target_amount", 0) > 0:
            pct = pet.get("raised_amount", 0) / pet["target_amount"]
            st.progress(
                min(pct, 1.0),
                text=(
                    f"RM {pet.get('raised_amount', 0):.2f} / "
                    f"RM {pet['target_amount']:.2f} ({pct*100:.0f}%)"
                ),
            )

# Check if pet is already funded
if pet.get("status") == "funded":
    st.warning("🎉 This pet is already fully funded! Choose another pet from the catalog.")
    if st.button("→ Browse other pets"):
        st.switch_page("pages/2_Catalog.py")
    st.stop()

# =========================================================================
# Donation form
# =========================================================================
st.markdown("---")
st.markdown("### Donation details")

payment_method = st.selectbox(
    "Payment method",
    options=["wallet", "btc_sim"],
    index=0,
    help="wallet = simulated MYR transfer; btc_sim = simulated Bitcoin (no real BTC)",
)

if payment_method == "btc_sim":
    st.warning(
        "⚠️ **BTC Simulation** — No real Bitcoin will be sent. "
        "A dummy BTC address will be generated for demonstration. "
        "This is a proof-of-concept for accepting Bitcoin donations; "
        "a production system would integrate a real payment processor."
    )
    st.info("BTC donations support RM1–RM100 (larger than wallet's RM1–RM5).")

with st.form("donation_form", clear_on_submit=False):
    if payment_method == "wallet":
        amount = st.number_input(
            "Donation amount (RM)",
            min_value=1.0,
            max_value=5.0,
            value=5.0,
            step=1.0,
            help="Micro-donation: RM1 to RM5 per transaction (spec §B3)",
        )
    else:
        amount = st.number_input(
            "BTC donation amount (RM equivalent)",
            min_value=1.0,
            max_value=100.0,
            value=5.0,
            step=1.0,
            key="btc_amount",
        )
        st.caption(f"≈ {amount / 300000:.8f} BTC (at fixed rate RM300,000/BTC)")

    note = st.text_area(
        "Personal message (optional)",
        placeholder="e.g. 'Semoga cepat sembuh!' or 'Wishing you a happy home'",
        max_chars=200,
        height=80,
    )

    st.markdown(
        "**Important (escrow simulation):** "
        "Your donation will enter **escrow** (status=held). "
        "The shelter decides when to release funds (per spec §5.3). "
        "Only after release does `raised_amount` increase."
    )

    submit = st.form_submit_button(
        "💝 Submit Donation", use_container_width=True, type="primary"
    )

# =========================================================================
# Handle submission — BTC branch (E-14)
# =========================================================================
if submit and payment_method == "btc_sim":
    try:
        with st.spinner("Creating BTC deposit..."):
            result = client.btc_deposit(
                donor_id=donor_id,
                pet_id=selected_pet_id,
                amount_rm=amount,
            )
        st.session_state.last_btc_tx = result
        st.success("✅ **BTC deposit created!**")
        st.balloons()
    except APIError as e:
        show_api_error(e)

# =========================================================================
# Handle submission — wallet branch (E-09)
# =========================================================================
elif submit:
    try:
        with st.spinner("Processing donation..."):
            donation = client.create_donation(
                pet_id=selected_pet_id,
                donor_id=donor_id,
                amount=amount,
                payment_method=payment_method,
                note=note.strip() if note else None,
            )

        # Show result
        st.success(f"✅ **Donation #{donation['id']} confirmed!**")
        st.balloons()

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Amount", f"RM {donation['amount']:.2f}")
        with col2:
            st.metric("Status", donation["status"].upper())
        with col3:
            st.metric("Transaction ID", donation["id"])

        # Escrow explanation based on status
        if donation["status"] == "held":
            st.info(
                "🔒 **In escrow.** Your donation is **held** — safe but not counted yet. "
                "The shelter will release funds once the target is reached "
                "or they decide to close the campaign. "
                "You can track status via the Shelter Dashboard page."
            )
        elif donation["status"] == "confirmed":
            st.success(
                "✅ **Counted immediately.** ESCROW_MODE is off in this deployment — "
                "your donation is already included in the pet's raised amount."
            )

        st.markdown("---")
        st.markdown("### What happens next?")
        st.markdown(
            """
1. 🔒 **Donation held in escrow** (status=held)
2. 📊 **Shelter reviews** the pet's progress on their dashboard
3. ✅ **Shelter releases funds** when target reached or campaign closes
4. 💰 **Raised amount updates** and (if target reached) pet marked as `funded`
5. 🏠 **Pet goes to forever home**
"""
        )

        # Actions
        col_a1, col_a2, col_a3 = st.columns(3)
        with col_a1:
            if st.button("💝 Donate again", use_container_width=True):
                st.rerun()
        with col_a2:
            if st.button("🎯 More recommendations", use_container_width=True):
                st.switch_page("pages/4_Recommendations.py")
        with col_a3:
            if st.button("👤 View my profile", use_container_width=True):
                st.switch_page("pages/3_Donor_Profile.py")

    except APIError as e:
        if e.code == "PET_ALREADY_FUNDED":
            st.error("🎉 This pet was just fully funded! Try another pet.")
        elif e.code == "AMOUNT_OUT_OF_RANGE":
            st.error("Amount must be between RM1 and RM5.")
        else:
            show_api_error(e)
    except Exception as e:
        st.error(f"Unexpected error: {e}")

# =========================================================================
# Persistent BTC panel — survives reruns so the dev confirm button works
# =========================================================================
last_btc = st.session_state.get("last_btc_tx")
if last_btc and last_btc.get("status") == "pending":
    with st.container(border=True):
        st.markdown("#### 🪙 BTC transaction (simulated)")
        st.markdown(
            f"- Transaction hash: `{last_btc['tx_hash']}`\n"
            f"- BTC address (dummy): `{last_btc['btc_address']}`\n"
            f"- Amount: RM {last_btc['amount_rm']:.2f} ≈ "
            f"{last_btc['amount_btc_sim']:.8f} BTC\n"
            f"- Status: **{last_btc['status'].upper()}**"
        )
        st.info(
            "🔒 **Simulation only.** This is a dummy BTC transaction. "
            "In a real system, the donor would send BTC to the address above, "
            "and once confirmed on-chain, the donation would transition. "
            "For this demo, use the 'Confirm' button below to simulate confirmation."
        )
        if st.button(
            "🧪 Simulate BTC Confirmation (dev-only)",
            key=f"btc_confirm_{last_btc['tx_hash']}",
        ):
            try:
                with st.spinner("Simulating BTC confirmation..."):
                    conf = client.btc_confirm(last_btc["tx_hash"])
                st.session_state.last_btc_tx = {**last_btc, "status": conf["status"]}
                st.rerun()
            except APIError as e:
                show_api_error(e)
elif last_btc:
    st.success(f"✅ BTC deposit status: **{last_btc['status'].upper()}**")
    if last_btc["status"] == "held":
        st.info(
            "🔒 **In escrow.** Release the funds from the Shelter Dashboard "
            "to count them toward the pet's raised amount."
        )

# =========================================================================
# Cancel / change selection
# =========================================================================
st.markdown("---")
if st.button("🔄 Choose different pet"):
    del st.session_state.selected_pet_id
    st.switch_page("pages/2_Catalog.py")
