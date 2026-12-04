"""A course's own weekly timetable: its calendar feeds, and staff adding or removing times.

URLs start with /calendar/courses/<id>/. Kept apart from routes.py, which is
about your own calendar.

When staff add a time, it's also copied into the timetable of everyone in the
course; removing a time removes those copies. Copies someone has changed
(another day, time or room) are theirs, so they're left alone.
"""

from flask import abort, flash, jsonify, redirect, render_template, url_for
from flask_login import login_required

from app.auth.decorators import staff_required
from app.calendar import bp
from app.calendar.feeds import event_to_fc, slot_to_fc
from app.calendar.forms import CourseTimeForm
from app.calendar.routes import in_range
from app.extensions import db
from app.models import ClassSlot, Course, CourseTime, Event


def copies_of(time):
    """Everyone's ClassSlots that are copies of this course time."""
    slots = db.session.scalars(db.select(ClassSlot).filter_by(course_id=time.course_id)).all()
    return [s for s in slots if s.same_time_as(time)]


def add_time_to(user, time):
    """Copy one course time into user's timetable unless they already have it.

    Returns True if it was added. The caller commits.
    """
    if any(s.same_time_as(time) for s in user.class_slots if s.course_id == time.course_id):
        return False
    db.session.add(time.as_class_slot(user))
    return True


def add_course_times_to(user, course):
    """Copy all of a course's times into user's timetable (used when joining). Returns how many."""
    return sum(add_time_to(user, time) for time in list(course.times))


# --- Feeds for the calendar on the course page ------------------------------------

@bp.route("/courses/<int:course_id>/api/classes")
@login_required
def course_classes_feed(course_id):
    course = db.get_or_404(Course, course_id)
    return jsonify([slot_to_fc(t) for t in course.times])


@bp.route("/courses/<int:course_id>/api/events")
@login_required
def course_page_events_feed(course_id):
    course = db.get_or_404(Course, course_id)
    events = db.session.scalars(in_range(db.select(Event).filter_by(course_id=course.id))
                                .order_by(Event.start_at)).all()
    return jsonify([event_to_fc(e) for e in events])


# --- Staff: change when a course meets ----------------------------------------------

@bp.route("/courses/<int:course_id>/times/new", methods=["GET", "POST"])
@staff_required
def new_course_time(course_id):
    course = db.get_or_404(Course, course_id)
    form = CourseTimeForm()
    if form.validate_on_submit():
        time = CourseTime(weekday=form.weekday.data, start_time=form.start_time.data,
                          end_time=form.end_time.data, room=form.room.data or "")
        if any(t.same_time_as(time) for t in course.times):
            # A twin would share everyone's copies, so removing one would wipe them both.
            form.weekday.errors.append(f"{course.code} already meets at this time.")
            return render_template("calendar/course_time_form.html", form=form, course=course), 400
        time.course = course
        db.session.add(time)
        for student in course.students:
            add_time_to(student, time)
        db.session.commit()
        flash(f"{course.code} now meets on {time.weekday_name}s. Added to the timetable of everyone "
              "in the course.", "success")
        return redirect(url_for("resources.course_detail", course_id=course.id))
    return render_template("calendar/course_time_form.html", form=form, course=course)


@bp.route("/courses/<int:course_id>/times/<int:time_id>/delete", methods=["POST"])
@staff_required
def delete_course_time(course_id, time_id):
    time = db.get_or_404(CourseTime, time_id)
    if time.course_id != course_id:
        abort(404)  # the URL mixes up two courses
    for slot in copies_of(time):
        db.session.delete(slot)
    db.session.delete(time)
    db.session.commit()
    flash(f"Removed the {time.weekday_name} class from {time.course.code} and from everyone's timetable.",
          "info")
    return redirect(url_for("resources.course_detail", course_id=course_id))
