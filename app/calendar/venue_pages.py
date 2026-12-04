"""The Venues page: staff keep the list of places events can be booked in.

URLs start with /calendar/venues. A venue that events still use can't be
removed, so no event is left pointing at a venue that's gone.
"""

from datetime import datetime

from flask import flash, redirect, render_template, url_for
from sqlalchemy import func

from app.auth.decorators import staff_required
from app.calendar import bp
from app.calendar.forms import VenueForm
from app.extensions import db
from app.models import Event, Venue


def events_at(venue):
    """How many events (past and upcoming) are booked at this venue.

    Ignores capitals, like the clash check, so an older event typed as
    "main hall" still counts as using "Main hall".
    """
    return db.session.scalar(db.select(func.count(Event.id))
                             .where(func.lower(Event.location) == venue.name.lower()))


@bp.route("/venues", methods=["GET", "POST"])
@staff_required
def venues():
    form = VenueForm()
    if form.validate_on_submit():
        db.session.add(Venue(name=form.name.data))
        db.session.commit()
        flash(f"Added “{form.name.data}”. It's now in the venue list on the event form.", "success")
        return redirect(url_for("calendar.venues"))

    rows = [(v, events_at(v)) for v in
            db.session.scalars(db.select(Venue).order_by(func.lower(Venue.name)))]
    # Keyed by lower-case name, for the same reason as events_at.
    upcoming = dict(db.session.execute(
        db.select(func.lower(Event.location), func.count(Event.id))
        .where(Event.end_at >= datetime.now()).group_by(func.lower(Event.location))).all())
    return render_template("calendar/venues.html", form=form, rows=rows, upcoming=upcoming)


@bp.route("/venues/<int:venue_id>/delete", methods=["POST"])
@staff_required
def delete_venue(venue_id):
    venue = db.get_or_404(Venue, venue_id)
    used = events_at(venue)
    if used:
        flash(f"“{venue.name}” is used by {used} event{'s' if used != 1 else ''}, so it stays. "
              "Move those events to another venue first.", "error")
    else:
        db.session.delete(venue)
        db.session.commit()
        flash(f"Removed “{venue.name}”.", "info")
    return redirect(url_for("calendar.venues"))
