"""T-18 confirmation letter (outbox) and M-09 booking funnel / fill rate."""
from sqlalchemy import select

from app.models import Departure, EmailOutbox, Role, Tour
from tests.conftest import login, make_user


def _book(client, h, dep, n):
    return client.post("/api/v1/bookings", headers=h, json={"departure_id": dep, "participants": n})


def test_t18_letter_queued_after_payment_with_meeting_point(client, Session, seeded):
    with Session() as s:
        dep = s.get(Departure, seeded["departure_id"])
        dep.meeting_point = "Парковка біля вокзалу, Івано-Франківськ, 07:00"
        s.get(Tour, dep.tour_id).checklist = ["Трекінгові черевики", "Дощовик"]
        s.commit()
    make_user(Session, "a@example.com")
    h = login(client, "a@example.com")
    bid = _book(client, h, seeded["departure_id"], 2).json()["id"]
    with Session() as s:
        assert s.scalars(select(EmailOutbox)).all() == []  # not before payment
    assert client.post(f"/api/v1/bookings/{bid}/payments", headers=h).status_code == 200
    client.post(f"/api/v1/bookings/{bid}/payments", headers=h)  # idempotent: no second letter
    with Session() as s:
        rows = s.scalars(select(EmailOutbox)).all()
    assert len(rows) == 1
    assert rows[0].to_email == "a@example.com"
    assert "Парковка біля вокзалу" in rows[0].body and "Дощовик" in rows[0].body


def test_t18_no_letter_for_unpaid_booking(client, Session, seeded):
    make_user(Session, "a@example.com")
    h = login(client, "a@example.com")
    _book(client, h, seeded["departure_id"], 1)
    with Session() as s:
        assert s.scalars(select(EmailOutbox)).all() == []


def test_m09_funnel_and_fill_rate_for_manager(client, Session, seeded):
    make_user(Session, "a@example.com")
    make_user(Session, "b@example.com")
    ha, hb = login(client, "a@example.com"), login(client, "b@example.com")
    bid = _book(client, ha, seeded["departure_id"], 2).json()["id"]
    client.post(f"/api/v1/bookings/{bid}/payments", headers=ha)
    _book(client, hb, seeded["departure_id"], 1)  # stays pending

    hm = login(client, "mgr@example.com")
    r = client.get("/api/v1/admin/analytics/funnel", headers=hm)
    assert r.status_code == 200
    data = r.json()
    assert data["bookings_created"] == 2
    assert data["bookings_by_status"]["confirmed"] == 1 and data["bookings_by_status"]["pending_payment"] == 1
    assert data["conversion_to_paid"] == 0.5
    dep = next(d for d in data["departures"] if d["departure_id"] == seeded["departure_id"])
    assert dep["seats_taken"] == 3 and dep["capacity"] == 4 and dep["fill_rate"] == 0.75


def test_m09_funnel_forbidden_for_tourist_and_anonymous(client, Session, seeded):
    make_user(Session, "a@example.com")
    assert client.get("/api/v1/admin/analytics/funnel").status_code in (401, 403)
    assert client.get("/api/v1/admin/analytics/funnel", headers=login(client, "a@example.com")).status_code == 403


def test_m09_manager_does_not_see_foreign_tours(client, Session, seeded):
    make_user(Session, "a@example.com")
    ha = login(client, "a@example.com")
    bid = _book(client, ha, seeded["departure_id"], 1).json()["id"]
    client.post(f"/api/v1/bookings/{bid}/payments", headers=ha)
    make_user(Session, "other@example.com", Role.manager)
    r = client.get("/api/v1/admin/analytics/funnel", headers=login(client, "other@example.com"))
    assert r.status_code == 200 and r.json()["bookings_created"] == 0
