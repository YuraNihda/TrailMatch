"""Local sklearn engine: model.joblib + the exact preprocessing of app/ml/pipeline.py.

Pure ML tests (no DB / HTTP): runnable even without the API stack via
    pytest --noconftest tests/test_ml_local_engine.py tests/test_pipeline.py
"""
import warnings
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from app.ml import local_engine
from app.ml.features import user_features
from app.ml.local_engine import DEFAULT_MODEL_PATH, LocalModelRecommender, load_engine, reset_engine
from app.ml.pipeline import FEATURES, add_features, hard_filter
from app.ml.ports import (
    Candidate, CandidateDeparture, ProviderError, UserProfile, apply_safety_rules, sanitize_output,
)

TODAY = date.today()


def dep(i, days, price, seats):
    return CandidateDeparture(i, TODAY + timedelta(days=days), price, seats)


@pytest.fixture(scope="module")
def engine():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return LocalModelRecommender.from_path()


@pytest.fixture()
def tours():
    return [
        Candidate(1, "easy", "Закарпаття", 3100, title="Синевир", category="lakes", departure_city="Львів",
                  duration_days=2, distance_km=9, elevation_gain_m=250, difficulty_score=1,
                  departures=(dep(11, 10, 3100, 10), dep(12, 31, 2900, 4))),
        Candidate(2, "hard", "Чорногора", 3900, title="Петрос і Говерла", category="mountains",
                  departure_city="Івано-Франківськ", duration_days=2, distance_km=24, elevation_gain_m=1700,
                  difficulty_score=4, departures=(dep(21, 12, 3900, 8),)),
        Candidate(3, "moderate", "Чорногора", 1650, title="Говерла", category="mountains",
                  departure_city="Івано-Франківськ", duration_days=1, distance_km=12, elevation_gain_m=900,
                  difficulty_score=3, departures=(dep(31, 5, 1650, 12), dep(32, 40, 1650, 1))),
        Candidate(4, "easy", "Сколівські Бескиди", 950, title="Тустань", category="culture",
                  departure_city="Львів", duration_days=1, distance_km=8, elevation_gain_m=200,
                  difficulty_score=1, departures=(dep(41, 6, 950, 20),), avg_rating=4.8, reviews_count=12,
                  bookings_count=30),
    ]


def test_artifact_matches_pipeline_features(engine):
    assert list(engine._model.feature_names_in_) == FEATURES
    assert engine.info.algorithm == "logistic_regression"
    assert len(engine.info.sha256) == 64 and engine.info.version == engine.info.sha256[:12]


def test_inference_uses_pipeline_add_features(engine, tours):
    """Same numbers as calling the pipeline by hand on the identical raw row."""
    p = UserProfile("intermediate", 5000, departure_city="Львів", interests=("lakes",), duration_days=2,
                    max_distance_km=15, group_size=2, accommodation="yes")
    rec = engine.score(p, [tours[0]])[0]
    raw = {**user_features(p), "interest": "lakes", "tour_difficulty": 1, "tour_price_uah": 3100.0,
           "tour_days": 2.0, "tour_distance_km": 9.0, "tour_elevation_m": 250.0, "available_seats": 10.0,
           "tour_category": "lakes", "tour_city": "Lviv", "tour_overnight": "yes"}
    manual = engine._model.predict_proba(add_features(pd.DataFrame([raw]))[FEATURES])[0, 1]
    assert rec.details["model_probability"] == pytest.approx(manual, abs=1e-6)
    assert rec.departure_id == 11  # 2900 UAH departure has only 4 seats; both pass, model prefers more seats


