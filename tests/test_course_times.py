"""Tests for a course's own timetable (app/calendar/course_times.py)."""

from datetime import datetime, time, timedelta

import pytest

from app.extensions import db
from app.models import ClassSlot, Course, CourseTime, Event
from conftest import log_in


@pytest.fixture
def course(app):
    course = Course(code="CS101", name="Intro to Programming", term="Fall 2026")
    course.times = [CourseTime(weekday=0, start_time=time(9), end_time=time(10, 30), room="204"),
                    CourseTime(weekday=2, start_time=time(14, 30), end_time=time(16), room="Lab 2")]
    db.session.add(course)
    db.session.commit()
    return course


@pytest.fixture
def student(make_user):
    return make_user()


@pytest.fixture
def staff(make_user):
    return make_user(email="staff@plaksha.edu.in", role="staff", name="Prof Staff")


def join(client, course):
    return client.post(f"/courses/{course.id}/join", follow_redirects=True)


def time_form(**overrides):
    return {"weekday": 4, "start_time": "11:00", "end_time": "12:00", "room": "301", **overrides}


# --- Seeing a course's classes -----------------------------------------------------

def test_course_page_shows_the_weekly_classes_and_a_calendar(client, student, course):
    log_in(client, student)
    page = client.get(f"/courses/{course.id}").get_data(as_text=True)
    assert "Weekly classes" in page and "Lab 2" in page and "Room 204" in page
    assert f'data-classes-url="/calendar/courses/{course.id}/api/classes"' in page
    assert "data-events-url" not in page  # no campus layer on a course page
    assert "Join the course to add these" in page


def test_course_classes_feed_repeats_every_week(client, student, course):
    log_in(client, student)
    feed = client.get(f"/calendar/courses/{course.id}/api/classes").get_json()
    assert [(c["daysOfWeek"], c["startTime"], c["title"]) for c in feed] == [
        ([1], "09:00", "CS101 · 204"), ([3], "14:30", "CS101 · Lab 2")]
    assert all(c["id"].startswith("course-time-") for c in feed)


def test_course_events_feed_shows_only_this_courses_events(client, student, course):
    other = Course(code="MA102", name="Calculus", term="Fall 2026")
    start = datetime(2026, 11, 2, 10)
    db.session.add_all([
        Event(title="Quiz", course=course, creator=student, start_at=start, end_at=start + timedelta(hours=1)),
        Event(title="Exam", course=other, creator=student, start_at=start, end_at=start + timedelta(hours=1)),
        Event(title="Fair", creator=student, start_at=start, end_at=start + timedelta(hours=1)),
    ])
    db.session.commit()
    log_in(client, student)
    feed = client.get(f"/calendar/courses/{course.id}/api/events"
                      "?start=2026-11-02T00:00:00&end=2026-11-09T00:00:00").get_json()
    assert [e["title"] for e in feed] == ["CS101: Quiz"]
    # Outside the dates on screen, nothing.
    assert client.get(f"/calendar/courses/{course.id}/api/events"
                      "?start=2026-12-01T00:00:00&end=2026-12-08T00:00:00").get_json() == []


def test_feeds_need_login_and_a_real_course(client, student, course):
    assert client.get(f"/calendar/courses/{course.id}/api/classes").status_code == 302
    log_in(client, student)
    assert client.get("/calendar/courses/999/api/classes").status_code == 404
    assert client.get("/calendar/courses/999/api/events").status_code == 404


# --- Joining and leaving ------------------------------------------------------------

def test_joining_adds_the_course_times_to_my_calendar(client, student, course):
    log_in(client, student)
    response = join(client, course)
    assert "added its 2 weekly classes to your calendar" in response.get_data(as_text=True)
    mine = sorted((s.weekday, s.start_time, s.room) for s in student.class_slots)
    assert mine == [(0, time(9), "204"), (2, time(14, 30), "Lab 2")]
    assert len(client.get("/calendar/api/classes").get_json()) == 2


