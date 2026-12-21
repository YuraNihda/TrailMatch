"""In-process recommendation engine backed by the Sprint 4 model (model.joblib).

* The model is loaded ONCE per process (`load_engine`, called from the FastAPI lifespan) and shared
  by all requests; scikit-learn `predict_proba` is read-only, so concurrent use is safe.
* Inference re-uses the training code from app/ml/pipeline.py: `add_features` (derived columns),
  `FEATURES` (column order) and `hard_filter` (safety/business constraints) - no re-implementation.
* One feature row per (tour, departure[, interest]): price and free seats differ per departure, so the
  engine also chooses the best departure for every tour (honoured by the service only if it is ours).
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import threading
import time
import warnings
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from app.ml import pipeline as pipeline_v1
from app.ml import pipeline_v2
from app.ml.features import (
    CATEGORY_LABEL_UA,
    CITY_LABEL_UA,
    MODEL_CATEGORIES,
    clean_for_json,
    profile_interests,
    tour_features,
    user_features,
)
from app.ml.pipeline import CAT, FEATURES, hard_filter
from app.ml.ports import (
    ANONYMOUS_PROFILE,
    Candidate,
    CandidateDeparture,
    ProviderError,
    Recommendation,
    UserProfile,
)

log = logging.getLogger("trailmatch.ml.local")

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"
DEFAULT_MODEL_PATH = ARTIFACTS_DIR / "model.joblib"
DEFAULT_METRICS_PATH = ARTIFACTS_DIR / "metrics.json"

ENGINE_NAME = "trailmatch-sklearn"
MAX_REASONS = 5

# Preference adjustment (switchable, ML_PREFERENCE_ADJUSTMENT). The Sprint 4 LogisticRegression one-hot encodes
# `interest` and `tour_category` (and the two cities) as independent columns, so it cannot represent the
# EQUALITY "interest == tour_category" / "departure_city == tour_city" - the strongest terms of the documented
# label-generating utility in pipeline.make_data (+1.7 and +0.6 in logit space). We add exactly those terms to
# the model logit, centred on their base rates (1/5 categories, 1/4 cities drawn uniformly in make_data), so the
# average score is unchanged. The raw model probability is kept in details["model_probability"].
INTEREST_MATCH_LOGIT, INTEREST_BASE_RATE = 1.7, 1 / 5
CITY_MATCH_LOGIT, CITY_BASE_RATE = 0.6, 1 / 4


@dataclass(frozen=True)
class ModelInfo:
    name: str
    version: str  # first 12 hex chars of the artifact sha256
    sha256: str
    path: str
    algorithm: str
    metrics: dict = field(default_factory=dict, compare=False, hash=False)
    load_warnings: tuple[str, ...] = ()
    loaded_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    # "v1": ratio features (model 0.1.x, pipeline.py); "v2": + 9 match features (model 0.2.x, pipeline_v2.py).
    feature_set: str = "v1"
    # Decision threshold chosen on validation (metrics.json "threshold"); None = no low-confidence fallback.
    threshold: float | None = None
    model_version: str | None = None  # semantic version from metrics.json, e.g. "0.2.0"


@dataclass(frozen=True)
class _Pair:
    candidate: Candidate
    departure: CandidateDeparture


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _fmt_uah(v: float) -> str:
    return f"{int(round(v)):,}".replace(",", " ") + " ₴"


class LocalModelRecommender:
    """RecommendationProvider implementation that runs model.joblib inside the API process."""

    name = ENGINE_NAME
    is_mock = False

    def __init__(self, model: Any, info: ModelInfo, *, preference_adjustment: bool = True) -> None:
        if not hasattr(model, "predict_proba"):
            raise ProviderError("Loaded ML artifact is not a probabilistic classifier")
        self._model = model
        self.info = info
        # v2 models learn the interest/city match themselves; adding the logit terms again would double-count.
        self.preference_adjustment = preference_adjustment and info.feature_set == "v1"
        self._pipe = pipeline_v2 if info.feature_set == "v2" else pipeline_v1
        self._features = list(self._pipe.FEATURES)

    # ------------------------------------------------------------------ loading
    @classmethod
    def from_path(
        cls,
        model_path: str | Path = DEFAULT_MODEL_PATH,
        metrics_path: str | Path | None = DEFAULT_METRICS_PATH,
        expected_sha256: str | None = None,
        *,
        preference_adjustment: bool = True,
    ) -> "LocalModelRecommender":
        path = Path(model_path)
        if not path.is_file():
            raise ProviderError(f"ML model artifact not found: {path}")
        digest = _sha256(path)
        # joblib uses pickle: only load artifacts from a trusted, operator-configured location.
        if expected_sha256 and digest.lower() != expected_sha256.lower():
            raise ProviderError("ML model artifact checksum mismatch; refusing to load")
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            model = joblib.load(path)
        # e.g. sklearn InconsistentVersionWarning: artifact pickled with another scikit-learn version.
        load_warnings = tuple(dict.fromkeys(str(w.message).split(" Use at your own risk")[0][:300] for w in caught))
        if load_warnings:
            log.warning("model.joblib loaded with %d warning(s), first: %s", len(load_warnings), load_warnings[0])

        metrics: dict = {}
        if metrics_path and Path(metrics_path).is_file():
            try:
                metrics = json.loads(Path(metrics_path).read_text(encoding="utf-8"))
            except ValueError:
                log.warning("metrics.json is not valid JSON; continuing without metrics")
        algorithm = (metrics.get("best_model") or metrics.get("selected_model")
                     or type(getattr(model, "steps", [[None, model]])[-1][1]).__name__)
        model_cols = list(getattr(model, "feature_names_in_", FEATURES))
        feature_set = "v2" if "m_interest" in model_cols else "v1"
        expected = pipeline_v2.FEATURES if feature_set == "v2" else FEATURES
        missing = [c for c in expected if c not in model_cols]
        if missing:
            raise ProviderError(f"Model does not match pipeline FEATURES (missing {missing})")
        thr = metrics.get("threshold")
        info = ModelInfo(name=ENGINE_NAME, version=digest[:12], sha256=digest, path=str(path),
                         algorithm=str(algorithm), metrics=metrics, load_warnings=load_warnings,
                         feature_set=feature_set, threshold=float(thr) if thr is not None else None,
                         model_version=metrics.get("model_version"))
        log.info("Loaded ML model %s (%s) from %s", info.version, info.algorithm, path)
        return cls(model, info, preference_adjustment=preference_adjustment)

    # ------------------------------------------------------------------ core scoring
    def _frame(self, rows: list[dict[str, Any]]) -> pd.DataFrame:
        df = pd.DataFrame(rows)
        for col in CAT:  # explicit NaN (not None) so SimpleImputer treats it as missing
            df[col] = df[col].astype(object).where(df[col].notna(), np.nan)
        return self._pipe.add_features(df)

    def _predict(self, df: pd.DataFrame) -> np.ndarray:
        try:
            return self._model.predict_proba(df[self._features])[:, 1]
        except Exception as exc:  # never leak sklearn internals to the API layer
            log.exception("ML inference failed")
            raise ProviderError("ML inference failed") from exc

    @staticmethod
    def _passes_hard_filter(df: pd.DataFrame) -> pd.Series:
        """pipeline.hard_filter with 'no preference' semantics: a missing budget is not a constraint."""
        f = df.copy()
        f["budget_uah"] = f["budget_uah"].fillna(np.inf)
        f["overnight_preference"] = f["overnight_preference"].fillna("any")
        return hard_filter(f).astype(bool)

    def _adjust(self, p: float, interests: tuple[str, ...], user_city: str | None, f: dict[str, Any]) -> tuple[float, float]:
        """Returns (final score, logit adjustment). See INTEREST_MATCH_LOGIT above."""
        if not self.preference_adjustment:
            return p, 0.0
        adj = 0.0
        if interests:
            adj += INTEREST_MATCH_LOGIT * (float(f.get("tour_category") in interests) - INTEREST_BASE_RATE)
        if user_city and f.get("tour_city"):
            adj += CITY_MATCH_LOGIT * (float(f["tour_city"] == user_city) - CITY_BASE_RATE)
        q = min(max(p, 1e-9), 1 - 1e-9)
        return 1.0 / (1.0 + math.exp(-(math.log(q / (1 - q)) + adj))), adj

    def score(
        self,
        profile: UserProfile,
        candidates: list[Candidate],
        *,
        respect_dates: bool = True,
        enforce_hard_filter: bool = True,
    ) -> list[Recommendation]:
        """Score every (tour, departure) pair and keep the best departure per tour, sorted by score."""
        user = user_features(profile)
        interests = profile_interests(profile)
        # Several interests -> best match counts (max); no interest -> neutral average over all categories.
        interest_list = interests or MODEL_CATEGORIES
        aggregate = "max" if interests else "mean"

        pairs: list[_Pair] = []
        rows: list[dict[str, Any]] = []
        owners: list[int] = []
        for c in candidates:
            for d in c.departures:
                if d.status != "open":
                    continue
                if respect_dates and profile.date_from and profile.date_to and \
                        not (profile.date_from <= d.start_date <= profile.date_to):
                    continue
                tf = tour_features(c, d)
                base = {**user, **tf}
                if base["departure_city"] is None:  # no stated start city -> treat every start city as fine
                    base["departure_city"] = tf["tour_city"]
                pairs.append(_Pair(c, d))
                for interest in interest_list:
                    rows.append({**base, "interest": interest})
                    owners.append(len(pairs) - 1)
        if not rows:
            return []

        t0 = time.perf_counter()
        df = self._frame(rows)
        proba = self._predict(df)
        passed = self._passes_hard_filter(df).to_numpy()
        log.debug("scored %d rows in %.1f ms", len(rows), (time.perf_counter() - t0) * 1000)

        owners_arr = np.asarray(owners)
        best: dict[int, tuple[float, int, int, float, float]] = {}  # tour_id -> (score, pair, row, raw p, adj)
        for pi, pair in enumerate(pairs):
            idx = np.flatnonzero(owners_arr == pi)
            if enforce_hard_filter and not passed[idx[0]]:
                continue
            p_rows = proba[idx]
            raw = float(p_rows.max() if aggregate == "max" else p_rows.mean())
            row_idx = int(idx[int(np.argmax(p_rows))])
            p, adj = self._adjust(raw, interests, user["departure_city"], df.loc[row_idx].to_dict())
            tid = pair.candidate.tour_id
            cur = best.get(tid)
            if cur is None or p > cur[0] + 1e-12 or (
                    abs(p - cur[0]) <= 1e-12 and pair.departure.start_date < pairs[cur[1]].departure.start_date):
                best[tid] = (p, pi, row_idx, raw, adj)

        recs: list[Recommendation] = []
        for tid, (p, pi, ri, raw, adj) in best.items():
            pair = pairs[pi]
            feats = clean_for_json(df.loc[ri, self._features].to_dict())
            interest_scores = {
                str(df.at[i, "interest"]): round(float(proba[i]), 4)
                for i in np.flatnonzero(owners_arr == pi)
            }
            recs.append(Recommendation(
                tour_id=tid,
                score=round(p, 4) if math.isfinite(p) else 0.0,
                reasons=self._explain(profile, interests, feats, pair),
                departure_id=pair.departure.departure_id,
                details={
                    "features": feats,
                    "probability": round(p, 6),
                    "model_probability": round(raw, 6),
                    "preference_logit_adjustment": round(adj, 4),
                    "aggregation": aggregate,
                    "interest_scores": interest_scores,
                    "hard_filter_passed": bool(passed[ri]),
                    "model_version": self.info.version,
                },
            ))
        recs.sort(key=lambda r: (-r.score, r.tour_id))
        return recs

    # ------------------------------------------------------------------ explanations (T-06)
    @staticmethod
    def _explain(profile: UserProfile, interests: tuple[str, ...], f: dict[str, Any], pair: _Pair) -> tuple[str, ...]:
        out: list[str] = []
        cat = f.get("tour_category")
        if cat and cat in interests:
            out.append(f"Відповідає вашому інтересу: {CATEGORY_LABEL_UA.get(cat, cat)}")
        if profile.budget_max_uah:
            out.append(f"У межах бюджету: {_fmt_uah(f['tour_price_uah'])} з {_fmt_uah(profile.budget_max_uah)}")
        if profile.departure_city and f.get("tour_city") and f.get("departure_city") == f.get("tour_city"):
            out.append(f"Старт з вашого міста: {CITY_LABEL_UA.get(f['tour_city'], f['tour_city'])}")
        if profile.duration_days and abs(int(f["tour_days"]) - profile.duration_days) <= 1:
            out.append(f"Тривалість {int(f['tour_days'])} дн. — близько до бажаних {profile.duration_days}")
        if profile.max_distance_km and f.get("tour_distance_km") is not None \
                and f["tour_distance_km"] <= profile.max_distance_km:
            out.append(f"Дистанція {int(f['tour_distance_km'])} км — у межах ваших {profile.max_distance_km} км")
        if f["tour_difficulty"] <= f["experience"]:
            out.append("Складність відповідає вашому досвіду")
        seats = int(f["available_seats"])
        out.append(f"Вільних місць на {pair.departure.start_date:%d.%m}: {seats}")
        return tuple(out[:MAX_REASONS])

    # ------------------------------------------------------------------ provider interface
    def recommend(self, profile: UserProfile, candidates: list[Candidate], limit: int) -> list[Recommendation]:
        return self.score(profile, candidates)[:limit]

    def similar(self, tour_id: int, candidates: list[Candidate], limit: int) -> list[Recommendation]:
        ref = next((c for c in candidates if c.tour_id == tour_id), None)
        if ref is None:
            return []
        # The reference tour becomes a pseudo-profile; experience stays conservative (anonymous traffic).
        pseudo = UserProfile(
            experience_level=ANONYMOUS_PROFILE.experience_level,
            interests=(ref.category,) if ref.category else (),
            duration_days=ref.duration_days,
            max_distance_km=ref.distance_km,
            departure_city=ref.departure_city,
        )
        others = [c for c in candidates if c.tour_id != tour_id]
        recs = self.score(pseudo, others, respect_dates=False)
        label = f"Схоже на «{ref.title}»" if ref.title else "Схожий маршрут"
        return [Recommendation(r.tour_id, r.score, (label, *r.reasons)[:MAX_REASONS], r.departure_id, r.details)
                for r in recs[:limit]]

    def popular(self, candidates: list[Candidate], limit: int) -> list[Recommendation]:
        """Neutral model score blended with social proof (ratings, confirmed bookings)."""
        by_id = {c.tour_id: c for c in candidates}
        out: list[Recommendation] = []
        for r in self.score(ANONYMOUS_PROFILE, candidates, respect_dates=False):
            c = by_id[r.tour_id]
            rating = (c.avg_rating / 5.0) if c.avg_rating else 0.6
            demand = min(c.bookings_count / 20.0, 1.0)
            blended = round(0.6 * r.score + 0.25 * rating + 0.15 * demand, 4)
            reasons = []
            if c.avg_rating:
                reasons.append(f"Рейтинг {c.avg_rating:.1f} з 5 ({c.reviews_count} відгуків)")
            if c.bookings_count:
                reasons.append(f"Вже обрали {c.bookings_count} мандрівників")
            details = dict(r.details or {}, blend={"model": r.score, "rating": round(rating, 4), "demand": round(demand, 4)})
            out.append(Recommendation(r.tour_id, blended, tuple(reasons) + r.reasons[:2], r.departure_id, details))
        out.sort(key=lambda r: (-r.score, r.tour_id))
        return out[:limit]


# ---------------------------------------------------------------------- process-wide singleton
_engine: LocalModelRecommender | None = None
_lock = threading.Lock()


def load_engine(
    model_path: str | Path = DEFAULT_MODEL_PATH,
    metrics_path: str | Path | None = DEFAULT_METRICS_PATH,
    expected_sha256: str | None = None,
    preference_adjustment: bool = True,
) -> LocalModelRecommender:
    """Idempotent: the artifact is read from disk only once per process."""
    global _engine
    if _engine is not None:
        return _engine
    with _lock:
        if _engine is None:
            _engine = LocalModelRecommender.from_path(model_path, metrics_path, expected_sha256,
                                                      preference_adjustment=preference_adjustment)
    return _engine


def get_loaded_engine() -> LocalModelRecommender | None:
    return _engine


def reset_engine() -> None:
    """Tests only."""
    global _engine
    with _lock:
        _engine = None
