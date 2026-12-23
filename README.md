# 🐾 PawFund — Micro-Donation Matching Engine

**AI-powered digital fundraising for animal shelters.**
Built for the Kaggle hackathon **PetFinder.my — AI Fur Good** (15 Dec 2026 → 28 Feb 2027).

PawFund turns everyday pet-lover moments into steady funding for rescue animals. Shelters
upload a photo + story; an on-device ML model scores each pet's **urgency** and **emotional
appeal**; donors get **personalized matching** and give **micro-donations (RM1–RM5)** tracked
in a transparent ledger with an escrow simulation.

> ⚠️ **No real money moves.** Every payment in this project is simulated and clearly labelled
> in the UI. This is a hackathon prototype, not a live payment system.

---

## Why it exists

PetFinder.my's earlier competitions helped shelters *polish pet profiles* so animals got
adopted faster. PawFund tackles the other side of rescue: **funding animal care online**.
The core insight is that a standalone "Donate" button rarely inspires action — so PawFund
pairs each request with **why this animal, and why now**, computed by a model that runs
locally at near-zero cost.

---

## Features

| Area | What it does |
|------|--------------|
| **AI scoring** | Upload a photo + story → `urgency_score`, `emotional_appeal`, `confidence` (all local, CPU-only) |
| **Catalog** | Browse pets with filters (species, location, score range) and sorting |
| **Personalized matching** | Donors get ranked recommendations by a transparent `match_score` |
| **Micro-donation** | RM1–RM5 donations recorded in a SQLite ledger |
| **Escrow simulation** | `pending → confirmed → held → released` state machine (includes `refunded`/`failed`) |
| **Shelter dashboard** | Track `raised_amount / target_amount` and escrow status per pet |
| **Bitcoin (dummy)** | Simulated BTC deposits (`sim_...` tx hashes, dummy addresses) |
| **Safeguards** | Rate limiting, input validation, fraud heuristics, idempotency |

---

## How the AI works

Two lightweight models, trained locally, infer on CPU — **no paid API at runtime**.

| Signal | Model | Output |
|--------|-------|--------|
| Vision | MobileNetV3-**small** (ImageNet backbone, **multi-head**) | head-1 binary classifier `[healthy, at_risk]`; head-2 regressor `visual_appeal` |
| Text | TF-IDF + Logistic Regression | urgency `[low, medium, high]` + tone `[positive, negative]` |
| Metadata | Rule-based | `meta_urgency` from age / medical condition / days in shelter |

Scores are fused as:

```
urgency_score    = clip(0.35*visual + 0.40*text + 0.25*meta, 0, 1) * 100
emotional_appeal = clip(0.55*visual_appeal + 0.45*text_polarity, 0, 1) * 100
confidence       = mean(p_max_vision, p_max_text) * availability_factor
match_score      = 0.35*species + 0.25*cause + 0.25*urgency + 0.15*appeal   (recommendations)
```

Full formulas: [`docs/spec.md`](docs/spec.md) §5. Data strategy & validation:
[`docs/architecture.md`](docs/architecture.md) §4.

**Honest limits:** the vision models are trained on a *subset* of the two permitted starter
datasets (`Adoption Prediction` + `Pawpularity`). The `Health=3` (critical) class has only
34 samples, so a **binary** `[healthy, at_risk]` classifier is used and the "Critical" label
is derived by a **keyword heuristic**, not a medical ground truth. Reported metrics are
**on the training subset**, not the full dataset. See
[`docs/architecture.md`](docs/architecture.md) §4.3–§4.4.

---

## Architecture

```
┌────────────────────────┐        in-process        ┌──────────────────────────────┐
│  Streamlit (frontend/) │ ───────────────────────► │  FastAPI (backend/)          │
│  - Shelter pages       │ ◄─────────────────────── │  - Routers (pets, donors,    │
│  - Donor pages         │   (HTTP optional)        │    donations, recommend, btc)│
└────────────────────────┘                          │  - Services (scoring, ledger)│
                                                    └───────┬───────────────┬──────┘
                                                            │               │
                                             ┌──────────────▼──┐   ┌────────▼─────────┐
                                             │ ml_model/       │   │ SQLite (data/)   │
                                             │ MobileNetV3 +   │   │ pawfund.db       │
                                             │ TF-IDF/LogReg   │   └──────────────────┘
                                             └─────────────────┘
```

