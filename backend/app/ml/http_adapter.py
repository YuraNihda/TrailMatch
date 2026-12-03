"""HTTP adapter: RecommendationProvider -> TrailMatch-ML service (separate container)."""
import logging
import time
import uuid

import httpx

from app.ml import wire
from app.ml.ports import ANONYMOUS_PROFILE, Candidate, ProviderError, Recommendation, UserProfile

log = logging.getLogger("trailmatch.ml")


class HttpRecommender:
    name = "trailmatch-ml"
    is_mock = False

    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        api_key_header: str = "X-API-Key",
        timeout: float = 3.0,
        retries: int = 2,
        backoff: float = 0.2,
        transport: httpx.BaseTransport | None = None,  # tests inject httpx.MockTransport
    ) -> None:
        self._client = httpx.Client(
            base_url=base_url.rstrip("/"), timeout=timeout, transport=transport,
            headers={api_key_header: api_key},
        )
        self._retries = retries
        self._backoff = backoff

    def close(self) -> None:
        self._client.close()

    # -- provider interface -------------------------------------------------
    def recommend(self, profile: UserProfile, candidates: list[Candidate], limit: int) -> list[Recommendation]:
        if not candidates:
            return []
        body = self._post(wire.PATH_RECOMMEND, wire.recommend_request(profile, candidates, limit))
        return wire.parse_items(body, {c.tour_id for c in candidates})

    def similar(self, tour_id: int, candidates: list[Candidate], limit: int) -> list[Recommendation]:
        if not any(c.tour_id == tour_id for c in candidates):
            return []  # the engine needs the reference tour among the candidates
        body = self._post(wire.PATH_SIMILAR, wire.similar_request(tour_id, ANONYMOUS_PROFILE, candidates, limit))
        return wire.parse_items(body, {c.tour_id for c in candidates})

    def popular(self, candidates: list[Candidate], limit: int) -> list[Recommendation]:
        if not candidates:
            return []
        body = self._post(wire.PATH_POPULAR, wire.popular_request(candidates, limit))
        return wire.parse_items(body, {c.tour_id for c in candidates})

    # -- transport ----------------------------------------------------------
    def _post(self, path: str, payload: dict) -> object:
        """Idempotent calls: retry transport errors, 429 and 5xx; never retry other 4xx."""
        request_id = uuid.uuid4().hex
        last = "unknown error"
        for attempt in range(self._retries + 1):
            try:
                resp = self._client.post(path, json=payload, headers={"X-Request-ID": request_id})
            except httpx.TransportError as exc:  # includes timeouts
                last = type(exc).__name__
            else:
                if resp.status_code == 200:
                    try:
                        return resp.json()
                    except ValueError as exc:
                        raise ProviderError("ML service returned invalid JSON") from exc
                last = f"HTTP {resp.status_code}: {resp.text[:2000]}"
                if resp.status_code != 429 and resp.status_code < 500:
                    log.warning("ML %s failed: %s request_id=%s", path, last, request_id)
                    raise ProviderError(f"ML service rejected the request ({last})")
            if attempt < self._retries:
                time.sleep(self._backoff * (2**attempt))
        log.warning("ML %s unavailable: %s request_id=%s", path, last, request_id)
        raise ProviderError(f"ML service unavailable ({last})")
