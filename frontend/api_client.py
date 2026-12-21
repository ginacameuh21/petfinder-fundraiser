"""PawFund API client — wrapper around backend HTTP endpoints.

Semua komunikasi ke backend harus lewat sini (jangan panggil requests/httpx
langsung dari halaman Streamlit).
"""

import os
from typing import Any, Dict, Optional

import httpx


def _get_api_base_url() -> str:
    """Resolusi API base URL: Streamlit secrets → env var → localhost default.

    Di Streamlit Community Cloud, set secret `PAWFUND_API_URL` menuju URL backend
    (mis. https://<user>-pawfund-backend.hf.space).
    """
    try:
        import streamlit as st

        return st.secrets["PAWFUND_API_URL"]
    except Exception:  # secrets file tidak ada / key hilang / di luar runtime Streamlit
        return os.environ.get("PAWFUND_API_URL", "http://localhost:8000")


API_BASE_URL = _get_api_base_url()

# Timeout for HTTP calls. Dinaikkan ke 60 s untuk toleransi cold start HF Spaces
# (container sleep saat idle → request pertama bisa ~30-60 s).
DEFAULT_TIMEOUT = 60.0


class APIError(Exception):
    """Wraps backend error response: {error: {code, message, details}}."""

    def __init__(self, status_code: int, code: str, message: str, details: Any = None):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details
        super().__init__(f"[{status_code}] {code}: {message}")


