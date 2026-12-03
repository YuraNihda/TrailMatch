"""Mapping between TrailMatch domain objects and the feature schema of the Sprint 4 model.

The trained pipeline (app/ml/pipeline.py) expects exactly the raw columns below; the derived
ratio/gap columns are produced by `pipeline.add_features`, so inference uses the SAME code as training.

    user side : experience, budget_uah, desired_days, max_distance_km, group_size,
                interest, departure_city, overnight_preference
    tour side : tour_difficulty, tour_price_uah, tour_days, tour_distance_km, tour_elevation_m,
                available_seats, tour_category, tour_city, tour_overnight

Missing ("no preference") numeric values are sent as NaN: the pipeline's SimpleImputer(median)
handles them exactly as it was fitted to.
"""
from __future__ import annotations

import math
from typing import Any

from app.ml.ports import Candidate, CandidateDeparture, UserProfile

# Vocabularies the OneHotEncoder was fitted on (see model.joblib categories_).
MODEL_CATEGORIES: tuple[str, ...] = ("mountains", "lakes", "forests", "waterfalls", "culture")
MODEL_CITIES: tuple[str, ...] = ("Chernivtsi", "Lviv", "Ivano-Frankivsk", "Kyiv")
OVERNIGHT_VALUES: tuple[str, ...] = ("yes", "no", "any")

EXPERIENCE_CODE = {"beginner": 1, "intermediate": 2, "advanced": 3}

# DB difficulty -> 1..5 model scale, used only when a tour has no explicit `difficulty_score`.
# Chosen so that pipeline.hard_filter (tour_difficulty <= experience + 1) matches rule T-04:
# beginner(1) -> up to 2 (easy), intermediate(2) -> up to 3 (moderate), advanced(3) -> up to 4 (hard).
DIFFICULTY_FALLBACK = {"easy": 2, "moderate": 3, "hard": 4}

CATEGORY_ALIASES = {
    "mountains": "mountains", "mountain": "mountains", "гори": "mountains", "гірський": "mountains",
    "lakes": "lakes", "lake": "lakes", "озера": "lakes", "озеро": "lakes",
    "forests": "forests", "forest": "forests", "ліси": "forests", "ліс": "forests",
    "waterfalls": "waterfalls", "waterfall": "waterfalls", "водоспади": "waterfalls", "водоспад": "waterfalls",
    "culture": "culture", "культура": "culture", "історія": "culture",
}
CITY_ALIASES = {
    "kyiv": "Kyiv", "kiev": "Kyiv", "київ": "Kyiv",
    "lviv": "Lviv", "львів": "Lviv",
    "ivano-frankivsk": "Ivano-Frankivsk", "івано-франківськ": "Ivano-Frankivsk", "франківськ": "Ivano-Frankivsk",
    "chernivtsi": "Chernivtsi", "чернівці": "Chernivtsi",
}
OVERNIGHT_ALIASES = {
    "yes": "yes", "no": "no", "any": "any",
    "з ночівлею": "yes", "ночівля": "yes", "намети": "yes", "намет": "yes", "хостел": "yes", "колиба": "yes",
    "без ночівлі": "no", "одноденний": "no",
    "байдуже": "any", "будь-який": "any", "неважливо": "any",
}

CATEGORY_LABEL_UA = {"mountains": "гори", "lakes": "озера", "forests": "ліси", "waterfalls": "водоспади",
                     "culture": "культура та історія"}
CITY_LABEL_UA = {"Kyiv": "Київ", "Lviv": "Львів", "Ivano-Frankivsk": "Івано-Франківськ", "Chernivtsi": "Чернівці"}

NAN = float("nan")


def _norm(value: str | None, aliases: dict[str, str]) -> str | None:
    if value is None:
        return None
    return aliases.get(str(value).strip().casefold())


def normalize_category(value: str | None) -> str | None:
    return _norm(value, CATEGORY_ALIASES)


def normalize_city(value: str | None) -> str | None:
    return _norm(value, CITY_ALIASES)


def normalize_overnight(value: str | None) -> str:
    return _norm(value, OVERNIGHT_ALIASES) or "any"


def _num(value: Any) -> float:
    return float(value) if value is not None else NAN


def tour_difficulty(c: Candidate) -> int:
    if c.difficulty_score is not None:
        return int(c.difficulty_score)
    return DIFFICULTY_FALLBACK.get(c.difficulty, 3)


def tour_overnight(c: Candidate) -> str:
    # Same derivation as training data: multi-day tours include an overnight stay.
    return "yes" if (c.duration_days or 1) > 1 else "no"


def profile_interests(profile: UserProfile) -> tuple[str, ...]:
    """Known model categories from the quiz, de-duplicated; empty tuple means 'no preference'."""
    out = [normalize_category(i) for i in profile.interests]
    return tuple(dict.fromkeys(i for i in out if i))


def user_features(profile: UserProfile) -> dict[str, Any]:
    """User half of a feature row (interest is filled per row by the engine)."""
    return {
        "experience": EXPERIENCE_CODE.get(profile.experience_level, 1),
        "budget_uah": _num(profile.budget_max_uah),
        "desired_days": _num(profile.duration_days),
        "max_distance_km": _num(profile.max_distance_km),
        "group_size": max(int(profile.group_size or 1), 1),
        "departure_city": normalize_city(profile.departure_city),  # None -> no preference (see engine)
        "overnight_preference": normalize_overnight(profile.accommodation),
    }


def tour_features(c: Candidate, d: CandidateDeparture) -> dict[str, Any]:
    """Tour half of a feature row: one row per (tour, departure) because price and seats are per departure."""
    return {
        "tour_difficulty": tour_difficulty(c),
        "tour_price_uah": float(d.price_uah),
        "tour_days": float(c.duration_days or 1),
        "tour_distance_km": _num(c.distance_km),
        "tour_elevation_m": _num(c.elevation_gain_m),
        "available_seats": float(d.seats_available),
        "tour_category": normalize_category(c.category),
        "tour_city": normalize_city(c.departure_city),
        "tour_overnight": tour_overnight(c),
    }


def clean_for_json(row: dict[str, Any]) -> dict[str, Any]:
    """NaN is not valid JSON: store it as null in prediction logs."""
    out: dict[str, Any] = {}
    for k, v in row.items():
        if isinstance(v, float) and math.isnan(v):
            out[k] = None
        elif hasattr(v, "item"):  # numpy scalar
            out[k] = v.item()
        else:
            out[k] = v
    return out
