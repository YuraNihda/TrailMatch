"""Contract tests of the recommendation module (model card v0.2, section "Контракт"). Test plan layer "Сервіс".
TC IDs in test names link to the test-case sheet (TC-SRV-01 ... TC-SRV-09)."""
import time
import warnings
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
from app.ml import wire
from app.ml.local_engine import ARTIFACTS_DIR, LocalModelRecommender
from app.ml.ports import (
    Candidate,
    CandidateDeparture,
    ProviderError,
    Recommendation,
    UserProfile,
)
from app.services import recommendations

V02 = ARTIFACTS_DIR / "v0.2" / "model.joblib"
V02_METRICS = ARTIFACTS_DIR / "v0.2" / "metrics.json"
QUIZ = "/api/v1/quiz/submissions"


@pytest.fixture(scope="module")
def v02():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return LocalModelRecommender.from_path(V02, V02_METRICS)


@pytest.fixture()
def use(monkeypatch):
    def _set(provider):
        monkeypatch.setattr(recommendations, "get_provider", lambda: provider)
        return provider
    return _set


def test_response_schema_and_value_ranges_TC_SRV_01(client, seeded, use, v02):
    use(v02)
    r = client.post(QUIZ, json={"experience_level": "advanced", "budget_max_uah": 9000})
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) >= {"source", "is_mock", "items", "model_version", "fallback"}
    assert body["source"] == "trailmatch-sklearn" and body["is_mock"] is False
    assert body["model_version"] == v02.info.version and len(body["items"]) <= recommendations.LIMIT
    for item in body["items"]:
        assert 0.0 <= item["score"] <= 1.0
        assert 1 <= len(item["reasons"]) <= 5 and all(isinstance(x, str) and x for x in item["reasons"])
        assert {"tour_id", "departure_id", "difficulty"} <= set(item["card"])


class _Down:
    name, is_mock = "down", False

    def recommend(self, *a):
        raise ProviderError("timeout")

    similar = popular = recommend


def test_model_unavailable_returns_503_TC_SRV_02(client, seeded, use):
    use(_Down())
    r = client.post(QUIZ, json={"experience_level": "beginner"})
    assert r.status_code == 503
    assert "unavailable" in r.text.lower()
    assert client.get(f"/api/v1/tours/{seeded['tour_id']}").status_code == 200  # rest of the site still works


@pytest.mark.parametrize("body", [{"experience_level": "expert"}, {},
                                  {"experience_level": "beginner", "budget_max_uah": -5}])
def test_invalid_input_returns_422_TC_SRV_03(client, seeded, use, v02, body):
    use(v02)
    assert client.post(QUIZ, json=body).status_code == 422


class _Unsure:
    """Model that is never confident: every score is below its threshold."""
    name, is_mock = "unsure", False
    info = SimpleNamespace(name="unsure", threshold=0.99, version="unsure-1", sha256="0" * 64, algorithm="stub",
                           metrics={}, path="stub")

    def recommend(self, profile, candidates, limit):
        return [Recommendation(c.tour_id, 0.4, ("stub",)) for c in candidates][:limit]

    def popular(self, candidates, limit):
        return [Recommendation(c.tour_id, 0.4, ("Популярний тур",)) for c in candidates][:limit]

    def similar(self, tour_id, candidates, limit):
        return []


