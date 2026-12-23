# PawFund — Demo Video Script (≤ 3 minutes)

> Target: **2:30–2:50**. Screen-recorded walkthrough of the live app, with voice-over.
> Record from the **public live URL** (not localhost) so judges see the real system.
> Resolution 1080p. Keep the cursor visible and move deliberately.

**Before recording**
- Open the live app and let it fully load (avoid the cold-start wait on camera).
- Prepare one fresh pet photo + a 20+ word story that you will type **live** (judges value fresh input).
- Have a browser tab ready with the `docs/` folder (or GitHub) for the ~10 s code/limits glance.

---

## 0:00–0:15 · Hook + what it is

**On screen:** PawFund home page, catalog visible in the background.

**VO:** "This is PawFund — a micro-donation matching engine for PetFinder.my's AI Fur Good
hackathon. Shelters upload a pet, an on-device model scores how urgent and how appealing it is,
and donors get matched to the animals they'll actually help. Everything runs on CPU, with
**zero paid APIs**."

---

## 0:15–0:50 · Shelter flow — upload → live AI scoring

**On screen:** *Upload Pet* page. Fill name/species, type the story, attach the photo, submit.

**VO:** "First, a shelter uploads a new pet with a story." *(submit)*
"Behind this, FastAPI runs in-process: a MobileNetV3-small vision head and a TF-IDF text model
score the pet, and a rule layer folds in age and days in shelter."

**On screen:** result card with `urgency_score`, `emotional_appeal`, `confidence`, urgency label.

**VO:** "Here are the scores — urgency, emotional appeal, and the model's confidence, all computed
locally. If a story or photo is too thin, confidence drops and the UI flags it as *indicative*."

---

## 0:50–1:25 · Donor flow — recommendations → donate → escrow

**On screen:** *Recommendations* page for a donor. Point at `match_score` and the reason text.

**VO:** "Donors register with preferences. The `match_score` - preference match, urgency, and
emotional appeal — orders these recommendations, so the most fitting and most urgent animals come
first."

**On screen:** *Donate* page → choose RM2 → submit → confirmation shows **status = held**.

**VO:** "A donor gives a micro-donation — RM1 to RM5. Notice the status is **held**: that's the
escrow simulation at work. And this banner tells the truth — this is **simulated, not real money**."

---

## 1:25–1:50 · Shelter dashboard — escrow release

**On screen:** *Dashboard* → find the pet → press **Release** → status becomes `released`, and
`raised_amount` increases.

**VO:** "Back on the shelter dashboard, the shelter reviews and **releases** the held funds.
`held` becomes `released`, and the pet's raised amount updates. The ledger is real SQLite —
only the money is simulated."

---

## 1:50–2:10 · Trust & safeguards

**On screen:** trigger a rate limit (or show the error shape), then the safeguards doc briefly.

**VO:** "It's built to resist abuse: rate limiting on scoring and donation endpoints, magic-byte
file validation, fraud heuristics, and unique transaction hashes for idempotency — so a bot can't
spam donations or double-submit."

---

## 2:10–2:35 · The ML & honest validation

**On screen:** the Kaggle Notebook — evaluation cells (metrics **next to baselines**), and the
limitations markdown.

**VO:** "In the public notebook we validate everything end-to-end on the two permitted starter
datasets, reporting each model metric **next to its baseline**. And we're upfront about limits:
the critical class has only 34 examples, so we use a **binary** health classifier and a keyword
heuristic for the critical label — metrics are **on the subset**, not the full dataset."

---

## 2:35–2:50 · Cost + close

**On screen:** `docs/cost.md` summary table (total **$0**).

**VO:** "And it costs nothing to run: hosting, inference, and APIs total **zero dollars per
thousand active users** — so donor money reaches shelters almost undiminished. That's PawFund:
cheap enough to be free, honest about what's simulated, and powered by real ML. Thanks for
watching."

---

## Shot list (quick reference)

| Time | Screen | Key action |
|------|--------|-----------|
| 0:00 | Home | state hook |
| 0:15 | Upload Pet | type story, submit, show scores |
| 0:50 | Recommendations | highlight `match_score` |
| 1:05 | Donate | RM2 → submit → `held` + sim banner |
| 1:25 | Dashboard | **Release** → `released` + raised ↑ |
| 1:50 | Error/docs | show 429 / safeguards |
| 2:10 | Kaggle notebook | metrics + baselines + limitations |
| 2:35 | cost.md | total $0 |
| 2:50 | End card | live URL + GitHub + notebook |

## Checklist before upload

- [ ] Total length **≤ 3:00** (hard limit).
- [ ] Recorded from the **public** URL; fresh pet typed on camera.
- [ ] Audio clear; voice-over matches the on-screen action.
- [ ] No secrets, tokens, or real personal data visible.
- [ ] Upload to YouTube (public or unlisted-with-link) and put the link in the Writeup.
