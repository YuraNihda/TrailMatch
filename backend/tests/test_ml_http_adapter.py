import json
from datetime import date

import httpx
import pytest

from app.ml import wire
from app.ml.http_adapter import HttpRecommender
from app.ml.ports import Candidate, CandidateDeparture, ProviderError, UserProfile


def _cand(i, difficulty="easy"):
    dep = CandidateDeparture(100 + i, date(2030, 1, 1), 1500, 4)
    return Candidate(i, difficulty, "Gorgany", 1500, ("lake",), f"Tour {i}", "desc", (dep,))


def _adapter(handler, retries=2):
    return HttpRecommender("http://ml:8001", "secret", retries=retries, backoff=0,
                           transport=httpx.MockTransport(handler))


def test_request_uses_string_ids_api_key_and_no_personal_data():
    seen = {}

    def handler(req: httpx.Request):
        seen["key"] = req.headers["X-API-Key"]
        seen["rid"] = req.headers["X-Request-ID"]
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json={"items": [{"tour_id": "1", "score": 0.9, "reasons": ["r"]}]})

    out = _adapter(handler).recommend(UserProfile("beginner", 3000, {"q1": "a"}), [_cand(1)], 6)
    assert seen["key"] == "secret" and seen["rid"]
    tour = seen["body"]["tours"][0]
    assert tour["id"] == "1" and tour["departures"][0]["id"] == "101"
    assert tour["departures"][0]["seats_available"] == 4
    assert "email" not in json.dumps(seen["body"])
    assert [(r.tour_id, r.score, r.reasons) for r in out] == [(1, 0.9, ("r",))]


def test_response_is_untrusted_unknown_and_bad_items_dropped():
    body = {"items": [
        {"tour_id": "1", "score": 1.0}, {"tour_id": "999", "score": 5.0},
        {"tour_id": "abc", "score": 1.0}, {"tour_id": "1", "score": float("nan")},
        "junk", {"tour_id": "1", "score": 0.5, "reasons": ["x" * 1000]},
    ]}
    out = wire.parse_items(body, {1})
    assert {r.tour_id for r in out} == {1} and len(out) == 2
    assert all(len(r) <= wire.MAX_REASON_LEN for rec in out for r in rec.reasons)


@pytest.mark.parametrize("body", [[], {"items": "x"}, {}])
def test_malformed_response_raises(body):
    with pytest.raises(ProviderError):
        wire.parse_items(body, {1})


def test_server_errors_are_retried_then_raise():
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(503)

    with pytest.raises(ProviderError):
        _adapter(handler, retries=2).popular([_cand(1)], 3)
    assert len(calls) == 3


def test_client_errors_are_not_retried():
    calls = []

    def handler(req):
        calls.append(1)
        return httpx.Response(422)

    with pytest.raises(ProviderError):
        _adapter(handler).popular([_cand(1)], 3)
    assert len(calls) == 1


def test_timeout_becomes_provider_error():
    def handler(req):
        raise httpx.ReadTimeout("slow")

    with pytest.raises(ProviderError):
        _adapter(handler, retries=1).recommend(UserProfile("advanced"), [_cand(1)], 3)


def test_similar_needs_reference_among_candidates_and_skips_http_when_empty():
    def handler(req):
        raise AssertionError("must not call ML")

    assert _adapter(handler).similar(1, [_cand(2)], 3) == []
    assert _adapter(handler).recommend(UserProfile("advanced"), [], 3) == []
