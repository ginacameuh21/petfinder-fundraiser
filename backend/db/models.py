"""Model SQLAlchemy 2.x untuk PawFund.

Sumber kebenaran skema: `docs/architecture.md` §2.
Catatan §2.4: kolom skor REAL (`urgency_score`, `emotional_appeal`, `confidence`)
SENGAJA tanpa CHECK agar insert tidak gagal saat kalibrasi — validasi rentang
dilakukan di Pydantic/service layer.
"""

from __future__ import annotations

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    REAL,
    Text,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base declarative untuk seluruh model."""


def _now_default():
    """DEFAULT (datetime('now')) — ISO-8601 UTC, sesuai §2."""
    return text("(datetime('now'))")


class Pet(Base):
    __tablename__ = "pets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    species: Mapped[str] = mapped_column(Text, nullable=False)
    breed: Mapped[str | None] = mapped_column(Text, nullable=True)
    age_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gender: Mapped[str] = mapped_column(
        Text, nullable=False, default="unknown", server_default="unknown"
    )
    location: Mapped[str | None] = mapped_column(Text, nullable=True)
    story: Mapped[str] = mapped_column(Text, nullable=False)
    photo_path: Mapped[str] = mapped_column(Text, nullable=False)
    shelter_name: Mapped[str] = mapped_column(Text, nullable=False)
    shelter_contact: Mapped[str | None] = mapped_column(Text, nullable=True)
    medical_condition: Mapped[str] = mapped_column(
        Text, nullable=False, default="healthy", server_default="healthy"
    )
    days_in_shelter: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    target_amount: Mapped[float] = mapped_column(
        REAL, nullable=False, default=0.0, server_default="0"
    )
    raised_amount: Mapped[float] = mapped_column(
        REAL, nullable=False, default=0.0, server_default="0"
    )
    urgency_score: Mapped[float | None] = mapped_column(REAL, nullable=True)
    emotional_appeal: Mapped[float | None] = mapped_column(REAL, nullable=True)
    confidence: Mapped[float | None] = mapped_column(REAL, nullable=True)
    score_version: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="available", server_default="available"
    )
    created_at: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=_now_default()
    )
    updated_at: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        CheckConstraint("species IN ('dog','cat','other')", name="ck_pets_species"),
        CheckConstraint("gender IN ('male','female','unknown')", name="ck_pets_gender"),
        CheckConstraint(
            "medical_condition IN ('healthy','injured','critical')",
            name="ck_pets_medical_condition",
        ),
        CheckConstraint(
            "status IN ('available','funded','closed')", name="ck_pets_status"
        ),
        CheckConstraint("age_months IS NULL OR age_months >= 0", name="ck_pets_age_months"),
        CheckConstraint("days_in_shelter >= 0", name="ck_pets_days_in_shelter"),
        CheckConstraint("target_amount >= 0", name="ck_pets_target_amount"),
        CheckConstraint("raised_amount >= 0", name="ck_pets_raised_amount"),
        CheckConstraint(
            "length(story) BETWEEN 20 AND 2000", name="ck_pets_story_length"
        ),
        Index("idx_pets_status", "status"),
        Index("idx_pets_species", "species"),
        {"sqlite_autoincrement": True},
    )


# Index dengan urutan DESC (didokumentasikan sebagai idx_pets_urgency).
Index("idx_pets_urgency", Pet.__table__.c.urgency_score.desc())


class Donor(Base):
    __tablename__ = "donors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(Text, nullable=False)
    # Hash PBKDF2 password (lihat backend/services/security.py). NULL untuk donor
    # lama/seed yang belum pernah menetapkan password.
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    wallet_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    preferred_species: Mapped[str | None] = mapped_column(Text, nullable=True)
    preferred_cause: Mapped[str | None] = mapped_column(Text, nullable=True)
    total_donated: Mapped[float] = mapped_column(
        REAL, nullable=False, default=0.0, server_default="0"
    )
    created_at: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=_now_default()
    )

    __table_args__ = (
        CheckConstraint(
            "preferred_species IS NULL OR preferred_species IN ('dog','cat','other','any')",
            name="ck_donors_preferred_species",
        ),
        CheckConstraint(
            "preferred_cause IS NULL OR preferred_cause IN ('medical','emergency','general')",
            name="ck_donors_preferred_cause",
        ),
        CheckConstraint("total_donated >= 0", name="ck_donors_total_donated"),
        Index("idx_donors_email", "email", unique=True),
        {"sqlite_autoincrement": True},
    )


class Donation(Base):
    __tablename__ = "donations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pet_id: Mapped[int] = mapped_column(
        ForeignKey("pets.id", ondelete="RESTRICT"), nullable=False
    )
    donor_id: Mapped[int] = mapped_column(
        ForeignKey("donors.id", ondelete="RESTRICT"), nullable=False
    )
    amount: Mapped[float] = mapped_column(REAL, nullable=False)
    currency: Mapped[str] = mapped_column(
        Text, nullable=False, default="MYR", server_default="MYR"
    )
    # Donasi multi-mata-uang: `amount`/`currency` selalu basis MYR (agar ledger &
    # progress tetap konsisten). Nominal asli yang diisi donatur + kurs yang
    # berlaku SAAT donasi dibuat disimpan di kolom berikut (NULL untuk MYR).
    original_currency: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_amount: Mapped[float | None] = mapped_column(REAL, nullable=True)
    fx_rate: Mapped[float | None] = mapped_column(REAL, nullable=True)
    payment_method: Mapped[str] = mapped_column(
        Text, nullable=False, default="wallet", server_default="wallet"
    )
    btc_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    tx_hash: Mapped[str | None] = mapped_column(Text, nullable=True, unique=True)
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="pending", server_default="pending"
    )
    is_simulated: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=_now_default()
    )
    updated_at: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_donations_amount"),
        CheckConstraint("currency IN ('MYR','BTC_SIM')", name="ck_donations_currency"),
        CheckConstraint(
            "payment_method IN ('wallet','btc_sim')", name="ck_donations_payment_method"
        ),
        CheckConstraint(
            "status IN ('pending','confirmed','held','released','refunded','failed')",
            name="ck_donations_status",
        ),
        CheckConstraint("is_simulated IN (0,1)", name="ck_donations_is_simulated"),
        Index("idx_donations_pet", "pet_id"),
        Index("idx_donations_donor", "donor_id"),
        Index("idx_donations_status", "status"),
        {"sqlite_autoincrement": True},
    )


class EngagementEvent(Base):
    """Aksi komunitas terverifikasi donatur → dana sponsor + poin.

    Setiap baris adalah SATU percobaan aksi (baik `credited` maupun `rejected`)
    agar filter anti-abuse dapat diaudit. Hanya baris `credited` yang menambah
    dana sponsor dan poin. `contribution_myr` adalah dana sponsor (simulasi) yang
    dibukukan ke `pets.raised_amount` bila aksi terkait hewan.
    """

    __tablename__ = "engagement_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    donor_id: Mapped[int] = mapped_column(
        ForeignKey("donors.id", ondelete="RESTRICT"), nullable=False
    )
    pet_id: Mapped[int | None] = mapped_column(
        ForeignKey("pets.id", ondelete="RESTRICT"), nullable=True
    )
    action_type: Mapped[str] = mapped_column(Text, nullable=False)
    contribution_myr: Mapped[float] = mapped_column(
        REAL, nullable=False, default=0.0, server_default="0"
    )
    points: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="credited", server_default="credited"
    )
    reject_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Bukti anti-abuse: hash IP klien (bukan IP mentah) untuk cap per-klien.
    client_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=_now_default()
    )

    __table_args__ = (
        CheckConstraint(
            "action_type IN ('share_pet','complete_profile','recurring_donation')",
            name="ck_engagement_action_type",
        ),
        CheckConstraint(
            "status IN ('credited','rejected')", name="ck_engagement_status"
        ),
        CheckConstraint(
            "contribution_myr >= 0", name="ck_engagement_contribution"
        ),
        CheckConstraint("points >= 0", name="ck_engagement_points"),
        Index("idx_engagement_donor", "donor_id"),
        Index("idx_engagement_created", "created_at"),
        {"sqlite_autoincrement": True},
    )


class WriterUnlock(Base):
    """Unlock fitur premium "AI Profile/Poster Writer" (micro-payment SIMULASI).

    Satu baris = satu pembelian tier `poster` oleh donatur untuk SATU konten
    (hewan katalog `pet:<id>` atau komposisi bebas `self:<hash>`). Kolom
    `content_key` + index unik (donor_id, content_key) menjamin IDEMPOTENSI —
    donatur yang sama tidak dikenai biaya dua kali untuk konten yang sama.
    `amount_myr` adalah nominal SIMULASI; tidak ada uang nyata yang berpindah.
    """

    __tablename__ = "writer_unlocks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    donor_id: Mapped[int] = mapped_column(
        ForeignKey("donors.id", ondelete="RESTRICT"), nullable=False
    )
    pet_id: Mapped[int | None] = mapped_column(
        ForeignKey("pets.id", ondelete="RESTRICT"), nullable=True
    )
    content_key: Mapped[str] = mapped_column(Text, nullable=False)
    tier: Mapped[str] = mapped_column(
        Text, nullable=False, default="poster", server_default="poster"
    )
    amount_myr: Mapped[float] = mapped_column(
        REAL, nullable=False, default=0.0, server_default="0"
    )
    status: Mapped[str] = mapped_column(
        Text, nullable=False, default="paid", server_default="paid"
    )
    poster_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=_now_default()
    )

    __table_args__ = (
        CheckConstraint("amount_myr >= 0", name="ck_writer_unlock_amount"),
        CheckConstraint(
            "status IN ('paid','refunded')", name="ck_writer_unlock_status"
        ),
        CheckConstraint("tier IN ('poster')", name="ck_writer_unlock_tier"),
        Index(
            "idx_writer_unlock_donor_key",
            "donor_id",
            "content_key",
            unique=True,
        ),
        {"sqlite_autoincrement": True},
    )