class PawFundClient:
    def __init__(self, base_url: str = API_BASE_URL, timeout: float = DEFAULT_TIMEOUT):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._client = httpx.Client(base_url=self.base_url, timeout=timeout)

    def _handle_error(self, response: httpx.Response) -> None:
        """Parse backend error dan raise APIError."""
        try:
            body = response.json()
            err = body.get("error", {})
            raise APIError(
                status_code=response.status_code,
                code=err.get("code", "UNKNOWN"),
                message=err.get("message", response.text[:200]),
                details=err.get("details"),
            )
        except (ValueError, KeyError):
            raise APIError(
                status_code=response.status_code,
                code="UNKNOWN",
                message=response.text[:200] or "Unknown error",
            )

    # --- Health ---
    def health(self) -> Dict[str, Any]:
        r = self._client.get("/api/health")
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    # --- Pets ---
    def upload_pet(
        self,
        name: str,
        species: str,
        story: str,
        shelter_name: str,
        photo_bytes: bytes,
        photo_filename: str = "upload.jpg",
        photo_mime: str = "image/jpeg",
        breed: Optional[str] = None,
        age_months: Optional[int] = None,
        gender: str = "unknown",
        location: Optional[str] = None,
        medical_condition: str = "healthy",
        days_in_shelter: int = 0,
        target_amount: float = 0.0,
        shelter_contact: Optional[str] = None,
    ) -> Dict[str, Any]:
        data = {
            "name": name,
            "species": species,
            "story": story,
            "shelter_name": shelter_name,
            "gender": gender,
            "medical_condition": medical_condition,
            "days_in_shelter": str(days_in_shelter),
            "target_amount": str(target_amount),
        }
        if breed:
            data["breed"] = breed
        if age_months is not None:
            data["age_months"] = str(age_months)
        if location:
            data["location"] = location
        if shelter_contact:
            data["shelter_contact"] = shelter_contact

        files = {"photo": (photo_filename, photo_bytes, photo_mime)}
        r = self._client.post("/api/pets", data=data, files=files)
        if r.status_code != 201:
            self._handle_error(r)
        return r.json()

    def list_pets(
        self,
        species: Optional[str] = None,
        status: Optional[str] = None,
        shelter_name: Optional[str] = None,
        min_urgency: Optional[float] = None,
        max_urgency: Optional[float] = None,
        sort: str = "urgency_score",
        order: str = "desc",
        limit: int = 20,
        offset: int = 0,
    ) -> Dict[str, Any]:
        params = {"sort": sort, "order": order, "limit": limit, "offset": offset}
        if species:
            params["species"] = species
        if status:
            params["status"] = status
        if shelter_name:
            params["shelter_name"] = shelter_name
        if min_urgency is not None:
            params["min_urgency"] = min_urgency
        if max_urgency is not None:
            params["max_urgency"] = max_urgency
        r = self._client.get("/api/pets", params=params)
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    def get_pet(self, pet_id: int) -> Dict[str, Any]:
        r = self._client.get(f"/api/pets/{pet_id}")
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    def rescore_pet(self, pet_id: int, story: Optional[str] = None) -> Dict[str, Any]:
        body = {}
        if story:
            body["story"] = story
        r = self._client.post(f"/api/pets/{pet_id}/score", json=body)
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    # --- Donors ---
    def create_donor(
        self,
        name: str,
        email: str,
        preferred_species: Optional[str] = None,
        preferred_cause: Optional[str] = None,
    ) -> Dict[str, Any]:
        body = {"name": name, "email": email}
        if preferred_species:
            body["preferred_species"] = preferred_species
        if preferred_cause:
            body["preferred_cause"] = preferred_cause
        r = self._client.post("/api/donors", json=body)
        if r.status_code != 201:
            self._handle_error(r)
        return r.json()

    def get_donor(self, donor_id: int) -> Dict[str, Any]:
        r = self._client.get(f"/api/donors/{donor_id}")
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    # --- Recommendations ---
    def get_recommendations(
        self,
        donor_id: int,
        top_k: int = 10,
        species: Optional[str] = None,
        min_urgency: Optional[float] = None,
    ) -> Dict[str, Any]:
        params = {"donor_id": donor_id, "top_k": top_k}
        if species:
            params["species"] = species
        if min_urgency is not None:
            params["min_urgency"] = min_urgency
        r = self._client.get("/api/recommendations", params=params)
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    # --- Donations ---
    def create_donation(
        self,
        pet_id: int,
        donor_id: int,
        amount: float,
        payment_method: str = "wallet",
        note: Optional[str] = None,
    ) -> Dict[str, Any]:
        body = {
            "pet_id": pet_id,
            "donor_id": donor_id,
            "amount": amount,
            "payment_method": payment_method,
        }
        if note:
            body["note"] = note
        r = self._client.post("/api/donations", json=body)
        if r.status_code != 201:
            self._handle_error(r)
        return r.json()

    def list_donations(
        self,
        pet_id: Optional[int] = None,
        donor_id: Optional[int] = None,
        status: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Dict[str, Any]:
        params = {"limit": limit, "offset": offset}
        if pet_id is not None:
            params["pet_id"] = pet_id
        if donor_id is not None:
            params["donor_id"] = donor_id
        if status:
            params["status"] = status
        r = self._client.get("/api/donations", params=params)
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    def release_donation(self, donation_id: int) -> Dict[str, Any]:
        r = self._client.post(f"/api/donations/{donation_id}/escrow/release")
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    def refund_donation(self, donation_id: int) -> Dict[str, Any]:
        r = self._client.post(f"/api/donations/{donation_id}/escrow/refund")
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    # --- BTC simulation (E-14..E-16, gated by ENABLE_SIMULATION) ---
    def btc_deposit(
        self, donor_id: int, pet_id: int, amount_rm: float
    ) -> Dict[str, Any]:
        r = self._client.post(
            "/api/btc/deposit",
            json={"donor_id": donor_id, "pet_id": pet_id, "amount_rm": amount_rm},
        )
        if r.status_code != 201:
            self._handle_error(r)
        return r.json()

    def btc_status(self, tx_hash: str) -> Dict[str, Any]:
        r = self._client.get(f"/api/btc/status/{tx_hash}")
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    def btc_confirm(self, tx_hash: str) -> Dict[str, Any]:
        r = self._client.post(f"/api/btc/confirm/{tx_hash}")
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    def close(self):
        self._client.close()


# Singleton accessor (cached via streamlit session_state)
def get_client() -> "PawFundClient":
    import streamlit as st

    if "api_client" not in st.session_state:
        st.session_state.api_client = PawFundClient()
    return st.session_state.api_client
