"""Tests for the venue list staff keep (app/calendar/venue_pages.py)."""

from datetime import datetime, timedelta

import pytest

from app.calendar.venues import venue_choices
from app.extensions import db
from app.models import Event, Venue
from conftest import log_in


@pytest.fixture
def staff(make_user):
    return make_user(email="staff@plaksha.edu.in", role="staff", name="Prof Staff")


def names():
    return sorted(db.session.scalars(db.select(Venue.name)))


def book(user, venue, days_from_now=1):
    start = datetime.now() + timedelta(days=days_from_now)
    db.session.add(Event(title="Talk", creator=user, location=venue,
                         start_at=start, end_at=start + timedelta(hours=1)))
    db.session.commit()


def test_staff_add_a_venue(client, staff):
    log_in(client, staff)
    response = client.post("/calendar/venues", data={"name": "  Seminar   room A "})
    assert response.status_code == 302
    assert names() == ["Seminar room A"]  # extra spaces squeezed out


@pytest.mark.parametrize("typed", ["room 204", "ROOM 204", "  Room   204 "])
def test_the_same_venue_cannot_be_added_twice(client, staff, venues, typed):
    log_in(client, staff)
    response = client.post("/calendar/venues", data={"name": typed})
    assert "“Room 204” is already on the list." in response.get_data(as_text=True)
    assert names().count("Room 204") == 1


def test_empty_name_is_refused(client, staff):
    log_in(client, staff)
    client.post("/calendar/venues", data={"name": "   "})
    assert names() == []


def test_page_lists_venues_with_how_many_events_use_them(client, staff, venues):
    book(staff, "Atrium")
    book(staff, "Atrium", days_from_now=-3)
    log_in(client, staff)
    page = client.get("/calendar/venues").get_data(as_text=True)
    assert "2 events · 1 coming up" in page
    assert page.count(">Remove</button>") == len(venues) - 1  # Atrium is in use


def test_unused_venue_can_be_removed(client, staff, venues):
    log_in(client, staff)
    venue = db.session.scalar(db.select(Venue).filter_by(name="Main hall"))
    client.post(f"/calendar/venues/{venue.id}/delete")
    assert "Main hall" not in names()


def test_venue_in_use_stays(client, staff, venues):
    book(staff, "Atrium")
    log_in(client, staff)
    venue = db.session.scalar(db.select(Venue).filter_by(name="Atrium"))
    response = client.post(f"/calendar/venues/{venue.id}/delete", follow_redirects=True)
    assert "is used by 1 event, so it stays" in response.get_data(as_text=True)
    assert "Atrium" in names()


def test_venue_used_under_other_capitals_stays(client, staff, venues):
    # An event typed before the dropdown existed, as "atrium".
    book(staff, "atrium")
    log_in(client, staff)
    page = client.get("/calendar/venues").get_data(as_text=True)
    assert "1 event · 1 coming up" in page
    venue = db.session.scalar(db.select(Venue).filter_by(name="Atrium"))
    client.post(f"/calendar/venues/{venue.id}/delete")
    assert "Atrium" in names()


def test_students_cannot_change_the_list(client, make_user, venues):
    log_in(client, make_user())
    assert client.get("/calendar/venues").status_code == 403
    assert client.post("/calendar/venues", data={"name": "My room"}).status_code == 403
    assert "My room" not in names()
    assert ">Venues<" not in client.get("/calendar/").get_data(as_text=True)


def test_choices_are_a_to_z_with_no_venue_first(app, venues):
    with app.test_request_context():
        assert [c.value for c in venue_choices()] == ["", "Atrium", "Lecture hall 1", "Main hall", "Room 204"]
        assert venue_choices("Old room")[-1].value == "Old room"  # kept when editing
        assert len(venue_choices("Atrium")) == 5  # not added twice
