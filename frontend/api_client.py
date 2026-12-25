"""PawFund API client — satu-satunya jalur komunikasi frontend ke backend.

Dua mode (otomatis):
  * **HTTP mode** — jika `PAWFUND_API_URL` di-set (secrets/env). Backend berjalan
    sebagai server terpisah (mis. uvicorn lokal atau host lain).
  * **In-process mode** — jika `PAWFUND_API_URL` tidak di-set (default Streamlit
    Community Cloud). App Streamlit memanggil aplikasi FastAPI langsung di dalam
    proses yang sama (tanpa jaringan & tanpa server terpisah) → cukup 1 platform.
"""

import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import httpx
import streamlit as st

# Streamlit menambahkan direktori script (frontend/) ke sys.path, bukan repo root.
# Backend mengimpor paket tingkat-atas (backend/, ml_model/, data/) → pastikan repo
# root ada di sys.path sebelum `import backend.main` (mode in-process).
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

# Timeout (hanya berlaku di mode HTTP).
DEFAULT_TIMEOUT = 60.0

# Base URL dummy untuk mode in-process (tidak ada HTTP nyata).
_INPROCESS_BASE_URL = "http://pawfund.inprocess"

# Hasil resolusi config (api_url, inprocess); di-cache setelah dipakai pertama kali.
_config: Optional[Tuple[Optional[str], bool]] = None

# Sidik jari build in-process terakhir (per proses). Dipakai untuk memutuskan
# apakah modul `backend.*` perlu di-purge & diimpor ulang.
_last_built_fingerprint: Optional[str] = None


def _get_explicit_api_url() -> Optional[str]:
    """URL backend eksplisit: env var → Streamlit secrets → None (mode in-process).

    `st.secrets` hanya dibaca bila file secrets benar-benar ada; mengaksesnya tanpa
    file akan memunculkan pesan error "No secrets found" di UI.
    """
    url = os.environ.get("PAWFUND_API_URL")
    if url:
        return url
    try:
        if not st.secrets.load_if_toml_exists():
            return None
        return st.secrets["PAWFUND_API_URL"]
    except Exception:  # di luar runtime Streamlit / key hilang / file rusak
        return None


def _resolve_config() -> Tuple[Optional[str], bool]:
    """Tentukan (api_url, inprocess) sekali saja, saat benar-benar dibutuhkan.

    Sengaja TIDAK dijalankan ketika modul di-import: halaman memanggil
    `st.set_page_config()` sebagai perintah Streamlit pertama, dan menyentuh
    `st.secrets` sebelum itu akan memicu perintah lebih dulu (mis. pada AppTest).
    """
    global _config
    if _config is None:
        url = _get_explicit_api_url()
        _config = (url, not url)
    return _config


def is_inprocess() -> bool:
    """True bila backend dipanggil di dalam proses (bukan HTTP ke server terpisah)."""
    return _resolve_config()[1]


def api_base_url() -> str:
    """URL dasar backend (mode HTTP) atau base URL dummy (mode in-process)."""
    url, _ = _resolve_config()
    return url or _INPROCESS_BASE_URL


def absolute_url(path: str) -> str:
    """Bentuk URL absolut dari path relatif (mis. /static/uploads/x.jpg)."""
    if not path or path.startswith("http"):
        return path
    return f"{api_base_url().rstrip('/')}{path}"


def _backend_fingerprint() -> str:
    """Sidik jari kode backend dari disk (mtime + ukuran tiap file .py).

    Dipakai untuk mendeteksi deploy baru. Streamlit me-reload modul frontend saat
    file berubah, tetapi modul `backend.*` yang sudah masuk `sys.modules` tidak
    ikut dimuat ulang → rute baru (mis. /api/donors/login) tidak muncul. Dengan
    membandingkan sidik jari, kita bisa memuat ulang kode backend secara paksa.
    """
    import hashlib

    digest = hashlib.sha256()
    backend_dir = _REPO_ROOT / "backend"
    try:
        for path in sorted(backend_dir.rglob("*.py")):
            stat = path.stat()
            digest.update(path.as_posix().encode())
            digest.update(f"{stat.st_mtime_ns}:{stat.st_size}".encode())
    except OSError:
        return "unknown"
    return digest.hexdigest()


