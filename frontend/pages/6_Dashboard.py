"""Shelter Dashboard — track pets, funds, escrow status."""

# Streamlit Cloud menjalankan app dari CWD repo root — pastikan `frontend/`
# ada di sys.path agar `from api_client import ...` / `components` bekerja.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pandas as pd  # noqa: E402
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

st.set_page_config(page_title="Dashboard · PawFund", page_icon="📊", layout="wide")
inject_css()
section_title("📊 Shelter Dashboard")

simulation_banner()

client = get_client()

# =========================================================================
# Shelter filter
# =========================================================================
st.markdown("### Filter by shelter")
col1, col2 = st.columns([2, 1])
with col1:
    shelter_filter = st.text_input(
        "Shelter name (leave blank to see all)",
        placeholder="e.g. SPCA Selangor",
        key="dashboard_shelter_filter",
    )
with col2:
    st.write("")
    refresh = st.button("🔄 Refresh", use_container_width=True)

# =========================================================================
# Fetch pets
# =========================================================================
with st.spinner("Loading pets..."):
    try:
        pets_result = client.list_pets(
            shelter_name=shelter_filter.strip() or None,
            limit=100,
            sort="urgency_score",
            order="desc",
        )
        pets = pets_result.get("items", [])
        total = pets_result.get("total", 0)
    except APIError as e:
        show_api_error(e)
        pets = []
        total = 0

if not pets:
    st.info("No pets found. Upload some pets first.")
    st.stop()

# =========================================================================
# Overview metrics
# =========================================================================
st.markdown("### Overview")
col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric("Total pets", total)
with col2:
    total_raised = sum(p.get("raised_amount", 0) for p in pets)
    st.metric("Total raised", f"RM {total_raised:.2f}")
with col3:
    funded = sum(1 for p in pets if p.get("status") == "funded")
    st.metric("Funded", funded)
with col4:
    with_scores = sum(1 for p in pets if p.get("urgency_score") is not None)
    st.metric("Scored", f"{with_scores}/{len(pets)}")

# =========================================================================
# Donor leaderboard (gamification: 10 pts/donation + 5 pts per RM)
# =========================================================================
st.markdown("### 🏆 Donor Leaderboard")
st.caption("Top donors by PawFund points — counted donations only (released/confirmed).")

try:
    leaderboard_result = client.get_leaderboard(limit=10)
    leaderboard_items = leaderboard_result.get("items", [])
except APIError as e:
    show_api_error(e)
    leaderboard_items = []

if not leaderboard_items:
    st.info("No counted donations yet — the leaderboard is empty.")
else:
    medals = {0: "🥇", 1: "🥈", 2: "🥉"}
    leaderboard_rows = []
    for rank, entry in enumerate(leaderboard_items):
        stars = int(entry.get("stars", 0) or 0)
        leaderboard_rows.append(
            {
                "Rank": f"{medals.get(rank, '')} #{rank + 1}",
                "Donor": entry.get("name", "—"),
                "Stars": "★" * stars + "☆" * (5 - stars),
                "Level": entry.get("level_label", "—"),
                "Points": entry.get("points", 0),
                "Counted donations": entry.get("counted_donations", 0),
                "Total (RM)": f"RM {entry.get('counted_total_myr', 0):.2f}",
            }
        )
    st.dataframe(
        pd.DataFrame(leaderboard_rows), use_container_width=True, hide_index=True
    )

# =========================================================================
# Pets table
# =========================================================================
st.markdown("### Pets")
st.caption(f"Showing {len(pets)} of {total} pets — sorted by urgency desc")

# Build table data
table_data = []
for p in pets:
    table_data.append(
        {
            "ID": p["id"],
            "Name": p["name"],
            "Species": p["species"],
            "Urgency": (
                f"{p.get('urgency_score', 0):.1f}"
                if p.get("urgency_score") is not None
                else "—"
            ),
            "Label": f"{urgency_color(p.get('urgency_label'))} {p.get('urgency_label', '—')}",
            "Raised": f"RM {p.get('raised_amount', 0):.2f}",
            "Target": f"RM {p.get('target_amount', 0):.2f}",
            "Status": p.get("status", "—"),
        }
    )

df = pd.DataFrame(table_data)
st.dataframe(df, use_container_width=True, hide_index=True)

# =========================================================================
# Detail view — select a pet
# =========================================================================
st.markdown("---")
st.markdown("### Manage a pet")

