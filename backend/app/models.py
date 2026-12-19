import enum
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON, Boolean, CheckConstraint, Date, DateTime, Enum, Float, ForeignKey, Index, Integer, String, Text,
    UniqueConstraint, Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _enum(e: type[enum.Enum]) -> Enum:
    return Enum(e, native_enum=False, length=24, values_callable=lambda x: [m.value for m in x])


class Role(str, enum.Enum):
    tourist = "tourist"
    guide = "guide"
    manager = "manager"
    admin = "admin"


class Difficulty(str, enum.Enum):
    easy = "easy"
    moderate = "moderate"
    hard = "hard"


class TourStatus(str, enum.Enum):
    draft = "draft"
    published = "published"
    closed = "closed"  # M-04: route closed (e.g. snow), excluded from catalog/recommendations


class DepartureStatus(str, enum.Enum):
    open = "open"
    cancelled = "cancelled"


class BookingStatus(str, enum.Enum):
    pending_payment = "pending_payment"
    confirmed = "confirmed"
    expired = "expired"


class PaymentStatus(str, enum.Enum):
    succeeded = "succeeded"
    failed = "failed"


class ReviewStatus(str, enum.Enum):
    published = "published"
    hidden = "hidden"


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(20))
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(_enum(Role), default=Role.tourist)
    personalization_consent: Mapped[bool] = mapped_column(Boolean, default=False)  # T-07
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Guide(Base):
    __tablename__ = "guides"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    bio: Mapped[str] = mapped_column(Text, default="")
    experience_years: Mapped[int | None] = mapped_column(Integer)
    photo_url: Mapped[str | None] = mapped_column(String(500))


class Tour(Base):
    __tablename__ = "tours"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    region: Mapped[str] = mapped_column(String(80), index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    difficulty: Mapped[Difficulty] = mapped_column(_enum(Difficulty), index=True)
    duration_days: Mapped[int] = mapped_column(Integer)
    distance_km: Mapped[int | None] = mapped_column(Integer)
    elevation_gain_m: Mapped[int | None] = mapped_column(Integer)
    max_altitude_m: Mapped[int | None] = mapped_column(Integer)
    program: Mapped[list] = mapped_column(JSON, default=list)  # [{day,title,description}]
    required_documents: Mapped[str] = mapped_column(Text, default="")  # T-09
    included: Mapped[list] = mapped_column(JSON, default=list)
    checklist: Mapped[list] = mapped_column(JSON, default=list)
    photo_urls: Mapped[list] = mapped_column(JSON, default=list)
    tags: Mapped[list] = mapped_column(JSON, default=list)
    # ML category code: mountains | lakes | forests | waterfalls | culture (Ukrainian aliases are normalised).
    category: Mapped[str | None] = mapped_column(String(60))
    departure_city: Mapped[str | None] = mapped_column(String(80), index=True)  # quiz: "where do you start"
    accommodation: Mapped[str | None] = mapped_column(String(80))  # quiz: exact-match overnight format
    # Model feature `tour_difficulty` (1..5). NULL -> derived from `difficulty` (easy 2, moderate 3, hard 4).
    difficulty_score: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[TourStatus] = mapped_column(_enum(TourStatus), default=TourStatus.draft, index=True)
    closed_reason: Mapped[str | None] = mapped_column(String(300))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    departures: Mapped[list["Departure"]] = relationship(back_populates="tour")
    __table_args__ = (
        CheckConstraint("duration_days > 0", name="ck_tours_duration_pos"),
        CheckConstraint("difficulty_score IS NULL OR difficulty_score BETWEEN 1 AND 5", name="ck_tours_difficulty_score"),
    )


class Departure(Base):
    __tablename__ = "departures"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tour_id: Mapped[int] = mapped_column(ForeignKey("tours.id"), index=True)
    guide_id: Mapped[int | None] = mapped_column(ForeignKey("guides.id"), index=True)
    start_date: Mapped[date] = mapped_column(Date, index=True)
    price_uah: Mapped[int] = mapped_column(Integer)  # per person, whole UAH
    capacity: Mapped[int] = mapped_column(Integer)
    status: Mapped[DepartureStatus] = mapped_column(_enum(DepartureStatus), default=DepartureStatus.open)
    meeting_point: Mapped[str | None] = mapped_column(String(200))  # T-18: shown in the confirmation letter
    tour: Mapped[Tour] = relationship(back_populates="departures")
    guide: Mapped[Guide | None] = relationship()
    __table_args__ = (
        CheckConstraint("price_uah > 0", name="ck_departures_price_pos"),
        CheckConstraint("capacity > 0", name="ck_departures_capacity_pos"),
    )


class Booking(Base):
    __tablename__ = "bookings"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    departure_id: Mapped[int] = mapped_column(ForeignKey("departures.id"), index=True)
    participants: Mapped[int] = mapped_column(Integer)
    status: Mapped[BookingStatus] = mapped_column(_enum(BookingStatus), default=BookingStatus.pending_payment)
    hold_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # T-16
    total_uah: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    departure: Mapped[Departure] = relationship()
    user: Mapped[User] = relationship()
    __table_args__ = (
        CheckConstraint("participants > 0", name="ck_bookings_participants_pos"),
        Index("ix_bookings_departure_status", "departure_id", "status"),
    )


class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"), index=True)
    provider: Mapped[str] = mapped_column(String(40))
    external_id: Mapped[str | None] = mapped_column(String(120))
    amount_uah: Mapped[int] = mapped_column(Integer)
    status: Mapped[PaymentStatus] = mapped_column(_enum(PaymentStatus))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class EmailOutbox(Base):
    """T-18: letters queued for delivery. A real SMTP/ESP sender picks rows with sent_at IS NULL."""
    __tablename__ = "email_outbox"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"), index=True)
    to_email: Mapped[str] = mapped_column(String(254))
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Review(Base):
    __tablename__ = "reviews"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tour_id: Mapped[int] = mapped_column(ForeignKey("tours.id"), index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    booking_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("bookings.id"), unique=True)  # 1 review / booking
    rating: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text, default="")
    photo_urls: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[ReviewStatus] = mapped_column(_enum(ReviewStatus), default=ReviewStatus.published)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    user: Mapped[User] = relationship()
    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="ck_reviews_rating_range"),)