@st.cache_resource(show_spinner="Loading ML models & database (one-time)...")
def _build_inprocess_client(fingerprint: str):
    """Buat TestClient ASGI (mode in-process), di-key oleh sidik jari kode backend.

    Ketika `fingerprint` **berubah** dari build sebelumnya (deploy baru), entri cache
    lama tidak dipakai dan fungsi ini berjalan lagi: modul `backend`/`ml_model` lama
    dibuang dari `sys.modules` lalu diimpor ulang dari disk → rute terbaru selalu
    aktif tanpa restart proses. Lifespan FastAPI dijalankan sekali (init_db + seed +
    muat model).

    Pada **build pertama** (belum ada kode lama untuk dimuat ulang) purge dilewati
    sehingga modul `backend.*` yang mungkin sudah diimpor oleh pemanggil lain tetap
    memakai identitas yang sama. Ini penting: mem-purge saat build pertama menciptakan
    instance ganda (mis. dua `backend.config.settings`), sehingga objek yang di-patch
    oleh kode lain (mis. test) berbeda dari yang dipakai app.
    """
    global _last_built_fingerprint

    os.environ["PAWFUND_INPROCESS"] = "1"  # WAJIB di-set sebelum import backend.main

    # Purge HANYA saat reload untuk fingerprint baru, bukan pada build pertama.
    if _last_built_fingerprint is not None and _last_built_fingerprint != fingerprint:
        for name in [
            n
            for n in list(sys.modules)
            if n == "backend"
            or n.startswith("backend.")
            or n == "ml_model"
            or n.startswith("ml_model.")
        ]:
            del sys.modules[name]

    from starlette.testclient import TestClient

    from backend.main import app

    client = TestClient(app)
    client.__enter__()  # jalankan lifespan; tidak di-exit
    _last_built_fingerprint = fingerprint
    return client


def _get_inprocess_client():
    return _build_inprocess_client(_backend_fingerprint())


class APIError(Exception):
    """Wraps backend error response: {error: {code, message, details}}."""

    def __init__(self, status_code: int, code: str, message: str, details: Any = None):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details
        super().__init__(f"[{status_code}] {code}: {message}")


