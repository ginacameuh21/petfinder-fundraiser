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
    inject_css,
    pet_card,
    section_title,
    show_api_error,
    simulation_banner,
)

# =========================================================================
# Bendera mata uang (ISO 4217 → gambar bendera negara)
# =========================================================================
# Peta kode mata uang → kode negara ISO 3166-1 alpha-2, dipakai untuk mengambil
# gambar bendera PNG dari flagcdn.com (gratis). Emoji bendera tidak dipakai karena
# font bawaan Windows (Chrome/Edge) tidak merender glyph regional-indicator.
_CURRENCY_COUNTRY = {
    "AED": "AE", "AFN": "AF", "ALL": "AL", "AMD": "AM", "ANG": "CW",
    "AOA": "AO", "ARS": "AR", "AUD": "AU", "AWG": "AW", "AZN": "AZ",
    "BAM": "BA", "BBD": "BB", "BDT": "BD", "BGN": "BG", "BHD": "BH",
    "BIF": "BI", "BMD": "BM", "BND": "BN", "BOB": "BO", "BRL": "BR",
    "BSD": "BS", "BTN": "BT", "BWP": "BW", "BYN": "BY", "BZD": "BZ",
    "CAD": "CA", "CDF": "CD", "CHF": "CH", "CLP": "CL", "CNY": "CN",
    "COP": "CO", "CRC": "CR", "CUP": "CU", "CVE": "CV", "CZK": "CZ",
    "DJF": "DJ", "DKK": "DK", "DOP": "DO", "DZD": "DZ", "EGP": "EG",
    "ERN": "ER", "ETB": "ET", "EUR": "EU", "FJD": "FJ", "FKP": "FK",
    "FOK": "FO", "GBP": "GB", "GEL": "GE", "GGP": "GG", "GHS": "GH",
    "GIP": "GI", "GMD": "GM", "GNF": "GN", "GTQ": "GT", "GYD": "GY",
    "HKD": "HK", "HNL": "HN", "HRK": "HR", "HTG": "HT", "HUF": "HU",
    "IDR": "ID", "ILS": "IL", "IMP": "IM", "INR": "IN", "IQD": "IQ",
    "IRR": "IR", "ISK": "IS", "JEP": "JE", "JMD": "JM", "JOD": "JO",
    "JPY": "JP", "KES": "KE", "KGS": "KG", "KHR": "KH", "KID": "KI",
    "KMF": "KM", "KRW": "KR", "KWD": "KW", "KYD": "KY", "KZT": "KZ",
    "LAK": "LA", "LBP": "LB", "LKR": "LK", "LRD": "LR", "LSL": "LS",
    "LYD": "LY", "MAD": "MA", "MDL": "MD", "MGA": "MG", "MKD": "MK",
    "MMK": "MM", "MNT": "MN", "MOP": "MO", "MRU": "MR", "MUR": "MU",
    "MVR": "MV", "MWK": "MW", "MXN": "MX", "MYR": "MY", "MZN": "MZ",
    "NAD": "NA", "NGN": "NG", "NIO": "NI", "NOK": "NO", "NPR": "NP",
    "NZD": "NZ", "OMR": "OM", "PAB": "PA", "PEN": "PE", "PGK": "PG",
    "PHP": "PH", "PKR": "PK", "PLN": "PL", "PYG": "PY", "QAR": "QA",
    "RON": "RO", "RSD": "RS", "RUB": "RU", "RWF": "RW", "SAR": "SA",
    "SBD": "SB", "SCR": "SC", "SDG": "SD", "SEK": "SE", "SGD": "SG",
    "SHP": "SH", "SLE": "SL", "SLL": "SL", "SOS": "SO", "SRD": "SR",
    "SSP": "SS", "STN": "ST", "SYP": "SY", "SZL": "SZ", "THB": "TH",
    "TJS": "TJ", "TMT": "TM", "TND": "TN", "TOP": "TO", "TRY": "TR",
    "TTD": "TT", "TVD": "TV", "TWD": "TW", "TZS": "TZ", "UAH": "UA",
    "UGX": "UG", "USD": "US", "UYU": "UY", "UZS": "UZ", "VES": "VE",
    "VND": "VN", "VUV": "VU", "WST": "WS", "XAF": "CM", "XCD": "AG",
    "XOF": "SN", "XPF": "PF", "YER": "YE", "ZAR": "ZA", "ZMW": "ZM",
    "ZWL": "ZW",
}


