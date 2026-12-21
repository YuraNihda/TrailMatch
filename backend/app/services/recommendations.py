import time
from dataclasses import replace
from datetime import date
from functools import lru_cache
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import FeatureUnavailable, UpstreamUnavailable
from app.ml.mock import MockRecommender
from app.ml.ports import (
    ANONYMOUS_PROFILE, Candidate, CandidateDeparture, ProviderError, Recommendation,
    RecommendationProvider, UserProfile, apply_safety_rules, sanitize_output,
)
from app.models import (
    Booking, BookingStatus, Departure, DepartureStatus, Review, ReviewStatus, Tour, TourStatus, User,
)
from app.schemas import RecommendationsOut, RecommendedTour
from app.services.catalog import seats_taken_map, to_cards
from app.services.ml_logging import log_predictions

LIMIT = 6  # T-03: top-6


@lru_cache
def _http_provider() -> RecommendationProvider:
    from app.ml.http_adapter import HttpRecommender  # lazy: httpx is only needed in http mode

    st = get_settings()
    return HttpRecommender(
        st.ml_service_url, st.ml_api_key.get_secret_value(), api_key_header=st.ml_api_key_header,
        timeout=st.ml_timeout_seconds, retries=st.ml_max_retries,
    )


def load_local_provider() -> RecommendationProvider:
    """Loads model.joblib once per process (called from the app lifespan; idempotent)."""
    from app.ml.local_engine import DEFAULT_METRICS_PATH, DEFAULT_MODEL_PATH, load_engine  # lazy: sklearn

    st = get_settings()
    return load_engine(
        Path(st.ml_model_path) if st.ml_model_path else DEFAULT_MODEL_PATH,
        Path(st.ml_metrics_path) if st.ml_metrics_path else DEFAULT_METRICS_PATH,
        st.ml_model_sha256 or None,
        preference_adjustment=st.ml_preference_adjustment,
    )


def get_provider() -> RecommendationProvider:
    """Composition root for the ML boundary."""
    mode = get_settings().ml_mode
    if mode == "mock":
        return MockRecommender()
    if mode == "http":
        return _http_provider()
    if mode == "local":
        try:
            return load_local_provider()  # already loaded at startup -> returns the singleton
        except ProviderError as exc:
            raise UpstreamUnavailable("Recommendation model is not available") from exc
    raise FeatureUnavailable("Recommendation module is not configured")


def _social_proof(db: Session, tour_ids: list[int]) -> tuple[dict[int, tuple[float, int]], dict[int, int]]:
    """(avg rating, reviews count) and confirmed participants per tour, for the `popular` ranking."""
    if not tour_ids:
        return {}, {}
    ratings = {
        tid: (round(float(avg), 2), int(cnt))
        for tid, avg, cnt in db.execute(
            select(Review.tour_id, func.avg(Review.rating), func.count(Review.id))
            .where(Review.tour_id.in_(tour_ids), Review.status == ReviewStatus.published)
            .group_by(Review.tour_id)
        ).all()
    }
    booked = {
        tid: int(n)
        for tid, n in db.execute(
            select(Departure.tour_id, func.coalesce(func.sum(Booking.participants), 0))
            .join(Booking, Booking.departure_id == Departure.id)
            .where(Departure.tour_id.in_(tour_ids), Booking.status == BookingStatus.confirmed)
            .group_by(Departure.tour_id)
        ).all()
    }
    return ratings, booked


def _candidates(db: Session, budget: int | None) -> list[Candidate]:
    """Only published tours (M-04: closed ones are excluded) with a future open departure.
    Candidates carry text + departures (with free seats) because the ML engine uses them."""
    rows = db.execute(
        select(Tour, Departure).join(Departure, Departure.tour_id == Tour.id)
        .where(Tour.status == TourStatus.published, Departure.status == DepartureStatus.open,
               Departure.start_date >= date.today())
        .order_by(Tour.id, Departure.start_date)
    ).all()
    taken = seats_taken_map(db, [d.id for _, d in rows])
    tours: dict[int, Tour] = {}
    deps: dict[int, list[CandidateDeparture]] = {}
    for t, d in rows:
        tours[t.id] = t
        deps.setdefault(t.id, []).append(CandidateDeparture(
            d.id, d.start_date, int(d.price_uah), max(d.capacity - taken.get(d.id, 0), 0), d.status.value))
    ratings, booked = _social_proof(db, list(tours))
    cands = [
        Candidate(t.id, t.difficulty.value, t.region, min(x.price_uah for x in deps[t.id]),
                  tuple(t.tags or []), t.title, t.description or "", tuple(deps[t.id]),
                  t.category, t.departure_city, t.accommodation, t.duration_days,
                  distance_km=t.distance_km, elevation_gain_m=t.elevation_gain_m,
                  difficulty_score=t.difficulty_score,
                  avg_rating=ratings.get(t.id, (None, 0))[0], reviews_count=ratings.get(t.id, (None, 0))[1],
                  bookings_count=booked.get(t.id, 0))
        for t in tours.values()
    ]
    return [c for c in cands if budget is None or c.min_price_uah <= budget]