class PawFundClient:
    def __init__(self, base_url: Optional[str] = None, timeout: float = DEFAULT_TIMEOUT):
        self.inprocess = is_inprocess()
        self.base_url = (base_url or api_base_url()).rstrip("/")
        self.timeout = timeout
        if self.inprocess:
            # Panggil aplikasi FastAPI langsung di dalam proses (tanpa HTTP).
            self._client = _get_inprocess_client()
        else:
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

    # --- FX (kurs mata uang untuk donasi multi-currency) ---
    def get_fx_rates(self) -> Dict[str, Any]:
        """Kurs terkini: `currencies[CODE]` = MYR per 1 unit mata uang tersebut."""
        r = self._client.get("/api/fx/rates")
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
        password: Optional[str] = None,
        preferred_species: Optional[str] = None,
        preferred_cause: Optional[str] = None,
    ) -> Dict[str, Any]:
        body = {"name": name, "email": email}
        if password:
            body["password"] = password
        if preferred_species:
            body["preferred_species"] = preferred_species
        if preferred_cause:
            body["preferred_cause"] = preferred_cause
        r = self._client.post("/api/donors", json=body)
        if r.status_code != 201:
            self._handle_error(r)
        return r.json()

    def login_donor(self, email: str, password: str) -> Dict[str, Any]:
        r = self._client.post(
            "/api/donors/login", json={"email": email, "password": password}
        )
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    def reset_donor_password(self, email: str, new_password: str) -> Dict[str, Any]:
        r = self._client.post(
            "/api/donors/reset-password",
            json={"email": email, "new_password": new_password},
        )
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    def get_donor(self, donor_id: int) -> Dict[str, Any]:
        r = self._client.get(f"/api/donors/{donor_id}")
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    def get_leaderboard(self, limit: int = 10) -> Dict[str, Any]:
        """Papan peringkat donatur berdasarkan poin gamifikasi."""
        r = self._client.get("/api/donors/leaderboard", params={"limit": limit})
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    # --- Community engagement (aksi terverifikasi → dana sponsor) ---
    def record_engagement(
        self, donor_id: int, action_type: str, pet_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """Rekam aksi komunitas terverifikasi; hasil credited/rejected."""
        body: Dict[str, Any] = {"donor_id": donor_id, "action_type": action_type}
        if pet_id is not None:
            body["pet_id"] = pet_id
        r = self._client.post("/api/engagement/actions", json=body)
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    def get_engagement_summary(self, donor_id: int) -> Dict[str, Any]:
        """Ringkasan engagement donatur + sisa pool dana sponsor."""
        r = self._client.get(
            "/api/engagement/summary", params={"donor_id": donor_id}
        )
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    # --- AI Profile/Poster Writer (fitur premium mikro) ---
    @staticmethod
    def _writer_form(
        *,
        pet_id: Optional[int] = None,
        name: Optional[str] = None,
        species: Optional[str] = None,
        breed: Optional[str] = None,
        age_months: Optional[int] = None,
        gender: Optional[str] = None,
        location: Optional[str] = None,
        shelter_name: Optional[str] = None,
        medical_condition: Optional[str] = None,
        days_in_shelter: Optional[int] = None,
        story: Optional[str] = None,
        tone: Optional[str] = None,
        donor_id: Optional[int] = None,
    ) -> Dict[str, str]:
        values: Dict[str, Any] = {
            "pet_id": pet_id,
            "donor_id": donor_id,
            "name": name,
            "species": species,
            "breed": breed,
            "age_months": age_months,
            "gender": gender,
            "location": location,
            "shelter_name": shelter_name,
            "medical_condition": medical_condition,
            "days_in_shelter": days_in_shelter,
            "story": story,
            "tone": tone,
        }
        return {
            key: str(value)
            for key, value in values.items()
            if value is not None and value != ""
        }

    def writer_preview(self, photo_bytes: Optional[bytes] = None, **fields) -> Dict[str, Any]:
        """Preview GRATIS (headline + cuplikan) dari hewan katalog atau input bebas."""
        data = self._writer_form(**fields)
        files = (
            {"photo": ("pet.jpg", photo_bytes, "image/jpeg")} if photo_bytes else None
        )
        r = self._client.post("/api/writer/preview", data=data, files=files)
        if r.status_code != 200:
            self._handle_error(r)
        return r.json()

    def writer_generate(
        self, donor_id: int, photo_bytes: Optional[bytes] = None, **fields
    ) -> Dict[str, Any]:
        """Unlock PREMIUM (micro-payment simulasi) → copy penuh + poster PNG."""
        data = self._writer_form(donor_id=donor_id, **fields)
        files = (
            {"photo": ("pet.jpg", photo_bytes, "image/jpeg")} if photo_bytes else None
        )
        r = self._client.post("/api/writer/generate", data=data, files=files)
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
        currency: str = "MYR",
        note: Optional[str] = None,
    ) -> Dict[str, Any]:
        body = {
            "pet_id": pet_id,
            "donor_id": donor_id,
            "amount": amount,
            "payment_method": payment_method,
            "currency": currency,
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
        self, donor_id: int, pet_id: int, amount_rm: float, currency: str = "MYR"
    ) -> Dict[str, Any]:
        r = self._client.post(
            "/api/btc/deposit",
            json={
                "donor_id": donor_id,
                "pet_id": pet_id,
                "amount_rm": amount_rm,
                "currency": currency,
            },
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

    # Buat ulang client bila: (a) kelasnya berubah (modul di-reload), atau
    # (b) kode backend di disk berubah (deploy baru) → memaksa memuat ulang backend.
    fingerprint = _backend_fingerprint() if is_inprocess() else None
    client = st.session_state.get("api_client")
    if (
        not isinstance(client, PawFundClient)
        or st.session_state.get("api_client_fingerprint") != fingerprint
    ):
        client = PawFundClient()
        st.session_state.api_client = client
        st.session_state.api_client_fingerprint = fingerprint
    return client