def test_low_confidence_falls_back_to_popular_TC_SRV_04(client, seeded, use):
    use(_Unsure())
    r = client.post(QUIZ, json={"experience_level": "beginner"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["fallback"] == "low_confidence"
    assert body["items"] and {i["card"]["difficulty"] for i in body["items"]} == {"easy"}  # safety kept


def test_confident_items_are_above_threshold_TC_SRV_05(client, seeded, use, v02):
    use(v02)
    body = client.post(QUIZ, json={"experience_level": "advanced", "budget_max_uah": 9000}).json()
    assert body["fallback"] in (None, "low_confidence")
    if body["items"] and body["fallback"] is None:
        assert min(i["score"] for i in body["items"]) >= v02.info.threshold


def test_v02_artifact_matches_contract_TC_SRV_06(v02):
    info = v02.info
    assert info.feature_set == "v2" and info.model_version == "0.2.0"
    assert info.threshold == pytest.approx(0.32, abs=0.005)
    assert v02.preference_adjustment is False  # match terms are learned, not added by hand
    # The backend copy of the training code must not drift from the ML copy (training/serving skew).
    root = Path(__file__).resolve().parents[2]
    backend_body = (root / "backend/app/ml/pipeline_v2.py").read_text(encoding="utf-8").splitlines()[3:]
    ml_body = (root / "ml/src/pipeline_v2.py").read_text(encoding="utf-8").splitlines()
    assert backend_body == ml_body


def _cands(n=10):
    out = []
    for i in range(1, n + 1):
        deps = tuple(CandidateDeparture(100 * i + k, date(2031, 1, 1 + k), 1500 + 100 * k, 6) for k in range(6))
        out.append(Candidate(i, "easy", "Gorgany", 1500, (), f"T{i}", "", deps, "lakes", "Lviv", "any", 2,
                             distance_km=12, elevation_gain_m=600))
    return out


def test_latency_p95_under_300ms_for_60_rows_TC_SRV_07(v02):
    """NFR-01: 10 tours x 6 departures = 60 scored rows; p95 over 30 calls <= 300 ms on CPU."""
    profile = UserProfile("intermediate", 4000, interests=("lakes",), departure_city="Lviv", duration_days=2)
    cands = _cands()
    times = []
    for _ in range(30):
        t0 = time.perf_counter()
        v02.recommend(profile, cands, 6)
        times.append((time.perf_counter() - t0) * 1000)
    times.sort()
    assert times[int(0.95 * len(times)) - 1] <= 300


def test_wire_accepts_contract_name_and_optional_departure_TC_SRV_08():
    out = wire.parse_items({"recommendations": [{"tour_id": "1", "score": 0.7}]}, {1})
    assert [(r.tour_id, r.departure_id) for r in out] == [(1, None)]
    legacy = wire.parse_items({"items": [{"tour_id": "1", "score": 0.7, "departure_id": "101"}]}, {1})
    assert legacy[0].departure_id == 101


def test_unknown_tour_from_model_never_reaches_client_TC_SRV_09(client, seeded, use):
    class Rogue(_Unsure):
        info = SimpleNamespace(name="rogue", threshold=None, version="rogue", sha256="1" * 64, algorithm="stub", metrics={},
                               path="stub")

        def recommend(self, profile, candidates, limit):
            return [Recommendation(999_999, 0.99, ("x",)), Recommendation(candidates[0].tour_id, 0.9, ("ok",))]

    use(Rogue())
    ids = [i["card"]["tour_id"] for i in client.post(QUIZ, json={"experience_level": "advanced"}).json()["items"]]
    assert 999_999 not in ids and len(ids) == 1


@pytest.mark.parametrize(("budget", "status"), [(1, 200), (0, 422), (1_000_000, 200), (1_000_001, 422)])
def test_budget_boundaries_TC_APP_05(client, seeded, use, v02, budget, status):
    """Boundary values of budget_max_uah (gt=0, le=1_000_000): just inside -> 200, just outside -> 422."""
    use(v02)
    r = client.post(QUIZ, json={"experience_level": "intermediate", "budget_max_uah": budget})
    assert r.status_code == status, r.text


@pytest.mark.xfail(reason="BUG-05: prediction logging is not best-effort for providers without full ModelInfo",
                   strict=True)
def test_logging_failure_never_breaks_response_TC_SRV_10(client, seeded, use):
    class NoName(_Unsure):
        info = SimpleNamespace(threshold=None, version="x", sha256="2" * 64)  # no name/algorithm/metrics/path

        def recommend(self, profile, candidates, limit):
            return [Recommendation(candidates[0].tour_id, 0.9, ("ok",))]

    use(NoName())
    assert client.post(QUIZ, json={"experience_level": "advanced"}).status_code == 200