def test_hard_filter_is_enforced(engine, tours):
    # Beginner: tour_difficulty <= experience + 1 = 2 -> hard (4) and moderate (3) are excluded by pipeline.hard_filter.
    ids = {r.tour_id for r in engine.recommend(UserProfile("beginner"), tours, 6)}
    assert ids == {1, 4}
    # Budget below every price -> nothing
    assert engine.recommend(UserProfile("advanced", budget_max_uah=500), tours, 6) == []
    # Group of 3 cannot take the departure with 1 seat: the engine picks the other one
    r = next(r for r in engine.recommend(UserProfile("advanced", group_size=3), tours, 6) if r.tour_id == 3)
    assert r.departure_id == 31


def test_missing_preferences_are_imputed_not_failing(engine, tours):
    recs = engine.recommend(UserProfile("advanced"), tours, 6)
    assert recs and all(0.0 <= r.score <= 1.0 for r in recs)
    assert recs == sorted(recs, key=lambda r: -r.score)
    assert all(r.details["features"]["budget_uah"] is None for r in recs)  # NaN stored as null


def test_date_window_limits_departures(engine, tours):
    p = UserProfile("advanced", date_from=TODAY + timedelta(days=30), date_to=TODAY + timedelta(days=45))
    recs = engine.recommend(p, tours, 6)
    assert {r.departure_id for r in recs} == {12, 32}


def test_interest_changes_ranking_with_preference_adjustment(engine, tours):
    mountains = engine.recommend(UserProfile("advanced", interests=("mountains",)), tours, 6)
    culture = engine.recommend(UserProfile("advanced", interests=("культура",)), tours, 6)  # UA alias
    assert mountains[0].tour_id in (2, 3)
    assert culture[0].tour_id == 4
    assert any("Відповідає вашому інтересу" in x for x in culture[0].reasons)


def test_adjustment_can_be_disabled(tours):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pure = LocalModelRecommender.from_path(preference_adjustment=False)
    r = pure.recommend(UserProfile("advanced", interests=("mountains",)), tours, 6)
    assert all(x.score == pytest.approx(x.details["model_probability"], abs=1e-4) for x in r)


def test_similar_and_popular(engine, tours):
    sim = engine.similar(3, tours, 3)
    assert 3 not in {r.tour_id for r in sim} and sim[0].reasons[0].startswith("Схоже на")
    pop = engine.popular(apply_safety_rules(UserProfile("beginner"), tours), 3)
    assert pop[0].tour_id == 4  # best rated and most booked easy tour
    assert "blend" in pop[0].details


def test_output_survives_backend_sanitizer(engine, tours):
    allowed = apply_safety_rules(UserProfile("beginner"), tours)
    out = sanitize_output(engine.recommend(UserProfile("beginner"), allowed, 6), allowed, 6)
    assert {r.tour_id for r in out} <= {c.tour_id for c in allowed}


def test_singleton_loads_once(monkeypatch):
    reset_engine()
    calls = []
    real = LocalModelRecommender.from_path.__func__

    def counting(cls, *a, **k):
        calls.append(1)
        return real(cls, *a, **k)

    monkeypatch.setattr(LocalModelRecommender, "from_path", classmethod(counting))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        a, b = load_engine(), load_engine()
    assert a is b and len(calls) == 1
    reset_engine()


def test_checksum_pin_and_missing_file(tmp_path):
    with pytest.raises(ProviderError):
        LocalModelRecommender.from_path(DEFAULT_MODEL_PATH, expected_sha256="0" * 64)
    with pytest.raises(ProviderError):
        LocalModelRecommender.from_path(tmp_path / "nope.joblib")


def test_hard_filter_semantics_match_pipeline():
    df = pd.DataFrame([{"tour_price_uah": 100, "budget_uah": np.nan, "available_seats": 2, "group_size": 1,
                        "tour_difficulty": 2, "experience": 1, "overnight_preference": "any", "tour_overnight": "no"}])
    assert not bool(hard_filter(df).iloc[0])  # raw pipeline: NaN budget fails the comparison
    assert bool(local_engine.LocalModelRecommender._passes_hard_filter(df).iloc[0])  # engine: no budget = no limit
