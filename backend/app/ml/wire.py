
"""Wire format between backend and TrailMatch-ML."""
import math
from typing import Any

from app.ml.ports import (
    ANONYMOUS_PROFILE,
    DIFFICULTY_SCORE,
    Candidate,
    ProviderError,
    Recommendation,
    UserProfile,
)

PATH_RECOMMEND = "/v1/recommendations"
PATH_SIMILAR = "/v1/similar"
PATH_POPULAR = "/v1/popular"

MAX_TEXT = 2000
MAX_REASONS = 5
MAX_REASON_LEN = 200


def profile_payload(p: UserProfile) -> dict[str, Any]:
    return {
        "experience_level": p.experience_level,
        "budget_uah": p.budget_max_uah,
        "departure_city": p.departure_city,
        "date_from": p.date_from.isoformat() if p.date_from else None,
        "date_to": p.date_to.isoformat() if p.date_to else None,
        "duration_days": p.duration_days,
        "interests": list(p.interests),
        "overnight": p.accommodation,
        "participants": p.group_size,
    }


def tour_payload(c: Candidate) -> dict[str, Any]:
    return {
        "id": str(c.tour_id),
        "title": c.title,
        "description": c.description[:MAX_TEXT],
        "difficulty": DIFFICULTY_SCORE.get(c.difficulty, 1),
        "price_uah": c.min_price_uah,
        "duration_days": c.duration_days,
        "region": c.region or "",
        "category": c.category or "",
        "overnight": c.accommodation or "",
        "departure_city": c.departure_city or "",
        "tags": list(c.tags),
        "distance_km": c.distance_km or 0,
        "elevation_gain_m": c.elevation_gain_m or 0,
        "route_status": "open",
        "permit_confirmed": False,
        "departures": [
            {
                "id": str(d.departure_id),
                "date": d.start_date.isoformat(),
                "seats_available": d.seats_available,
                "status": d.status,
            }
            for d in c.departures
        ],
    }


def recommend_request(
    profile: UserProfile,
    candidates: list[Candidate],
    limit: int,
) -> dict[str, Any]:
    return {
        "preferences": profile_payload(profile),
        "tours": [tour_payload(c) for c in candidates],
        "k": limit,
    }


def similar_request(
    tour_id: int,
    profile: UserProfile,
    candidates: list[Candidate],
    limit: int,
) -> dict[str, Any]:
    return {
        "tour_id": str(tour_id),
        "preferences": profile_payload(profile),
        "tours": [tour_payload(c) for c in candidates],
        "k": limit,
    }


def popular_request(
    candidates: list[Candidate],
    limit: int,
) -> dict[str, Any]:
    return {
        "preferences": profile_payload(ANONYMOUS_PROFILE),
        "tours": [tour_payload(c) for c in candidates],
        "k": limit,
    }


def parse_items(body: Any, known_ids: set[int]) -> list[Recommendation]:
    """Parse the ML RecommendationResponse into backend recommendations.

    Contract (model card, section "Контракт"): the list is under "recommendations"; "items" is accepted as the
    legacy name used by the adapter tests and the first ML-service draft (BUG: contract drift, Sprint 5).
    `departure_id` is optional: when it is missing the backend picks the earliest departure with free seats.
    """
    items = None
    if isinstance(body, dict):
        items = body.get("recommendations", body.get("items"))

    if not isinstance(items, list):
        raise ProviderError("ML response has no 'recommendations' list")

    out: list[Recommendation] = []

    for item in items:
        if not isinstance(item, dict):
            continue

        try:
            tour_id = int(str(item["tour_id"]))
            score = float(item["score"])
            raw_dep = item.get("departure_id")
            departure_id = int(str(raw_dep)) if raw_dep is not None else None
        except (KeyError, TypeError, ValueError):
            continue

        if tour_id not in known_ids or not math.isfinite(score):
            continue

        reasons_raw = item.get("reasons") or []
        reasons = (
            tuple(str(reason)[:MAX_REASON_LEN] for reason in reasons_raw[:MAX_REASONS])
            if isinstance(reasons_raw, list)
            else ()
        )

        out.append(
            Recommendation(
                tour_id=tour_id,
                score=score,
                reasons=reasons,
                departure_id=departure_id,
            )
        )

    return out
