# PawFund — Kaggle Writeup

**PetFinder.my — AI Fur Good** · *Micro-Donation Matching Engine* · ≤1,500 words

---

## The problem

PetFinder.my's earlier competitions helped shelters **polish pet profiles** so animals got
adopted faster. PawFund tackles the other side of rescue: **funding animal care online**.
A standalone "Donate" button rarely inspires action, and small rescues cannot afford recurring
GPU or LLM-API bills. PawFund pairs every funding request with **why this animal, and why
now**, using machine learning that runs locally at near-zero cost.

## What PawFund does

PawFund is a working digital fundraising system with two audiences:

- **Shelters** upload a photo + story + metadata. The system predicts three signals —
  `urgency_score`, `emotional_appeal`, and `confidence` — and publishes the pet to a catalog
  with a clear urgency label (Low/Medium/High/Critical).
- **Donors** register with preferences (species, cause), receive **personalized recommendations**
  ranked by a transparent `match_score`, and give **micro-donations of RM1–RM5** recorded in a
  transparent SQLite ledger with an escrow simulation.

A shelter dashboard tracks `raised_amount / target_amount` and escrow status per pet. Every
payment surface is clearly labelled **"SIMULATION — not real money"** in the UI.

## How the ML works (and why it is not bolted on)

Scoring is a **hybrid of two lightweight models and a rule layer**, all inferred on CPU:

| Signal | Model | Output |
|--------|-------|--------|
| Vision | MobileNetV3-**small** (ImageNet backbone, **multi-head**) | head-1 binary classifier `[healthy, at_risk]`; head-2 regressor `visual_appeal` |
| Text | TF-IDF + Logistic Regression | urgency `[low, medium, high]` + tone `[positive, negative]` |
| Metadata | rule-based | `meta_urgency` from age / condition / days in shelter |

The scores are fused and **the ML directly drives the product**: `urgency_score` and
`emotional_appeal` feed the donor `match_score`, which orders the recommendations and the
catalog. The model is not an analytics overlay — remove it and the matching surface collapses.

```
urgency_score    = clip(0.35*visual + 0.40*text + 0.25*meta, 0, 1) * 100
emotional_appeal = clip(0.55*visual_appeal + 0.45*text_polarity, 0, 1) * 100
confidence       = mean(p_max_vision, p_max_text) * availability_factor
match_score      = 0.35*species + 0.25*cause + 0.25*urgency/100 + 0.15*appeal/100
```

## How we validated the model

The full pipeline is reproduced end-to-end in the public Kaggle Notebook
(`notebooks/pawfund_kaggle.ipynb`) using the **two permitted starter datasets** (Adoption
Prediction and Pawpularity). We use the same **seed 42** and stratified splits as the app:

| Task | Dataset (subset) | Split | Metric | Baseline (majority/mean) |
|------|------------------|-------|--------|--------------------------|
| Vision head-1 `[healthy, at_risk]` | Adoption 2,447/525/525 | 70/15/15 stratified | **macro-F1** | ~0.46 (majority "healthy") |
| Vision head-2 `visual_appeal` | Pawpularity 1,400/300/300 | 70/15/15 per bin | **RMSE / MAE** | predict mean (~0.28 RMSE) |
| Text urgency `[low, medium, high]` | text_samples 1,600/401 | 80/20 stratified | **macro-F1** | ~0.33 (one class) |
| Text tone `[positive, negative]` | text_samples 1,600/401 | 80/20 stratified | **macro-F1** | minority-class F1 |

We report **every model metric next to its baseline**, and the notebook states the metrics are
**on the training subset**, not an estimate of full-dataset performance. The notebook also
demonstrates the fusion formulas on a real held-out sample so judges can trace input → score.

## Who pays, and how money reaches shelters

**Who pays:** donors. The price is deliberately small — **RM1–RM5 per micro-donation** — to
lower the barrier and raise frequency.

**How money reaches shelters (production design):** donations flow into PetFinder.my's
**trust account**, which holds funds until a case is verified / a target is met, then allocates
**95% to the shelter** and retains a **5% platform fee** for operations. PetFinder.my is the
platform and fee collector, **not the final beneficiary**.