**Deployment (Plan C — one app):** the FastAPI backend runs **in-process** inside the
Streamlit app (`st.testclient`-style). Streamlit Community Cloud runs `frontend/app.py`
directly. An optional HTTP mode is supported by setting `PAWFUND_API_URL`.

Details: [`docs/architecture.md`](docs/architecture.md) · Deploy: [`docs/deploy.md`](docs/deploy.md).

---

## Repository layout

```
petfinder-fundraiser/
├── backend/        # FastAPI: routers, services (scoring, ledger, escrow, btc_sim), db, schemas
├── frontend/       # Streamlit: app.py + pages/ (upload, catalog, recommendations, donate, dashboard)
├── ml_model/       # Training & inference (vision/ + text/)
├── models/         # Compiled artifacts (*.pth / *.pkl) — 4 runtime files (~11 MB)
├── data/           # Dataset pipeline (make_splits.py, select_subsets.py) + pawfund.db
├── notebooks/      # pawfund_kaggle.ipynb — end-to-end reproducible pipeline
├── scripts/        # benchmark.py, rate_limit_loop.py, api_flow.py (evidence generators)
├── tests/          # Unit & integration tests (97 passed, 1 skipped)
└── docs/           # spec, architecture, deploy, cost, writeup, handoff
```

---

## Quick start (local)

```powershell
# From repo root. Python 3.11/3.12 with a venv.
python -m pip install -r requirements.txt

# One app, backend in-process (simulates Streamlit Cloud):
python -m streamlit run frontend/app.py
# Open http://localhost:8501
```

Optional HTTP mode (separate backend):

```powershell
# Terminal 1
uvicorn backend.main:app --port 8000
# Terminal 2
$env:PAWFUND_API_URL = "http://localhost:8000"
python -m streamlit run frontend/app.py
```

Run tests:

```powershell
python -m pytest -q          # expected: 97 passed, 1 skipped
```

> **Windows note:** if `streamlit.exe` is blocked by Application Control, always use
> `python -m streamlit run ...`.

---

## Money flow (simulated)

```
Donor ──► Payment hook ──► Ledger (SQLite) ──► Escrow "released" ──► raised_amount
          (wallet / btc_sim — simulated)        (logical transition, no real transfer)
```

- **Who pays:** donors (RM1–RM5 micro-donations).
- **How money reaches shelters:** in production, PetFinder.my's trust account would allocate
  95% to shelters (5% platform fee); **in this prototype, all of it is simulated** — the
  ledger and escrow are real code, the transfers are not.
- **Simulated vs real:** payment gateway ✅ simulated · BTC ✅ simulated · escrow ✅ simulated ·
  scoring ✅ real (local model) · ledger ✅ real (SQLite).

Full breakdown: [`docs/spec.md`](docs/spec.md) §6 · Cost model: [`docs/cost.md`](docs/cost.md).

---

## Competition deliverables

| Deliverable | Status |
|-------------|--------|
| Live working system | https://petfinder-fundraiser-8tybuumjsjhwnj6tneump5.streamlit.app/ (Streamlit Community Cloud) |
| Reproducible Kaggle notebook | [`notebooks/pawfund_kaggle.ipynb`](notebooks/pawfund_kaggle.ipynb) |
| Project writeup (≤1,500 words) | [`docs/writeup.md`](docs/writeup.md) |
| Demo video (≤3 min) | Script: [`docs/demo_video_script.md`](docs/demo_video_script.md) |

---

## License

- **Code:** MIT — see [`LICENSE`](LICENSE).
- **Documentation:** CC BY 4.0 (see [`docs/`](docs/)).
- **Data:** the two starter datasets (PetFinder.my Adoption Prediction, Pawpularity) remain
  under their original PetFinder.my / Kaggle terms, for non-commercial / competition / academic
  use. **No live PetFinder.my pages are scraped or queried.** Only derived features and model
  artifacts are distributed here.