def _cards_for(db: Session, recs: list[Recommendation], provider: RecommendationProvider,
               allowed: list[Candidate]) -> RecommendationsOut:
    """Cards use only departures that exist in OUR candidates: the one the ML service picked if it is
    valid (open, future, in our list), otherwise the earliest departure with free seats."""
    by_id = {c.tour_id: c for c in allowed}
    chosen: dict[int, int] = {}
    for r in recs:
        c = by_id.get(r.tour_id)
        if c and c.departures:
            ours = {d.departure_id: d for d in c.departures}
            dep = ours.get(r.departure_id) or next(
                (d for d in sorted(c.departures, key=lambda d: d.start_date) if d.seats_available > 0),
                min(c.departures, key=lambda d: d.start_date))
            chosen[r.tour_id] = dep.departure_id
    rows = db.execute(
        select(Departure, Tour).join(Tour, Tour.id == Departure.tour_id)
        .where(Departure.id.in_(list(chosen.values())))
    ).all() if chosen else []
    cards = {c.tour_id: c for c in to_cards(db, [(d, t) for d, t in rows])}
    items = [RecommendedTour(card=cards[r.tour_id], score=r.score, reasons=list(r.reasons))
             for r in recs if r.tour_id in cards]
    info = getattr(provider, "info", None)
    return RecommendationsOut(source=provider.name, is_mock=provider.is_mock, items=items,
                              model_version=getattr(info, "version", None))


def _own_departures(recs: list[Recommendation], allowed: list[Candidate]) -> list[Recommendation]:
    """Drop a departure_id the ML picked unless it belongs to that tour among OUR candidates."""
    ours = {c.tour_id: {d.departure_id for d in c.departures} for c in allowed}
    return [r if r.departure_id in ours.get(r.tour_id, set()) else replace(r, departure_id=None) for r in recs]


def _ms(t0: float) -> float:
    return (time.perf_counter() - t0) * 1000


def recommend_for_profile(db: Session, profile: UserProfile, user: User | None = None,
                          provider: RecommendationProvider | None = None) -> RecommendationsOut:
    provider = provider or get_provider()
    allowed = apply_safety_rules(profile, _candidates(db, profile.budget_max_uah))  # safety rule BEFORE ML
    t0 = time.perf_counter()
    try:
        raw = provider.recommend(profile, allowed, LIMIT)
    except ProviderError as exc:
        raise UpstreamUnavailable("Recommendations are temporarily unavailable") from exc
    recs = _own_departures(sanitize_output(raw, allowed, LIMIT), allowed)  # rules enforced AFTER ML too
    log_predictions(db, kind="recommend", provider=provider, recs=recs, candidates_count=len(allowed),
                    latency_ms=_ms(t0), profile=profile, user=user)
    # Model contract: a recommendation below the decision threshold is not shown as personal. If none is left,
    # the response falls back to popular (safety-filtered) tours and says so in `fallback`.
    threshold = getattr(getattr(provider, "info", None), "threshold", None)
    if threshold is not None:
        recs = [r for r in recs if r.score >= threshold]
        if not recs:
            out = popular_tours(db, provider=provider)
            return out.model_copy(update={"fallback": "low_confidence"})
    return _cards_for(db, recs, provider, allowed)


def similar_tours(db: Session, tour_id: int, limit: int = 3,
                  provider: RecommendationProvider | None = None) -> RecommendationsOut:
    """T-10. Anonymous endpoint -> conservative profile: only easy tours may be suggested.
    The reference tour is sent to the provider as the query but is never itself returned."""
    provider = provider or get_provider()
    everything = _candidates(db, None)
    reference = next((c for c in everything if c.tour_id == tour_id), None)
    allowed = [c for c in apply_safety_rules(ANONYMOUS_PROFILE, everything) if c.tour_id != tour_id]
    if reference is None:  # published but currently without a bookable departure
        return RecommendationsOut(source=provider.name, is_mock=provider.is_mock, items=[])
    t0 = time.perf_counter()
    try:
        raw = provider.similar(tour_id, allowed + [reference], limit)
    except ProviderError as exc:
        raise UpstreamUnavailable("Similar tours are temporarily unavailable") from exc
    recs = _own_departures(sanitize_output([r for r in raw if r.tour_id != tour_id], allowed, limit), allowed)
    log_predictions(db, kind="similar", provider=provider, recs=recs, candidates_count=len(allowed),
                    latency_ms=_ms(t0), reference_tour_id=tour_id)
    return _cards_for(db, recs, provider, allowed)


def popular_tours(db: Session, limit: int = LIMIT, provider: RecommendationProvider | None = None) -> RecommendationsOut:
    provider = provider or get_provider()
    allowed = apply_safety_rules(ANONYMOUS_PROFILE, _candidates(db, None))
    t0 = time.perf_counter()
    try:
        raw = provider.popular(allowed, limit)
    except ProviderError as exc:
        raise UpstreamUnavailable("Popular tours are temporarily unavailable") from exc
    recs = _own_departures(sanitize_output(raw, allowed, limit), allowed)
    log_predictions(db, kind="popular", provider=provider, recs=recs, candidates_count=len(allowed),
                    latency_ms=_ms(t0))
    return _cards_for(db, recs, provider, allowed)