**In PawFund (simulation):** the same flow is modelled by a ledger with an escrow state machine
`pending → confirmed → held → released` (plus `refunded`/`failed`). The shelter presses
"release" to move held funds to `released`, which is what increments `raised_amount`. `released`
means the funds are **logically unlocked** — it is **not** a real bank transfer.

## What is simulated (vs real)

| Component | Status |
|-----------|--------|
| Payment gateway (`wallet`) | ✅ simulated |
| Bitcoin deposit (`btc_sim`, dummy `sim_...` hashes/addresses) | ✅ simulated |
| Escrow `held → released` | ✅ simulated (state machine only) |
| Platform fee 5% | ✅ simulated (display calculation, `net = 0.95 * amount`) |
| ML scoring (local model) | ❌ real |
| Ledger (SQLite) | ❌ real |

The payment hook that exists is a **`payment_method`** enum (`wallet` | `btc_sim`), both of
which write to the ledger without moving real money. **No card details are ever collected.**

## Cost per 1,000 active users (vs expected funds raised)

PawFund is engineered for **near-zero operating cost**:

| Component | Monthly cost per 1,000 active users |
|-----------|-------------------------------------|
| Hosting (Streamlit Community Cloud, Free) | **$0** |
| Inference (MobileNetV3-small + TF-IDF/LogReg, local CPU) | **$0** |
| Third-party APIs | **$0** (all local; no paid vision/LLM API) |
| Database (SQLite) | **$0** |
| **Total** | **$0** |

Measured footprint: **~403 MB RAM steady-state (~416 MB peak after one inference)** against a
~1 GB free tier, with `GET /api/pets` at **p50 5.87 ms** and `/api/recommendations` at
**p50 12.37 ms**. At ~40,000 requests/month (≈1,000 MAU), the free tier is not approached.

**Relative to funds raised:** because infrastructure cost is **$0**, the platform fee is the
only deduction, so donor money reaches shelters essentially undiminished by hosting or
inference. That is the core viability claim: *the model is cheap enough to be free to run*.

## Safeguards against bots and abuse

- **Rate limiting** (10 req/min/IP) on the scoring, donation, and BTC endpoints → HTTP 429.
- **Input validation**: MIME whitelist + **magic-byte** checks, 5 MB cap, story length, amount range.
- **Fraud heuristics**: velocity flagging (>5 donations/hour) and temporary IP blocks.
- **Idempotency**: `tx_hash` is UNIQUE to prevent double-submits.
- **PII masking** in structured access logs.

## Limitations (stated, not hidden)

1. **The critical class is tiny.** Only **34 samples (0.23%)** are `Health=3`, so a 3-class
   classifier is not reliable. We train a **binary** `[healthy, at_risk]` head and derive the
   "Critical" label from a **keyword heuristic** — documented as a heuristic, not medical truth.
2. **Metrics are on subsets** (≈3.5k + 2k vision, ≈2k text), not the full 14,993 + 9,912.
   Production performance on the full dataset is **not measured**.
3. **Pawpularity is skewed low** (mean ≈38), which biases the appeal regressor; we mitigate with
   per-bin stratified sampling.
4. **The datasets are from 2019/2021** and do not reflect PetFinder.my's current listings.
5. **Conversion is assumed, not measured.** The money flow and pricing are a design model; the
   prototype raises **RM 0** of real funds.
6. **Free-tier caveats:** the app sleeps after ~12 h idle (30–60 s cold start) and its
   filesystem is ephemeral (uploads/DB reset on restart — expected for a demo).

## Links

- **Live system:** https://petfinder-fundraiser-8tybuumjsjhwnj6tneump5.streamlit.app/ (catalog: `/Catalog`)
- **GitHub repository:** https://github.com/ginacameuh21/petfinder-fundraiser
- **Kaggle Notebook:** `notebooks/pawfund_kaggle.ipynb` (public, runs end-to-end)
- **Demo video (≤3 min):** https://youtu.be/VIDEO_ID *(placeholder — replace)*

*Code is MIT-licensed; documentation is CC BY 4.0. The starter datasets remain under their
original PetFinder.my / Kaggle terms (non-commercial / competition / academic). No live
PetFinder.my pages are scraped or queried.*