def test_joining_skips_classes_i_already_have(client, student, course):
    db.session.add(course.times[0].as_class_slot(student))
    db.session.commit()
    log_in(client, student)
    join(client, course)
    assert len(student.class_slots) == 2  # not 3


def test_joining_a_course_without_times_says_nothing_about_classes(client, student):
    empty = Course(code="EN107", name="Writing", term="Fall 2026")
    db.session.add(empty)
    db.session.commit()
    log_in(client, student)
    response = join(client, empty).get_data(as_text=True)
    assert "You joined EN107." in response and "weekly class" not in response


def test_leaving_removes_them_again(client, student, course):
    log_in(client, student)
    join(client, course)
    client.post(f"/courses/{course.id}/leave")
    assert student.class_slots == []


# --- Staff change when a course meets -------------------------------------------------

def test_staff_add_a_time_for_everyone_in_the_course(client, student, staff, course):
    student.courses.append(course)
    db.session.commit()
    log_in(client, staff)
    response = client.post(f"/calendar/courses/{course.id}/times/new", data=time_form())
    assert response.status_code == 302
    assert len(course.times) == 3
    assert [s.weekday for s in student.class_slots] == [4]  # copied to the member


def test_the_same_time_cannot_be_added_twice(client, staff, course):
    # A twin would share everyone's copies, so removing one would wipe both.
    log_in(client, staff)
    response = client.post(f"/calendar/courses/{course.id}/times/new",
                           data=time_form(weekday=0, start_time="09:00", end_time="10:30", room="204"))
    assert response.status_code == 400
    assert "already meets at this time" in response.get_data(as_text=True)
    assert len(course.times) == 2


def test_staff_remove_a_time_from_everyone_but_keep_changed_copies(client, student, staff, course):
    student.courses.append(course)
    monday, wednesday = course.times
    db.session.add_all([monday.as_class_slot(student), wednesday.as_class_slot(student)])
    # The student moved their Wednesday copy to another room, so it's theirs now.
    student.class_slots[1].room = "Library"
    db.session.commit()
    log_in(client, staff)

    client.post(f"/calendar/courses/{course.id}/times/{monday.id}/delete")
    client.post(f"/calendar/courses/{course.id}/times/{wednesday.id}/delete")
    assert course.times == []
    assert [(s.weekday, s.room) for s in student.class_slots] == [(2, "Library")]


def test_students_cannot_change_course_times(client, student, course):
    log_in(client, student)
    assert client.get(f"/calendar/courses/{course.id}/times/new").status_code == 403
    assert client.post(f"/calendar/courses/{course.id}/times/{course.times[0].id}/delete").status_code == 403
    assert "Add class time" not in client.get(f"/courses/{course.id}").get_data(as_text=True)


def test_time_must_end_after_it_starts(client, staff, course):
    log_in(client, staff)
    response = client.post(f"/calendar/courses/{course.id}/times/new",
                           data=time_form(start_time="12:00", end_time="11:00"))
    assert b"The class must end after it starts." in response.data
    assert len(course.times) == 2


def test_deleting_through_another_courses_url_is_404(client, staff, course):
    other = Course(code="MA102", name="Calculus", term="Fall 2026")
    db.session.add(other)
    db.session.commit()
    log_in(client, staff)
    response = client.post(f"/calendar/courses/{other.id}/times/{course.times[0].id}/delete")
    assert response.status_code == 404 and len(course.times) == 2


def test_course_and_own_class_never_share_an_id(app, student, course):
    slot = course.times[0].as_class_slot(student)
    db.session.add(slot)
    db.session.commit()
    assert slot.id == course.times[0].id  # both 1...
    assert slot.uid != course.times[0].uid  # ...but "class-1" and "course-time-1"


def test_deleting_a_course_deletes_its_times(app, course):
    db.session.delete(course)
    db.session.commit()
    assert db.session.scalars(db.select(CourseTime)).all() == []
    assert db.session.scalars(db.select(ClassSlot)).all() == []