class QuizQuestion(Base):
    """Quiz content is data, not code: the real questions are SPECIFICATION_PENDING."""
    __tablename__ = "quiz_questions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    position: Mapped[int] = mapped_column(Integer, unique=True)
    text: Mapped[str] = mapped_column(String(300))
    options: Mapped[list] = mapped_column(JSON, default=list)  # [{value,label}]; empty for free-form kinds
    key: Mapped[str | None] = mapped_column(String(40), unique=True)  # semantic key, see services.quiz
    kind: Mapped[str] = mapped_column(String(20), default="choice")  # choice|multi_choice|number|date_range|text


class QuizSubmission(Base):
    """Persisted ONLY for authenticated users who gave personalization consent (T-07)."""
    __tablename__ = "quiz_submissions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    experience_level: Mapped[str] = mapped_column(String(20))
    budget_max_uah: Mapped[int | None] = mapped_column(Integer)
    answers: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ---------------------------------------------------------------------------------------------
# Personalisation & ML (migration 0003)
# ---------------------------------------------------------------------------------------------
class UserPreference(Base):
    """Latest structured quiz profile of a consenting user (T-07). Deleted when consent is withdrawn.
    Columns mirror the user-side features of the model (app/ml/features.py)."""
    __tablename__ = "user_preferences"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    experience_level: Mapped[str] = mapped_column(String(20))           # -> experience 1..3
    budget_max_uah: Mapped[int | None] = mapped_column(Integer)          # -> budget_uah
    duration_days: Mapped[int | None] = mapped_column(Integer)           # -> desired_days
    max_distance_km: Mapped[int | None] = mapped_column(Integer)         # -> max_distance_km
    group_size: Mapped[int] = mapped_column(Integer, default=1)          # -> group_size
    interests: Mapped[list] = mapped_column(JSON, default=list)          # -> interest (one row per interest)
    departure_city: Mapped[str | None] = mapped_column(String(80))       # -> departure_city
    overnight_preference: Mapped[str] = mapped_column(String(10), default="any")  # yes | no | any
    travel_date_from: Mapped[date | None] = mapped_column(Date)
    travel_date_to: Mapped[date | None] = mapped_column(Date)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    user: Mapped[User] = relationship()
    __table_args__ = (
        CheckConstraint("group_size > 0", name="ck_user_prefs_group_pos"),
        CheckConstraint("overnight_preference IN ('yes','no','any')", name="ck_user_prefs_overnight"),
    )


class MlModelVersion(Base):
    """Registry of model artifacts that served predictions (identified by sha256)."""
    __tablename__ = "ml_model_versions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    version: Mapped[str] = mapped_column(String(20), index=True)
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    algorithm: Mapped[str] = mapped_column(String(60))
    metrics: Mapped[dict] = mapped_column(JSON, default=dict)
    artifact_path: Mapped[str] = mapped_column(String(500))
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MlPredictionLog(Base):
    """One inference request (quiz recommendations, similar tours, popular tours).
    No PII: only model features. user_id is set only for users who gave personalisation consent."""
    __tablename__ = "ml_prediction_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[uuid.UUID] = mapped_column(Uuid, default=uuid.uuid4, unique=True)
    kind: Mapped[str] = mapped_column(String(20), index=True)  # recommend | similar | popular
    provider: Mapped[str] = mapped_column(String(40))
    is_mock: Mapped[bool] = mapped_column(Boolean, default=False)
    model_version_id: Mapped[int | None] = mapped_column(ForeignKey("ml_model_versions.id"), index=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    reference_tour_id: Mapped[int | None] = mapped_column(ForeignKey("tours.id"))  # for kind=similar
    input_features: Mapped[dict] = mapped_column(JSON, default=dict)
    candidates_count: Mapped[int] = mapped_column(Integer, default=0)
    results_count: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    items: Mapped[list["MlPredictionItem"]] = relationship(
        back_populates="log", cascade="all, delete-orphan", order_by="MlPredictionItem.rank")
    model_version: Mapped[MlModelVersion | None] = relationship()


class MlPredictionItem(Base):
    """A matched tour returned to the client, with its score and the exact model features."""
    __tablename__ = "ml_prediction_items"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    log_id: Mapped[int] = mapped_column(ForeignKey("ml_prediction_logs.id", ondelete="CASCADE"), index=True)
    rank: Mapped[int] = mapped_column(Integer)
    tour_id: Mapped[int] = mapped_column(ForeignKey("tours.id"), index=True)
    departure_id: Mapped[int | None] = mapped_column(ForeignKey("departures.id"))
    score: Mapped[float] = mapped_column(Float)
    reasons: Mapped[list] = mapped_column(JSON, default=list)
    features: Mapped[dict | None] = mapped_column(JSON)
    log: Mapped[MlPredictionLog] = relationship(back_populates="items")
    __table_args__ = (UniqueConstraint("log_id", "rank", name="uq_ml_prediction_items_rank"),)
