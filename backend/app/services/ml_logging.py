"""Persistence of ML inference: model registry + prediction logs + user preferences.

Logging is best-effort: a failure here is logged and rolled back, never surfaced to the client.
"""
from __future__ import annotations

import logging
import uuid

from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.ml.features import (
    normalize_overnight,
    profile_interests,
    user_features,
)
from app.ml.ports import Recommendation, RecommendationProvider, UserProfile
from app.models import MlModelVersion, MlPredictionItem, MlPredictionLog, User, UserPreference

log = logging.getLogger("trailmatch.ml.logging")


def _model_version_id(db: Session, provider: RecommendationProvider) -> int | None:
    info = getattr(provider, "info", None)  # only the local engine exposes ModelInfo
    if info is None:
        return None
    row = db.scalar(select(MlModelVersion).where(MlModelVersion.sha256 == info.sha256))
    if row is None:
        row = MlModelVersion(name=info.name, version=info.version, sha256=info.sha256, algorithm=info.algorithm,
                             metrics=info.metrics, artifact_path=info.path)
        db.add(row)
        db.flush()
    return row.id


def profile_snapshot(profile: UserProfile) -> dict:
    """Model-facing view of the quiz profile: no email, name or free-form answers."""
    feats = {k: (None if isinstance(v, float) and v != v else v) for k, v in user_features(profile).items()}
    feats.update({
        "experience_level": profile.experience_level,
        "interests": list(profile_interests(profile)),
        "travel_date_from": profile.date_from.isoformat() if profile.date_from else None,
        "travel_date_to": profile.date_to.isoformat() if profile.date_to else None,
    })
    return feats


def log_predictions(
    db: Session,
    *,
    kind: str,
    provider: RecommendationProvider,
    recs: list[Recommendation],
    candidates_count: int,
    latency_ms: float,
    profile: UserProfile | None = None,
    user: User | None = None,
    reference_tour_id: int | None = None,
) -> uuid.UUID | None:
    if not get_settings().ml_log_predictions:
        return None
    try:
        entry = MlPredictionLog(
            request_id=uuid.uuid4(), kind=kind, provider=provider.name, is_mock=provider.is_mock,
            model_version_id=_model_version_id(db, provider),
            # T-07: link the log to a user only with personalisation consent; otherwise it stays anonymous.
            user_id=user.id if user is not None and user.personalization_consent else None,
            reference_tour_id=reference_tour_id,
            input_features=profile_snapshot(profile) if profile else {},
            candidates_count=candidates_count, results_count=len(recs), latency_ms=round(latency_ms, 2),
        )
        entry.items = [
            MlPredictionItem(rank=i, tour_id=r.tour_id, departure_id=r.departure_id, score=float(r.score),
                             reasons=list(r.reasons), features=(r.details or {}).get("features"))
            for i, r in enumerate(recs, start=1)
        ]
        db.add(entry)
        db.commit()
        return entry.request_id
    except SQLAlchemyError:
        db.rollback()
        log.exception("Could not persist ML prediction log (kind=%s)", kind)
        return None


def upsert_preferences(db: Session, user: User, profile: UserProfile) -> UserPreference:
    """Stores the structured quiz profile of a consenting user (caller commits)."""
    pref = db.get(UserPreference, user.id) or UserPreference(user_id=user.id)
    pref.experience_level = profile.experience_level
    pref.budget_max_uah = profile.budget_max_uah
    pref.duration_days = profile.duration_days
    pref.max_distance_km = profile.max_distance_km
    pref.group_size = profile.group_size
    pref.interests = list(profile_interests(profile))
    pref.departure_city = profile.departure_city
    pref.overnight_preference = normalize_overnight(profile.accommodation)
    pref.travel_date_from = profile.date_from
    pref.travel_date_to = profile.date_to
    db.add(pref)
    return pref


def forget_user(db: Session, user: User) -> None:
    """Consent withdrawn (T-07): drop stored preferences and unlink prediction logs (caller commits)."""
    pref = db.get(UserPreference, user.id)
    if pref is not None:
        db.delete(pref)
    db.execute(update(MlPredictionLog).where(MlPredictionLog.user_id == user.id).values(user_id=None))

