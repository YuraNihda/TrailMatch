"""ML integration boundary.

The business layer depends ONLY on this module. Real ML modules are
SPECIFICATION_PENDING (see docs/ML_INTEGRATION_PLAN.md); adapters are plugged in later.
"""
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol


@dataclass(frozen=True)
class UserProfile:
    experience_level: str  # "beginner" | "intermediate" | "advanced"  (assumption A-1)
    budget_max_uah: int | None = None
    answers: dict[str, str] = field(default_factory=dict)
    # Parsed quiz answers (all optional; None/empty = "no preference").
    departure_city: str | None = None
    date_from: date | None = None
    date_to: date | None = None
    duration_days: int | None = None
    interests: tuple[str, ...] = ()
    accommodation: str | None = None
    group_size: int = 1
    max_distance_km: int | None = None  # used by the local sklearn model (feature `max_distance_km`)


@dataclass(frozen=True)
class CandidateDeparture:
    """One bookable departure, as sent to text/availability-aware providers."""
    departure_id: int
    start_date: date
    price_uah: int
    seats_available: int
    status: str = "open"


@dataclass(frozen=True)
class Candidate:
    tour_id: int
    difficulty: str  # "easy" | "moderate" | "hard"
    region: str
    min_price_uah: int
    tags: tuple[str, ...] = ()
    # Optional enrichment (defaults keep old call sites and the mock working).
    title: str = ""
    description: str = ""
    departures: tuple[CandidateDeparture, ...] = ()
    category: str | None = None
    departure_city: str | None = None
    accommodation: str | None = None
    duration_days: int | None = None
    # Route attributes used as model features by the local sklearn engine.
    distance_km: int | None = None
    elevation_gain_m: int | None = None
    difficulty_score: int | None = None  # 1..5 scale of the trained model; None -> derived from `difficulty`
    # Social proof (used by `popular`): computed from published reviews / confirmed bookings.
    avg_rating: float | None = None
    reviews_count: int = 0
    bookings_count: int = 0


@dataclass(frozen=True)
class Recommendation:
    tour_id: int
    score: float
    reasons: tuple[str, ...] = ()  # T-06 "why recommended"
    departure_id: int | None = None  # departure the ML picked; only honoured if it is one of OUR candidates
    # Optional inference trace (model features, hard-filter result) persisted to ml_prediction_items.
    details: dict | None = field(default=None, compare=False, hash=False)


class RecommendationProvider(Protocol):
    name: str
    is_mock: bool

    def recommend(self, profile: UserProfile, candidates: list[Candidate], limit: int) -> list[Recommendation]: ...

    def similar(self, tour_id: int, candidates: list[Candidate], limit: int) -> list[Recommendation]: ...

    def popular(self, candidates: list[Candidate], limit: int) -> list[Recommendation]: ...


# Used where there is no user profile (similar tours, popular tours): the most conservative
# choice, so the beginner-only rule (T-04) applies to anonymous traffic too.
ANONYMOUS_PROFILE = UserProfile(experience_level="beginner")


class ProviderError(Exception):
    """Raised by adapters on timeout / invalid response / unavailability."""


def apply_safety_rules(profile: UserProfile, candidates: list[Candidate]) -> list[Candidate]:
    """T-04 (rule-based, NOT ML): a beginner must only ever get easy routes."""
    if profile.experience_level == "beginner":
        return [c for c in candidates if c.difficulty == "easy"]
    return list(candidates)


# ASSUMPTION: the ML spec drops tours "above 2" for beginners and "above 4" for intermediate on a numeric
# scale; our DB has easy/moderate/hard, so they are mapped like this when sent to the ML service.
# Eligibility filtering by quiz answers (budget, city, dates, ...) is done BY THE ML SERVICE.
DIFFICULTY_SCORE = {"easy": 2, "moderate": 4, "hard": 5}


def sanitize_output(
    recs: list[Recommendation], allowed: list[Candidate], limit: int
) -> list[Recommendation]:
    """Never trust ML output: keep only known, allowed tour ids; dedupe; cap length."""
    allowed_ids = {c.tour_id for c in allowed}
    seen: set[int] = set()
    out: list[Recommendation] = []
    for r in sorted(recs, key=lambda r: r.score, reverse=True):
        if r.tour_id in allowed_ids and r.tour_id not in seen:
            seen.add(r.tour_id)
            out.append(r)
    return out[:limit]
