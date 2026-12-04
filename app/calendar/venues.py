"""Venue booking rule: two events can't use the same venue at overlapping times.

The rule holds across all accounts, because every event is checked against the
whole database, not just the current user's events.
"""

from sqlalchemy import func
from wtforms import SelectChoice

from app.extensions import db
from app.models import Event, Venue


def venue_choices(current=""):
    """The event form's venue dropdown: "No venue", then every venue A-Z.

    `current` is the venue of an event being edited. If it isn't on the list
    (typed before venues were a list, or since removed), it's kept as a choice
    so saving the event doesn't quietly change its venue.
    """
    names = db.session.scalars(db.select(Venue.name).order_by(func.lower(Venue.name))).all()
    if current and current not in names:
        names.append(current)
    return [SelectChoice("", "No venue (online, or a deadline)")] + [SelectChoice(n, n) for n in names]


def find_clash(location, start_at, end_at, exclude_id=None):
    """Return an event already at this venue overlapping start_at-end_at, or None.

    Venue names match ignoring capitals ("room 204" = "Room 204"); the form has
    already squeezed repeated spaces. Two events overlap when each starts before
    the other ends, so back-to-back bookings (one ends at 3:00, the next starts
    at 3:00) are fine.
    """
    query = db.select(Event).where(
        func.lower(Event.location) == location.lower(),
        Event.start_at < end_at,
        Event.end_at > start_at,
    )
    if exclude_id is not None:
        query = query.where(Event.id != exclude_id)  # editing an event doesn't clash with itself
    return db.session.scalar(query.order_by(Event.start_at).limit(1))
