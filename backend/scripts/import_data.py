"""Import users, guides, tours (+departures) and quiz questions from one JSON file.

    python scripts/import_data.py data/sample_data.json --dry-run
    python scripts/import_data.py data/real_data.json
    python scripts/import_data.py data/real_data.json --yes      # required when ENVIRONMENT=production

* Idempotent upsert. Keys: user = email, guide = name, tour = slug, departure = (tour, start_date),
  quiz question = position. Run it again after editing the file.
* All-or-nothing: the file is validated first, the DB write is one transaction.
* Passwords are only used for NEW users and are hashed; existing users keep their password.
  Do not commit a file with real passwords (data/*.json is in .gitignore except sample_data.json).
* Quiz questions have a `key` (experience, budget, departure_city, travel_dates, duration_days,
  interests, accommodation, group_size) and a `kind` (choice, multi_choice, number, date_range, text).
* Tours/guides/questions are never deleted by this script.
"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

QUIZ_KINDS = {"choice", "multi_choice", "number", "date_range", "text"}
QUIZ_KEYS = {"experience", "budget", "departure_city", "travel_dates", "duration_days", "interests",
             "accommodation", "group_size", "max_distance_km"}
KEY_KINDS = {"experience": {"choice"}, "budget": {"number"}, "departure_city": {"choice", "text"},
             "travel_dates": {"date_range"}, "duration_days": {"number"}, "interests": {"multi_choice"},
             "accommodation": {"choice", "text"}, "group_size": {"number"},
             "max_distance_km": {"number"}}
LEVELS = {"beginner", "intermediate", "advanced"}
ROLES = {"tourist", "guide", "manager", "admin"}
DIFFICULTIES = {"easy", "moderate", "hard"}
TOUR_STATUSES = {"draft", "published", "closed"}
DEP_STATUSES = {"open", "cancelled"}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validate(data: object) -> list[str]:
    """Pure function (stdlib only): returns a list of human-readable errors."""
    err: list[str] = []
    if not isinstance(data, dict):
        return ["Top level must be a JSON object"]
    unknown = set(data) - {"users", "guides", "tours", "quiz"}
    if unknown:
        err.append(f"Unknown top-level keys: {sorted(unknown)}")

    def section(name):
        v = data.get(name, [])
        if not isinstance(v, list):
            err.append(f"'{name}' must be a list")
            return []
        return [x for x in v if isinstance(x, dict)] if all(isinstance(x, dict) for x in v) else \
            (err.append(f"'{name}' must contain objects") or [])

    def unique(items, key, label):
        seen = set()
        for it in items:
            k = it.get(key)
            if k in seen:
                err.append(f"{label}: duplicate {key} {k!r}")
            seen.add(k)
        return seen

    users, guides, tours, quiz = (section(n) for n in ("users", "guides", "tours", "quiz"))

    for i, u in enumerate(users):
        w = f"users[{i}] {u.get('email')!r}"
        if not EMAIL_RE.match(str(u.get("email", ""))): err.append(f"{w}: invalid email")
        if not str(u.get("full_name", "")).strip(): err.append(f"{w}: full_name required")
        if u.get("role", "tourist") not in ROLES: err.append(f"{w}: role must be one of {sorted(ROLES)}")
        pw = u.get("password")
        if pw is not None and not (10 <= len(str(pw)) <= 128): err.append(f"{w}: password must be 10-128 chars")
    unique(users, "email", "users")

    for i, g in enumerate(guides):
        w = f"guides[{i}] {g.get('name')!r}"
        if not str(g.get("name", "")).strip(): err.append(f"{w}: name required")
        if g.get("photo_url") and not str(g["photo_url"]).startswith("https://"): err.append(f"{w}: photo_url must be https")
        if g.get("experience_years") is not None and not (isinstance(g["experience_years"], int) and g["experience_years"] >= 0):
            err.append(f"{w}: experience_years must be an integer >= 0")
    guide_names = unique(guides, "name", "guides")

    for i, t in enumerate(tours):
        w = f"tours[{i}] {t.get('slug')!r}"
        for k in ("category", "departure_city", "accommodation"):
            if t.get(k) is not None and not str(t[k]).strip(): err.append(f"{w}: {k} must not be empty")
        for k in ("slug", "title", "region"):
            if not str(t.get(k, "")).strip(): err.append(f"{w}: {k} required")
        if t.get("slug") and not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(t["slug"])): err.append(f"{w}: slug must be kebab-case a-z0-9")
        if t.get("difficulty") not in DIFFICULTIES: err.append(f"{w}: difficulty must be one of {sorted(DIFFICULTIES)}")
        if t.get("status", "published") not in TOUR_STATUSES: err.append(f"{w}: status must be one of {sorted(TOUR_STATUSES)}")
        if not (isinstance(t.get("duration_days"), int) and t["duration_days"] > 0): err.append(f"{w}: duration_days must be an integer > 0")
        for k in ("distance_km", "elevation_gain_m", "max_altitude_m"):
            if t.get(k) is not None and not isinstance(t[k], int): err.append(f"{w}: {k} must be an integer")
        if t.get("difficulty_score") is not None and t["difficulty_score"] not in (1, 2, 3, 4, 5):
            err.append(f"{w}: difficulty_score must be an integer 1..5")
        for k in ("tags", "included", "checklist", "photo_urls", "program"):
            if k in t and not isinstance(t[k], list): err.append(f"{w}: {k} must be a list")
        for u_ in t.get("photo_urls", []) if isinstance(t.get("photo_urls"), list) else []:
            if not str(u_).startswith("https://"): err.append(f"{w}: photo_urls must be https")
        for d_ in t.get("program", []) if isinstance(t.get("program"), list) else []:
            if not (isinstance(d_, dict) and isinstance(d_.get("day"), int) and d_.get("title")):
                err.append(f"{w}: each program item needs integer 'day' and 'title'")
        deps = t.get("departures", [])
        if not isinstance(deps, list):
            err.append(f"{w}: departures must be a list"); deps = []
        starts = set()
        for j, d in enumerate(deps):
            dw = f"{w} departures[{j}]"
            if not isinstance(d, dict): err.append(f"{dw}: must be an object"); continue
            try:
                sd = date.fromisoformat(str(d.get("start_date")))
                if sd in starts: err.append(f"{dw}: duplicate start_date {sd}")
                starts.add(sd)
            except ValueError:
                err.append(f"{dw}: start_date must be YYYY-MM-DD")
            if not (isinstance(d.get("price_uah"), int) and d["price_uah"] > 0): err.append(f"{dw}: price_uah must be an integer > 0")
            if not (isinstance(d.get("capacity"), int) and d["capacity"] > 0): err.append(f"{dw}: capacity must be an integer > 0")
            if d.get("status", "open") not in DEP_STATUSES: err.append(f"{dw}: status must be one of {sorted(DEP_STATUSES)}")
            if d.get("guide") and d["guide"] not in guide_names:
                err.append(f"{dw}: guide {d['guide']!r} is not listed in 'guides' (existing DB guides are checked at import)")
    unique(tours, "slug", "tours")

    for i, q in enumerate(quiz):
        w = f"quiz[{i}]"
        if not (isinstance(q.get("position"), int) and q["position"] > 0): err.append(f"{w}: position must be an integer > 0")
        if not str(q.get("text", "")).strip() or len(str(q.get("text", ""))) > 300: err.append(f"{w}: text required (<= 300 chars)")
        kind = q.get("kind", "choice")
        if kind not in QUIZ_KINDS: err.append(f"{w}: kind must be one of {sorted(QUIZ_KINDS)}")
        if q.get("key") is not None and q["key"] not in QUIZ_KEYS: err.append(f"{w}: key must be one of {sorted(QUIZ_KEYS)}")
        if q.get("key") in KEY_KINDS and kind not in KEY_KINDS[q["key"]]:
            err.append(f"{w}: key {q['key']!r} requires kind {sorted(KEY_KINDS[q['key']])}")
        if q.get("key") == "experience" and isinstance(q.get("options"), list) and \
                not {o.get("value") for o in q["options"] if isinstance(o, dict)} <= LEVELS:
            err.append(f"{w}: experience option values must be among {sorted(LEVELS)}")
        opts = q.get("options", [])
        if kind in ("choice", "multi_choice"):
            if not (isinstance(opts, list) and len(opts) >= 2): err.append(f"{w}: {kind} needs options (>= 2 items)"); continue
        elif opts: err.append(f"{w}: kind {kind!r} must not have options"); continue
        else: continue
        vals = []
        for o in opts:
            if not (isinstance(o, dict) and o.get("value") and o.get("label")):
                err.append(f"{w}: each option needs 'value' and 'label'")
            else:
                vals.append(o["value"])
        if len(vals) != len(set(vals)): err.append(f"{w}: duplicate option values")
    unique(quiz, "position", "quiz")
    unique([q for q in quiz if q.get("key")], "key", "quiz")
    return err


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path)
    ap.add_argument("--dry-run", action="store_true", help="validate and run everything, then roll back")
    ap.add_argument("--yes", action="store_true", help="confirm a write when ENVIRONMENT=production")
    args = ap.parse_args()

    try:
        data = json.loads(args.file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"Cannot read {args.file}: {exc}")
        return 2
    errors = validate(data)
    if errors:
        print(f"{len(errors)} validation error(s), nothing was written:")
        print("\n".join(f" - {e}" for e in errors))
        return 1

    tags_in_file = {str(t).casefold() for tour in data.get("tours", []) for t in tour.get("tags", []) if isinstance(tour.get("tags"), list)}
    # App imports are deferred so validate() stays usable without the app environment.
    from sqlalchemy import select
    from sqlalchemy.orm import sessionmaker

    from app.core.config import get_settings
    from app.core.security import hash_password
    from app.db.session import get_engine
    from app.models import (
        Departure, DepartureStatus, Difficulty, Guide, QuizQuestion, Role, Tour, TourStatus, User,
    )
    from app.services.catalog import seats_taken_map

    env = get_settings().environment
    if env == "production" and not args.yes and not args.dry_run:
        print("ENVIRONMENT=production: re-run with --yes to write (or --dry-run to preview).")
        return 2

    with sessionmaker(bind=get_engine())() as db:  # interests must match tour tags (ML compares them as text)
        db_tags = {str(t).casefold() for (tags,) in db.execute(select(Tour.tags)).all() for t in (tags or [])}
    known = tags_in_file | db_tags
    for q in data.get("quiz", []):
        if q.get("key") == "interests":
            miss = [o["value"] for o in q.get("options", []) if str(o["value"]).casefold() not in known]
            if miss:
                print(f"WARNING: interest options with no matching tour tag (ML cannot match them): {miss}")

    stats = {k: [0, 0] for k in ("users", "guides", "tours", "departures", "quiz")}  # [created, updated]

    with sessionmaker(bind=get_engine())() as db:
        try:
            for u in data.get("users", []):
                row = db.scalar(select(User).where(User.email == u["email"].lower()))
                if row:
                    row.full_name, row.role = u["full_name"], Role(u.get("role", row.role.value))
                    if "phone" in u: row.phone = u["phone"]
                    stats["users"][1] += 1
                else:
                    if not u.get("password"):
                        raise ValueError(f"New user {u['email']} needs a 'password'")
                    db.add(User(email=u["email"].lower(), full_name=u["full_name"], phone=u.get("phone"),
                                role=Role(u.get("role", "tourist")), password_hash=hash_password(u["password"]),
                                personalization_consent=bool(u.get("personalization_consent", False))))
                    stats["users"][0] += 1
            db.flush()

            guides: dict[str, int] = {}
            for g in data.get("guides", []):
                row = db.scalar(select(Guide).where(Guide.name == g["name"]))
                if row:
                    row.bio, row.experience_years, row.photo_url = g.get("bio", row.bio), g.get("experience_years"), g.get("photo_url")
                    stats["guides"][1] += 1
                else:
                    row = Guide(name=g["name"], bio=g.get("bio", ""), experience_years=g.get("experience_years"),
                                photo_url=g.get("photo_url"))
                    db.add(row)
                    stats["guides"][0] += 1
                db.flush()
                guides[g["name"]] = row.id

            def guide_id(name: str | None) -> int | None:
                if not name: return None
                if name in guides: return guides[name]
                found = db.scalar(select(Guide.id).where(Guide.name == name))
                if found is None: raise ValueError(f"Guide {name!r} not found in file or DB")
                return found

            default_author = db.scalar(select(User).where(User.role.in_([Role.manager, Role.admin])).order_by(User.created_at))
            for t in data.get("tours", []):
                author = db.scalar(select(User).where(User.email == t["created_by"].lower())) if t.get("created_by") else default_author
                if author is None:
                    raise ValueError(f"Tour {t['slug']}: no author. Add a manager/admin user or set 'created_by' (email)")
                fields = dict(
                    title=t["title"], region=t["region"], description=t.get("description", ""),
                    difficulty=Difficulty(t["difficulty"]), duration_days=t["duration_days"],
                    distance_km=t.get("distance_km"), elevation_gain_m=t.get("elevation_gain_m"),
                    max_altitude_m=t.get("max_altitude_m"),
                    program=t.get("program") or [{"day": d, "title": f"День {d}", "description": ""}
                                                  for d in range(1, t["duration_days"] + 1)],
                    required_documents=t.get("required_documents", ""), included=t.get("included", []),
                    checklist=t.get("checklist", []), photo_urls=t.get("photo_urls", []), tags=t.get("tags", []),
                    status=TourStatus(t.get("status", "published")),
                    category=t.get("category"), departure_city=t.get("departure_city"),
                    accommodation=t.get("accommodation"), difficulty_score=t.get("difficulty_score"),
                )
                tour = db.scalar(select(Tour).where(Tour.slug == t["slug"]))
                if tour:
                    for k, v in fields.items(): setattr(tour, k, v)
                    stats["tours"][1] += 1
                else:
                    tour = Tour(slug=t["slug"], created_by=author.id, **fields)
                    db.add(tour)
                    stats["tours"][0] += 1
                db.flush()

                for d in t.get("departures", []):
                    sd = date.fromisoformat(d["start_date"])
                    dep = db.scalar(select(Departure).where(Departure.tour_id == tour.id, Departure.start_date == sd))
                    vals = dict(price_uah=d["price_uah"], capacity=d["capacity"], guide_id=guide_id(d.get("guide")),
                                status=DepartureStatus(d.get("status", "open")))
                    if dep:
                        taken = seats_taken_map(db, [dep.id]).get(dep.id, 0)
                        if vals["capacity"] < taken:
                            raise ValueError(f"{t['slug']} {sd}: capacity {vals['capacity']} < {taken} seats already booked")
                        for k, v in vals.items(): setattr(dep, k, v)
                        stats["departures"][1] += 1
                    else:
                        db.add(Departure(tour_id=tour.id, start_date=sd, **vals))
                        stats["departures"][0] += 1

            for q in data.get("quiz", []):
                row = db.scalar(select(QuizQuestion).where(QuizQuestion.position == q["position"]))
                opts = [{"value": o["value"], "label": o["label"]} for o in q.get("options", [])]
                kind, key = q.get("kind", "choice"), q.get("key")
                if key:  # free the unique key if it currently sits on another position
                    other = db.scalar(select(QuizQuestion).where(QuizQuestion.key == key, QuizQuestion.position != q["position"]))
                    if other: raise ValueError(f"Quiz key {key!r} already used by position {other.position}; move it explicitly")
                if row:
                    row.text, row.options, row.kind, row.key = q["text"], opts, kind, key
                    stats["quiz"][1] += 1
                else:
                    db.add(QuizQuestion(position=q["position"], text=q["text"], options=opts, kind=kind, key=key))
                    stats["quiz"][0] += 1

            if args.dry_run:
                db.rollback()
            else:
                db.commit()
        except Exception as exc:
            db.rollback()
            print(f"Import failed, nothing was written: {exc}")
            return 1

    print(f"[{env}] {'DRY RUN (rolled back)' if args.dry_run else 'committed'}")
    for k, (c, u) in stats.items():
        print(f"  {k:<11} created={c:<3} updated={u}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
