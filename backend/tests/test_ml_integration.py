"""Service-level checks: the backend keeps enforcing safety even if the ML service misbehaves."""
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.ml.ports import Recommendation
from app.services import recommendations


class EvilProvider:
    """Ignores eligibility on purpose: returns every id it was given, plus an unknown one."""
    name, is_mock = "evil", False

    def __init__(self):
        self.last_candidates = None

    def _all(self, cands):
        self.last_candidates = cands
        return [Recommendation(c.tour_id, 1.0 + c.tour_id) for c in cands] + [Recommendation(9999, 99.0)]

    def recommend(self, profile, candidates, limit):
        self.last_profile = profile
        return self._all(candidates)

    def similar(self, tour_id, candidates, limit):
        return self._all(candidates)

    def popular(self, candidates, limit):
        return self._all(candidates)


@pytest.fixture()
def evil(monkeypatch):
    p = EvilProvider()
    monkeypatch.setattr(recommendations, "get_provider", lambda: p)
    return p


def test_beginner_quiz_never_returns_hard_even_if_ml_does(client, seeded, evil):
    r = client.post("/api/v1/quiz/submissions", json={"experience_level": "beginner"})
    assert r.status_code == 200
    assert {i["card"]["difficulty"] for i in r.json()["items"]} == {"easy"}
    assert all(c.difficulty == "easy" for c in evil.last_candidates)  # filtered BEFORE the call


def test_candidates_carry_text_and_departures_with_seats(client, seeded, evil):
    client.post("/api/v1/quiz/submissions", json={"experience_level": "advanced"})
    easy = next(c for c in evil.last_candidates if c.tour_id == seeded["tour_id"])
    assert easy.title == "T1" and easy.departures[0].seats_available == 4
    assert easy.departures[0].status == "open"


def test_similar_for_hard_tour_returns_only_easy_and_not_itself(client, seeded, evil):
    r = client.get(f"/api/v1/tours/{seeded['hard_tour_id']}/similar")
    assert r.status_code == 200
    ids = {i["card"]["tour_id"] for i in r.json()["items"]}
    assert ids == {seeded["tour_id"]}  # reference is sent as the query but never returned
    assert seeded["hard_tour_id"] in {c.tour_id for c in evil.last_candidates}


def test_similar_for_easy_tour_never_leaks_hard(client, seeded, evil):
    r = client.get(f"/api/v1/tours/{seeded['tour_id']}/similar")
    assert r.status_code == 200 and r.json()["items"] == []


def test_popular_is_filtered_and_not_shadowed_by_tour_id_route(client, seeded, evil):
    r = client.get("/api/v1/tours/popular")
    assert r.status_code == 200
    assert {i["card"]["difficulty"] for i in r.json()["items"]} == {"easy"}


def test_http_mode_requires_url_and_key():
    with pytest.raises(ValidationError):
        Settings(environment="development", jwt_secret="x" * 40, ml_mode="http")
    s = Settings(environment="production", jwt_secret="x" * 40, ml_mode="http",
                 ml_service_url="http://ml:8001", ml_api_key="k", payment_mode="disabled")
    assert s.ml_api_key.get_secret_value() == "k" and "k" not in repr(s.ml_api_key)


# ---------------- quiz answers -> typed profile for the ML service ----------------
from datetime import date, timedelta  # noqa: E402

from app.models import Departure, QuizQuestion  # noqa: E402


def _quiz(Session):
    with Session() as s:
        s.add_all([
            QuizQuestion(position=1, key="experience", kind="choice", text="e",
                         options=[{"value": "beginner", "label": "b"}, {"value": "advanced", "label": "a"}]),
            QuizQuestion(position=2, key="travel_dates", kind="date_range", text="d", options=[]),
            QuizQuestion(position=3, key="interests", kind="multi_choice", text="i",
                         options=[{"value": "озера", "label": "o"}, {"value": "гори", "label": "h"}]),
            QuizQuestion(position=4, key="group_size", kind="number", text="g", options=[]),
        ])
        s.commit()


def test_quiz_answers_are_parsed_and_passed_to_ml(client, Session, seeded, evil):
    _quiz(Session)
    r = client.post("/api/v1/quiz/submissions", json={"experience_level": "advanced", "budget_max_uah": 5000, "answers": {
        "travel_dates": "2030-06-01/2030-06-30", "interests": "озера,гори", "group_size": "3"}})
    assert r.status_code == 200
    p = evil.last_profile
    assert (p.date_from, p.date_to) == (date(2030, 6, 1), date(2030, 6, 30))
    assert p.interests == ("озера", "гори") and p.group_size == 3 and p.budget_max_uah == 5000


def test_invalid_quiz_answers_rejected(client, Session, seeded, evil):
    _quiz(Session)
    for bad in ({"group_size": "0"}, {"group_size": "abc"}, {"interests": "пустеля"},
                {"travel_dates": "2030-01-05/2030-01-01"}, {"nope": "x"}):
        r = client.post("/api/v1/quiz/submissions", json={"experience_level": "advanced", "answers": bad})
        assert r.status_code == 422, bad


def test_beginner_safety_still_applies_with_quiz_answers(client, Session, seeded, evil):
    _quiz(Session)
    r = client.post("/api/v1/quiz/submissions", json={"experience_level": "beginner", "answers": {"interests": "гори"}})
    assert {i["card"]["difficulty"] for i in r.json()["items"]} == {"easy"}


def test_ml_departure_choice_honoured_only_if_it_is_ours(client, Session, seeded, monkeypatch):
    with Session() as s:
        later = Departure(tour_id=seeded["tour_id"], start_date=date.today() + timedelta(days=40), price_uah=2200, capacity=4)
        s.add(later)
        s.commit()
        later_id = later.id

    class P(EvilProvider):
        pick = None

        def recommend(self, profile, candidates, limit):
            return [Recommendation(seeded["tour_id"], 1.0, (), self.pick)]

    prov = P()
    monkeypatch.setattr(recommendations, "get_provider", lambda: prov)
    body = {"experience_level": "beginner"}
    prov.pick = later_id
    assert client.post("/api/v1/quiz/submissions", json=body).json()["items"][0]["card"]["departure_id"] == later_id
    prov.pick = seeded["departure_id"] + 9999  # unknown / not ours -> falls back to the earliest
    assert client.post("/api/v1/quiz/submissions", json=body).json()["items"][0]["card"]["departure_id"] == seeded["departure_id"]
    prov.pick = seeded["hard_tour_id"]  # a real id, but a departure of another tour -> ignored
    assert client.post("/api/v1/quiz/submissions", json=body).json()["items"][0]["card"]["departure_id"] == seeded["departure_id"]
