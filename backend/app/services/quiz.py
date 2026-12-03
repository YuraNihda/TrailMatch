"""Quiz answers -> typed UserProfile.

Questions live in the DB (imported from a file). Each has a semantic `key` and a `kind`.
Reserved keys `experience` and `budget` are carried by the dedicated API fields
(experience_level, budget_max_uah); the others arrive in `answers` keyed by question key
(or by question id for legacy questions without a key). Wire encoding of answers (all strings):
  choice        -> the option value
  multi_choice  -> comma-separated option values
  number        -> positive integer
  date_range    -> "YYYY-MM-DD/YYYY-MM-DD" (or a single date)
  text          -> free text, <= 100 chars
"""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleViolation
from app.ml.ports import UserProfile
from app.models import QuizQuestion

CORE_KEYS = {"experience", "budget"}
KINDS = {"choice", "multi_choice", "number", "date_range", "text"}
MAX_TEXT = 100


def _bad(label: str, why: str) -> BusinessRuleViolation:
    return BusinessRuleViolation(f"Invalid answer for '{label}': {why}")


def _parse_one(q: QuizQuestion, raw: str):
    label = q.key or str(q.id)
    raw = raw.strip()
    if q.kind == "choice":
        if raw not in {o["value"] for o in q.options}:
            raise _bad(label, "not one of the options")
        return raw
    if q.kind == "multi_choice":
        vals = [v.strip() for v in raw.split(",") if v.strip()]
        allowed = {o["value"] for o in q.options}
        if not vals or len(vals) > 20 or any(v not in allowed for v in vals):
            raise _bad(label, "not among the options")
        return tuple(dict.fromkeys(vals))
    if q.kind == "number":
        if not raw.isdigit() or not (0 < int(raw) <= 1_000_000):
            raise _bad(label, "must be a positive integer")
        return int(raw)
    if q.kind == "date_range":
        a, _, b = raw.partition("/")
        try:
            d1, d2 = date.fromisoformat(a), date.fromisoformat(b or a)
        except ValueError as exc:
            raise _bad(label, "use YYYY-MM-DD/YYYY-MM-DD") from exc
        if d2 < d1:
            raise _bad(label, "end date is before start date")
        return (d1, d2)
    if not raw or len(raw) > MAX_TEXT:
        raise _bad(label, f"text of 1-{MAX_TEXT} characters expected")
    return raw


def build_profile(db: Session, experience_level: str, budget: int | None, answers: dict[str, str]) -> UserProfile:
    """Validates answers against the DB questions and returns the typed profile (raises 422 on bad input)."""
    questions = db.scalars(select(QuizQuestion)).all()
    by_ref = {str(q.id): q for q in questions} | {q.key: q for q in questions if q.key}
    parsed: dict[str, object] = {}
    for ref, raw in answers.items():
        q = by_ref.get(ref)
        if q is None:
            raise BusinessRuleViolation(f"Unknown question {ref}")
        if q.key in CORE_KEYS:
            continue  # carried by experience_level / budget_max_uah
        parsed[q.key or f"q{q.id}"] = _parse_one(q, raw)

    dates = parsed.get("travel_dates")
    return UserProfile(
        experience_level=experience_level, budget_max_uah=budget, answers=dict(answers),
        departure_city=parsed.get("departure_city") if isinstance(parsed.get("departure_city"), str) else None,
        date_from=dates[0] if dates else None, date_to=dates[1] if dates else None,
        duration_days=parsed.get("duration_days") if isinstance(parsed.get("duration_days"), int) else None,
        interests=parsed.get("interests") if isinstance(parsed.get("interests"), tuple) else (),
        accommodation=parsed.get("accommodation") if isinstance(parsed.get("accommodation"), str) else None,
        group_size=parsed["group_size"] if isinstance(parsed.get("group_size"), int) else 1,
        max_distance_km=parsed["max_distance_km"] if isinstance(parsed.get("max_distance_km"), int) else None,
    )
