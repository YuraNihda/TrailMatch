"""API + DB integration of the local model: endpoints, prediction logs, preferences, consent, startup loading."""
import warnings

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.main import create_app
from app.ml.local_engine import LocalModelRecommender, reset_engine
from app.models import MlModelVersion, MlPredictionItem, MlPredictionLog, Role, UserPreference
from app.services import recommendations
from tests.conftest import login, make_user


@pytest.fixture(scope="module")
def engine():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return LocalModelRecommender.from_path()


@pytest.fixture()
def local(monkeypatch, engine):
    monkeypatch.setattr(recommendations, "get_provider", lambda: engine)
    return engine


def test_quiz_uses_local_model_and_keeps_safety_rule(client, seeded, local):
    r = client.post("/api/v1/quiz/submissions", json={"experience_level": "beginner"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["source"] == "trailmatch-sklearn" and body["is_mock"] is False
    assert body["model_version"] == local.info.version
    assert body["items"] and {i["card"]["difficulty"] for i in body["items"]} == {"easy"}
    assert all(0 <= i["score"] <= 1 and i["reasons"] for i in body["items"])


def test_prediction_is_logged_with_model_version(client, Session, seeded, local):
    client.post("/api/v1/quiz/submissions", json={"experience_level": "advanced", "budget_max_uah": 5000})
    with Session() as s:
        log = s.scalars(select(MlPredictionLog)).one()
        assert log.kind == "recommend" and log.provider == "trailmatch-sklearn" and log.user_id is None
        assert log.input_features["experience"] == 3 and log.input_features["budget_uah"] == 5000
        assert log.candidates_count == 2 and log.results_count == len(log.items) >= 1
        item = log.items[0]
        assert item.rank == 1 and 0 <= item.score <= 1 and item.features["tour_price_uah"] > 0
        mv = s.get(MlModelVersion, log.model_version_id)
        assert mv.sha256 == local.info.sha256 and mv.algorithm == "logistic_regression"


def test_similar_and_popular_are_logged(client, Session, seeded, local):
    assert client.get(f"/api/v1/tours/{seeded['hard_tour_id']}/similar").status_code == 200
    assert client.get("/api/v1/tours/popular").status_code == 200
    with Session() as s:
        kinds = {(x.kind, x.reference_tour_id) for x in s.scalars(select(MlPredictionLog))}
    assert ("similar", seeded["hard_tour_id"]) in kinds and ("popular", None) in kinds


def test_preferences_stored_only_with_consent_and_forgotten_on_withdrawal(client, Session, seeded, local):
    uid = make_user(Session, "olena@example.com")
    h = login(client, "olena@example.com")
    client.post("/api/v1/quiz/submissions", headers=h, json={"experience_level": "beginner", "budget_max_uah": 3000})
    with Session() as s:
        assert s.get(UserPreference, uid) is None
        assert all(x.user_id is None for x in s.scalars(select(MlPredictionLog)))  # no consent -> anonymous

    client.patch("/api/v1/users/me", headers=h, json={"personalization_consent": True})
    client.post("/api/v1/quiz/submissions", headers=h, json={"experience_level": "beginner", "budget_max_uah": 3000})
    with Session() as s:
        pref = s.get(UserPreference, uid)
        assert pref.experience_level == "beginner" and pref.budget_max_uah == 3000 and pref.group_size == 1
        assert s.scalars(select(MlPredictionLog).where(MlPredictionLog.user_id == uid)).first() is not None

    assert client.get("/api/v1/recommendations", headers=h).status_code == 200
    client.patch("/api/v1/users/me", headers=h, json={"personalization_consent": False})
    with Session() as s:
        assert s.get(UserPreference, uid) is None
        assert s.scalars(select(MlPredictionLog).where(MlPredictionLog.user_id == uid)).first() is None
        assert s.scalars(select(MlPredictionItem)).first() is not None  # anonymised, not deleted


def test_admin_can_read_prediction_logs_tourist_cannot(client, Session, seeded, local):
    client.post("/api/v1/quiz/submissions", json={"experience_level": "advanced"})
    make_user(Session, "root@example.com", Role.admin)
    make_user(Session, "t@example.com")
    assert client.get("/api/v1/admin/ml/predictions", headers=login(client, "t@example.com")).status_code == 403
    r = client.get("/api/v1/admin/ml/predictions?kind=recommend", headers=login(client, "root@example.com"))
    assert r.status_code == 200 and r.json()[0]["items"][0]["rank"] == 1
    info = client.get("/api/v1/admin/ml/model", headers=login(client, "root@example.com")).json()
    assert info["mode"] == "mock" and info["loaded"] is False


def test_logging_can_be_disabled(client, Session, seeded, local, monkeypatch):
    monkeypatch.setattr(get_settings(), "ml_log_predictions", False)
    client.post("/api/v1/quiz/submissions", json={"experience_level": "advanced"})
    with Session() as s:
        assert s.scalars(select(MlPredictionLog)).first() is None


def test_quiz_max_distance_answer_reaches_the_model(client, Session, seeded, local):
    from app.models import QuizQuestion
    with Session() as s:
        s.add(QuizQuestion(position=7, key="max_distance_km", kind="number", text="km", options=[]))
        s.commit()
    r = client.post("/api/v1/quiz/submissions", json={"experience_level": "advanced", "answers": {"max_distance_km": "15"}})
    assert r.status_code == 200
    with Session() as s:
        assert s.scalars(select(MlPredictionLog)).one().input_features["max_distance_km"] == 15


def test_settings_accept_local_mode():
    # payment_mode is explicit: CI exports PAYMENT_MODE=mock, which production rejects (BUG, Sprint 5).
    s = Settings(environment="production", jwt_secret="x" * 40, ml_mode="local", payment_mode="disabled")
    assert s.ml_mode == "local" and s.ml_preference_adjustment is True


@pytest.fixture()
def local_mode_env(monkeypatch):
    monkeypatch.setenv("ML_MODE", "local")
    get_settings.cache_clear()
    reset_engine()
    yield
    get_settings.cache_clear()
    reset_engine()


def test_model_is_loaded_once_at_startup(local_mode_env):
    from app.ml.local_engine import get_loaded_engine

    assert get_loaded_engine() is None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with TestClient(create_app()) as c:  # `with` runs the lifespan
            loaded = get_loaded_engine()
            assert loaded is not None
            r = c.get("/ready")
            assert r.status_code == 200 and r.json()["ml_model_version"] == loaded.info.version
            assert recommendations.get_provider() is loaded  # the same singleton serves requests