# Bendera PNG DISIMPAN LOKAL di `frontend/flags/` (di-bundel di repo). Gambar
# eksternal (flagcdn) tidak dirender di lingkungan app (diduga diblokir CSP),
# sedangkan file lokal diubah Streamlit menjadi data-URI same-origin — jalur yang
# sama dan terbukti dipakai untuk foto pet. flagcdn tetap dipakai sebagai cadangan
# bila file lokal tak ada.
_FLAGS_DIR = Path(__file__).resolve().parent.parent / "flags"


def _flag_url(code: str) -> str | None:
    """Sumber gambar bendera untuk kode mata uang: file PNG lokal bila ada, else URL flagcdn."""
    country = _CURRENCY_COUNTRY.get(code)
    if not country:
        return None
    local = _FLAGS_DIR / f"{country.lower()}.png"
    if local.is_file():
        return str(local)
    return f"https://flagcdn.com/w40/{country.lower()}.png"


def _on_currency_check(code: str, all_codes: list[str]) -> None:
    """Callback checkbox mata uang: jaga hanya satu yang tercentang."""
    if st.session_state.get(f"cur_chk_{code}"):
        st.session_state.currency = code
        for other in all_codes:
            if other != code:
                st.session_state[f"cur_chk_{other}"] = False
    else:
        # Minimal satu mata uang harus tetap terpilih.
        st.session_state[f"cur_chk_{code}"] = True


st.set_page_config(page_title="Donate · PawFund", page_icon="💝", layout="wide")
inject_css()
section_title("💝 Make a Donation")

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

card_col, form_col = st.columns(2)

with card_col:
    pet_card(pet, key_prefix="donate")

    # Check if pet is already funded
    if pet.get("status") == "funded":
        st.warning(
            "🎉 This pet is already fully funded! Choose another pet from the catalog."
        )
        if st.button("→ Browse other pets"):
            st.switch_page("pages/2_Catalog.py")
        st.stop()

