import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import manageable_tour, require_admin, require_staff
from app.core.errors import BusinessRuleViolation, Conflict, NotFound
from app.db.session import get_db
from app.models import (
    Booking, BookingStatus, Departure, Guide, MlPredictionLog, Review, Role, Tour, TourStatus, User,
)
from app.schemas import (
    BookingOut, DepartureIn, DepartureOut, GuideIn, GuideOut, MlModelInfoOut, MlPredictionLogOut,
    ReviewModerateIn, ReviewOut, RoleUpdateIn, TourBase, TourIn, TourUpdateIn, UserOut,
)
from app.services import bookings as booking_svc
from app.api.public import _booking_out, _review_out
from app.services.catalog import seats_taken_map

router = APIRouter(prefix="/admin", tags=["admin"])


# ---- M-01 / M-02 / M-04 tours ----
@router.post("/tours", response_model=TourBase, status_code=201)
def create_tour(body: TourIn, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    if db.scalar(select(Tour.id).where(Tour.slug == body.slug)):
        raise Conflict("Slug already exists")
    data = body.model_dump()
    tour = Tour(**data, created_by=user.id, status=TourStatus.draft)
    db.add(tour)
    db.commit()
    return TourBase.model_validate(tour)


@router.get("/tours", response_model=list[TourBase])
def list_tours(user: User = Depends(require_staff), db: Session = Depends(get_db)):
    q = select(Tour).order_by(Tour.id.desc()).limit(200)
    if user.role != Role.admin:
        q = q.where(Tour.created_by == user.id)
    return [TourBase.model_validate(t) for t in db.scalars(q)]


@router.patch("/tours/{tour_id}", response_model=TourBase)
def update_tour(tour_id: int, body: TourUpdateIn, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    tour = manageable_tour(db, user, tour_id)
    data = body.model_dump(exclude_unset=True)
    if data.get("status") == TourStatus.closed and not (data.get("closed_reason") or tour.closed_reason):
        raise BusinessRuleViolation("closed_reason is required when closing a tour")
    for k, v in data.items():
        setattr(tour, k, v)
    if tour.status != TourStatus.closed:
        tour.closed_reason = None
    db.commit()
    return TourBase.model_validate(tour)


# ---- M-03 departures ----
@router.post("/tours/{tour_id}/departures", response_model=DepartureOut, status_code=201)
def create_departure(tour_id: int, body: DepartureIn, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    from datetime import date
    tour = manageable_tour(db, user, tour_id)
    if body.start_date < date.today():
        raise BusinessRuleViolation("start_date must not be in the past")
    guide = None
    if body.guide_id is not None:
        guide = db.get(Guide, body.guide_id)
        if not guide:
            raise NotFound("Guide not found")
    dep = Departure(tour_id=tour.id, guide_id=body.guide_id, start_date=body.start_date,
                    price_uah=body.price_uah, capacity=body.capacity, meeting_point=body.meeting_point)
    db.add(dep)
    db.commit()
    return DepartureOut(id=dep.id, start_date=dep.start_date, price_uah=dep.price_uah,
                        capacity=dep.capacity, seats_left=dep.capacity,
                        guide=GuideOut.model_validate(guide) if guide else None,
                        meeting_point=dep.meeting_point)


@router.post("/guides", response_model=GuideOut, status_code=201)
def create_guide(body: GuideIn, _: User = Depends(require_staff), db: Session = Depends(get_db)):
    g = Guide(**body.model_dump())
    db.add(g)
    db.commit()
    return g


# ---- M-05 bookings / M-06 export ----
def _scoped_departure(db: Session, user: User, departure_id: int) -> Departure:
    dep = db.get(Departure, departure_id)
    if not dep:
        raise NotFound("Departure not found")
    manageable_tour(db, user, dep.tour_id)
    return dep


@router.get("/bookings", response_model=list[BookingOut])
def list_bookings(
    departure_id: int | None = None, status: BookingStatus | None = None,
    user: User = Depends(require_staff), db: Session = Depends(get_db),
):
    booking_svc.expire_stale_holds(db)
    db.commit()
    q = select(Booking).join(Departure, Departure.id == Booking.departure_id).join(Tour, Tour.id == Departure.tour_id)
    if user.role != Role.admin:
        q = q.where(Tour.created_by == user.id)
    if departure_id is not None:
        q = q.where(Booking.departure_id == departure_id)
    if status is not None:
        q = q.where(Booking.status == status)
    return [_booking_out(b) for b in db.scalars(q.order_by(Booking.created_at.desc()).limit(500))]


@router.get("/departures/{departure_id}/participants.csv")
def export_participants(departure_id: int, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    """M-06. Only confirmed bookings. Passport data (needed by the border service) is NOT collected: see OPEN_QUESTIONS."""
    dep = _scoped_departure(db, user, departure_id)
    rows = db.execute(
        select(Booking, User).join(User, User.id == Booking.user_id)
        .where(Booking.departure_id == dep.id, Booking.status == BookingStatus.confirmed)
    ).all()
    return Response(booking_svc.participants_csv([(b, u) for b, u in rows]), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="departure-{dep.id}.csv"'})


# ---- M-07 reviews moderation ----
@router.get("/reviews", response_model=list[ReviewOut])
def list_reviews(user: User = Depends(require_staff), db: Session = Depends(get_db)):
    q = select(Review).join(Tour, Tour.id == Review.tour_id).order_by(Review.created_at.desc()).limit(200)
    if user.role != Role.admin:
        q = q.where(Tour.created_by == user.id)
    return [_review_out(r) for r in db.scalars(q)]


@router.patch("/reviews/{review_id}", response_model=ReviewOut)
def moderate_review(review_id: int, body: ReviewModerateIn, user: User = Depends(require_staff), db: Session = Depends(get_db)):
    r = db.get(Review, review_id)
    if not r:
        raise NotFound("Review not found")
    manageable_tour(db, user, r.tour_id)
    r.status = body.status
    db.commit()
    return _review_out(r)


# ---- M-08 roles ----
@router.patch("/users/{user_id}/role", response_model=UserOut)
def set_role(user_id: uuid.UUID, body: RoleUpdateIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    if not target:
        raise NotFound("User not found")
    if target.id == admin.id:
        raise BusinessRuleViolation("You cannot change your own role")
    target.role = body.role
    db.commit()
    return target


# ---- ML model & prediction logs ----
@router.get("/ml/model", response_model=MlModelInfoOut, tags=["ml"])
def ml_model_info(_: User = Depends(require_staff)):
    """Which model serves recommendations (version = sha256 prefix of model.joblib) and its offline metrics."""
    from app.core.config import get_settings
    from app.ml.local_engine import get_loaded_engine

    mode = get_settings().ml_mode
    engine = get_loaded_engine() if mode == "local" else None
    if engine is None:
        return MlModelInfoOut(mode=mode, loaded=False)
    i = engine.info
    return MlModelInfoOut(mode=mode, loaded=True, name=i.name, version=i.version, algorithm=i.algorithm,
                          sha256=i.sha256, metrics=i.metrics, load_warnings=list(i.load_warnings),
                          loaded_at=i.loaded_at)


@router.get("/ml/predictions", response_model=list[MlPredictionLogOut], tags=["ml"])
def ml_prediction_logs(
    kind: str | None = Query(default=None, pattern="^(recommend|similar|popular)$"),
    limit: int = Query(default=50, ge=1, le=200),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Latest inference requests with matched tours and scores (admin only)."""
    q = select(MlPredictionLog).order_by(MlPredictionLog.id.desc()).limit(limit)
    if kind:
        q = q.where(MlPredictionLog.kind == kind)
    return list(db.scalars(q))


# ---- M-09 funnel and departure fill rate ----
@router.get("/analytics/funnel")
def funnel(user: User = Depends(require_staff), db: Session = Depends(get_db)):
    """Booking funnel (created -> confirmed) and per-departure fill rate. Managers see only their own tours."""
    from datetime import date
    from app.models import QuizSubmission
    booking_svc.expire_stale_holds(db)
    db.commit()
    scope = [] if user.role == Role.admin else [Tour.created_by == user.id]
    rows = db.execute(
        select(Booking, Departure, Tour).join(Departure, Booking.departure_id == Departure.id)
        .join(Tour, Departure.tour_id == Tour.id).where(*scope)
    ).all()
    by_status = {s.value: 0 for s in BookingStatus}
    fill: dict[int, dict] = {}
    for b, d, t in rows:
        by_status[b.status.value] += 1
        item = fill.setdefault(d.id, {"departure_id": d.id, "tour_title": t.title, "start_date": d.start_date.isoformat(),
                                      "capacity": d.capacity, "seats_taken": 0})
        if b.status in (BookingStatus.confirmed, BookingStatus.pending_payment):
            item["seats_taken"] += b.participants
    for item in fill.values():
        item["fill_rate"] = round(min(item["seats_taken"] / item["capacity"], 1.0), 3)
    total = len(rows)
    return {
        "as_of": date.today().isoformat(),
        "quiz_submissions": db.scalar(select(func.count()).select_from(QuizSubmission)) if user.role == Role.admin else None,
        "bookings_created": total,
        "bookings_by_status": by_status,
        "conversion_to_paid": round(by_status["confirmed"] / total, 3) if total else 0.0,
        "departures": sorted(fill.values(), key=lambda x: x["start_date"]),
    }