pet_options = {f"#{p['id']} · {p['name']} ({p['status']})": p for p in pets}
if pet_options:
    selected_label = st.selectbox("Select pet", list(pet_options.keys()))
    pet = pet_options[selected_label]
    pet_id = pet["id"]

    # Pet summary
    col_a, col_b = st.columns([1, 2])
    with col_a:
        if pet.get("photo_url"):
            render_photo(pet["photo_url"])
    with col_b:
        st.markdown(f"#### {urgency_color(pet.get('urgency_label'))} {pet['name']}")
        st.write(f"**Species:** {pet['species']} · **Condition:** {pet['medical_condition']}")
        st.write(f"**Story:** {pet['story'][:200]}...")

        # Progress
        if pet.get("target_amount", 0) > 0:
            pct = pet.get("raised_amount", 0) / pet["target_amount"]
            st.progress(
                min(pct, 1.0),
                text=(
                    f"RM {pet.get('raised_amount', 0):.2f} / "
                    f"RM {pet['target_amount']:.2f} ({pct*100:.0f}%)"
                ),
            )
        else:
            st.write(f"**Raised:** RM {pet.get('raised_amount', 0):.2f} (no target set)")

        # Scores
        if pet.get("urgency_score") is not None:
            st.write(
                f"**Urgency:** {pet['urgency_score']:.1f} · "
                f"**Appeal:** {pet.get('emotional_appeal', 0):.1f} · "
                f"**Confidence:** {pet.get('confidence', 0):.2f}"
            )

        # Re-score button
        if st.button("🔄 Re-score this pet", key=f"rescore_{pet_id}"):
            try:
                with st.spinner("Re-scoring..."):
                    client.rescore_pet(pet_id)
                st.success("Re-scored! Refreshing...")
                st.rerun()
            except APIError as e:
                show_api_error(e)

    # =========================================================================
    # Escrow management — donations for this pet
    # =========================================================================
    st.markdown("#### Donations for this pet")

    try:
        donations_result = client.list_donations(pet_id=pet_id, limit=100)
        donations = donations_result.get("items", [])
    except APIError as e:
        show_api_error(e)
        donations = []

    if not donations:
        st.info("No donations yet for this pet.")
    else:
        # Summary
        status_counts = {}
        for d in donations:
            s = d.get("status", "unknown")
            status_counts[s] = status_counts.get(s, 0) + 1

        col_s1, col_s2, col_s3 = st.columns(3)
        with col_s1:
            st.metric("Total donations", len(donations))
        with col_s2:
            st.metric("Held (escrow)", status_counts.get("held", 0))
        with col_s3:
            st.metric("Released", status_counts.get("released", 0))

        # Table
        donation_rows = []
        for d in donations:
            donation_rows.append(
                {
                    "ID": d["id"],
                    "Donor": d["donor_id"],
                    "Amount": f"RM {d['amount']:.2f}",
                    "Status": d["status"],
                    "Method": d["payment_method"],
                    "Created": (d.get("created_at") or "")[:19],
                }
            )
        st.dataframe(pd.DataFrame(donation_rows), use_container_width=True, hide_index=True)

        # Release / Refund controls
        st.markdown("##### Release or refund a donation")
        st.caption(
            "🟡 **held** = funds are in escrow, not yet counted toward raised amount. "
            "**Release** = move to 'released' (counts toward raised, may auto-fund the pet). "
            "**Refund** = return to donor (never counted)."
        )

        held_donations = [d for d in donations if d["status"] == "held"]
        if not held_donations:
            st.info("No donations in 'held' status — nothing to release or refund.")
        else:
            for d in held_donations:
                cols = st.columns([3, 1, 1, 1])
                with cols[0]:
                    st.write(
                        f"💝 **Donation #{d['id']}** — "
                        f"RM {d['amount']:.2f} from donor #{d['donor_id']}"
                    )
                with cols[1]:
                    if st.button(
                        "✅ Release", key=f"release_{d['id']}", use_container_width=True
                    ):
                        try:
                            client.release_donation(d["id"])
                            st.success(f"Released #{d['id']}")
                            st.rerun()
                        except APIError as e:
                            show_api_error(e)
                with cols[2]:
                    if st.button(
                        "↩️ Refund", key=f"refund_{d['id']}", use_container_width=True
                    ):
                        try:
                            client.refund_donation(d["id"])
                            st.success(f"Refunded #{d['id']}")
                            st.rerun()
                        except APIError as e:
                            show_api_error(e)
                with cols[3]:
                    st.write("")  # spacer