# =========================================================================
# Donation form
# =========================================================================
with form_col:
    st.markdown("### Donation details")

    # --- Kurs mata uang (donasi multi-currency) ---
    # Kurs diambil dari backend (server) pada saat halaman dimuat; nominal RM final
    # dihitung ulang di server memakai kurs yang berlaku SAAT donasi dikirim.
    try:
        fx = client.get_fx_rates()
        currencies = dict(fx.get("currencies") or {"MYR": 1.0})
        fx_live = bool(fx.get("is_live"))
        fx_fetched = fx.get("fetched_at")
    except APIError:
        currencies, fx_live, fx_fetched = {"MYR": 1.0}, False, None
    currencies.setdefault("MYR", 1.0)

    payment_method = st.selectbox(
        "Payment method",
        options=["wallet", "btc_sim"],
        index=0,
        help="wallet = simulated MYR transfer; btc_sim = simulated Bitcoin (no real BTC)",
    )

    # Rentang donasi dalam RM (wallet micro-donation: RM1–RM5; btc_sim: RM1–RM100).
    myr_min, myr_max = (1.0, 5.0) if payment_method == "wallet" else (1.0, 100.0)

    if payment_method == "btc_sim":
        st.warning(
            "⚠️ **BTC Simulation** — No real Bitcoin will be sent. "
            "A dummy BTC address will be generated for demonstration. "
            "This is a proof-of-concept for accepting Bitcoin donations; "
            "a production system would integrate a real payment processor."
        )
        st.info("BTC donations support RM1–RM100 (larger than wallet's RM1–RM5).")

    # Pilih mata uang asli donasi lewat daftar checkbox bergambar (bendera kecil).
    # Donasi dalam mata uang asing dikonversi ke MYR memakai kurs saat donasi
    # dikirim, lalu disimpan basis RM.
    currency_codes = ["MYR"] + sorted(c for c in currencies if c != "MYR")
    _popular = [
        "MYR", "USD", "SGD", "EUR", "GBP", "JPY", "CNY", "AUD",
        "INR", "IDR", "THB", "PHP", "VND", "KRW", "HKD", "TWD",
    ]
    _ordered = [c for c in _popular if c in currency_codes] + [
        c for c in currency_codes if c not in _popular
    ]
    if st.session_state.get("currency") not in currencies:
        st.session_state.currency = "MYR"

    # Daftar mata uang diringkas dalam expander agar tidak selalu tampil
    # memanjang. Expander tetap MENGEKSEKUSI isinya walau tertutup, sehingga
    # state checkbox & `session_state.currency` tidak hilang saat ditutup.
    with st.expander(
        f"Currency — {st.session_state.currency} "
        "(centang satu; dikonversi ke MYR saat submit)",
        expanded=False,
    ):
        with st.container(height=260, key="pf_currency_list"):
            for _c in _ordered:
                _flag_col, _chk_col = st.columns([1, 6])
                with _flag_col:
                    _src = _flag_url(_c)
                    if _src:
                        # Pakai st.image (ELEMEN asli Streamlit), bukan HTML di
                        # st.markdown: sanitizer Streamlit membuang tag/atribut HTML
                        # sehingga bendera tak tampil. Ukuran kecil dipaksa lewat CSS
                        # ber-scope `.st-key-pf_currency_list` (lihat components.py),
                        # agar tidak ditimpa aturan stImage global `width:100%`.
                        st.image(_src, width=30)
                with _chk_col:
                    st.checkbox(
                        _c,
                        key=f"cur_chk_{_c}",
                        value=(st.session_state.currency == _c),
                        on_change=_on_currency_check,
                        args=(_c, _ordered),
                    )

    currency = st.session_state.currency
    rate = float(currencies.get(currency) or 1.0)  # MYR per 1 unit `currency`

    # Nominal dalam mata uang terpilih, setara rentang RM di atas.
    min_amt = round(myr_min / rate, 2)
    max_amt = round(myr_max / rate, 2)
    if max_amt <= min_amt:
        max_amt = min_amt
    default_amt = max_amt
    step = round((max_amt - min_amt) / 10, 2) or 0.01

    with st.form("donation_form", clear_on_submit=False):
        amount = st.number_input(
            f"Donation amount ({currency})",
            min_value=min_amt,
            max_value=max_amt,
            value=default_amt,
            step=step,
            key=f"pf_amount_{payment_method}_{currency}",
            help=f"Micro-donation: RM{myr_min:.0f} to RM{myr_max:.0f} per transaction.",
        )

        amount_myr = round(amount * rate, 2)
        if currency == "MYR":
            st.caption(f"Amount: **RM {amount_myr:.2f}**")
        else:
            src = "live rate" if fx_live else "indicative rate"
            st.caption(
                f"≈ **RM {amount_myr:.2f}** · 1 {currency} = {rate:.4f} MYR ({src})"
            )
        if payment_method == "btc_sim":
            st.caption(f"≈ {amount_myr / 300000:.8f} BTC (at fixed rate RM300,000/BTC)")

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
                currency=currency,
            )
        st.session_state.last_btc_tx = result
        st.success("✅ **BTC deposit created!**")
        st.balloons()
    except APIError as e:
        if e.code == "AMOUNT_OUT_OF_RANGE":
            st.error(f"Amount must be between RM{myr_min:.0f} and RM{myr_max:.0f}.")
        elif e.code == "UNSUPPORTED_CURRENCY":
            st.error("That currency is not supported. Please pick another one.")
        else:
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
                currency=currency,
                note=note.strip() if note else None,
            )

        # Show result
        st.success(f"✅ **Donation #{donation['id']} confirmed!**")
        st.balloons()

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Amount (MYR)", f"RM {donation['amount']:.2f}")
        with col2:
            st.metric("Status", donation["status"].upper())
        with col3:
            st.metric("Transaction ID", donation["id"])

        orig_cur = donation.get("original_currency")
        if orig_cur and orig_cur != "MYR" and donation.get("original_amount") is not None:
            st.caption(
                f"You donated **{donation['original_amount']:.2f} {orig_cur}** "
                f"· converted at 1 {orig_cur} = {donation['fx_rate']:.4f} MYR "
                f"· **RM {donation['amount']:.2f}** credited."
            )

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
            st.error(f"Amount must be between RM{myr_min:.0f} and RM{myr_max:.0f}.")
        elif e.code == "UNSUPPORTED_CURRENCY":
            st.error("That currency is not supported. Please pick another one.")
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
        orig_cur = last_btc.get("original_currency")
        orig_line = ""
        if orig_cur and orig_cur != "MYR" and last_btc.get("original_amount") is not None:
            orig_line = (
                f"- Original: {last_btc['original_amount']:.2f} {orig_cur} "
                f"(1 {orig_cur} = {last_btc['fx_rate']:.4f} MYR)\n"
            )
        st.markdown(
            f"- Transaction hash: `{last_btc['tx_hash']}`\n"
            f"- BTC address (dummy): `{last_btc['btc_address']}`\n"
            f"{orig_line}"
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
