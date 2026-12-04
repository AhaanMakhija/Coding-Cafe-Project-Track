"""Calendar Blueprint: campus events, your weekly classes, and the merged calendar."""

from flask import Blueprint

bp = Blueprint("calendar", __name__)

from app.calendar import course_times, routes, venue_pages  # noqa: E402,F401  (attaches the routes to bp)
