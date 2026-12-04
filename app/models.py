"""Database tables for ORBIT.

Course is the hub: users enrol in courses, and (later) resources, class slots
and forum threads all belong to a course.
"""

import hashlib
import hmac
import math
from datetime import datetime, timedelta, timezone

from flask_login import UserMixin
from sqlalchemy.orm import validates
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager

# admin can do everything staff can, plus manage every account.
ROLES = ("student", "staff", "admin")
RESOURCE_KINDS = ("file", "link")
RESOURCE_TYPES = ("notes", "slides", "past paper", "assignment", "other")
# Index = ClassSlot.weekday, matching Python's date.weekday() (Monday is 0).
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def utc_now():
    """Current time in UTC, used as the default for created_at columns."""
    return datetime.now(timezone.utc)


def utc_naive():
    """Current UTC time without a timezone, which is how SQLite gives datetimes back.

    Used for times the code compares later (lockouts), because Python refuses to
    compare a datetime that has a timezone with one that does not.
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)


# Wrong passwords in a row before an account is locked, and for how long.
MAX_FAILED_LOGINS = 5
LOCKOUT = timedelta(minutes=15)


def split_tags(text):
    """Clean comma-separated tags: "Midterm, week 3 ," -> ["midterm", "week 3"]."""
    return [tag.strip().lower() for tag in (text or "").split(",") if tag.strip()]

# Many-to-many link between users and courses. It has no fields of its own,
# so it is a plain table rather than a model class.
enrollment = db.Table(
    "enrollment",
    db.Column("user_id", db.Integer, db.ForeignKey("user.id"), primary_key=True),
    db.Column("course_id", db.Integer, db.ForeignKey("course.id"), primary_key=True),
)


class User(UserMixin, db.Model):
    """A student or staff member who can sign in."""

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(10), nullable=False, default="student")
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    email_verified_at = db.Column(db.DateTime)  # empty until they click the emailed link
    failed_logins = db.Column(db.Integer, nullable=False, default=0)
    locked_until = db.Column(db.DateTime)  # UTC; empty when not locked

    courses = db.relationship("Course", secondary=enrollment, back_populates="students")
    resources = db.relationship("Resource", back_populates="uploader")
    class_slots = db.relationship("ClassSlot", back_populates="user")
    # The 6-digit code we last emailed them, if they haven't used it yet.
    email_code = db.relationship("EmailCode", uselist=False, cascade="all, delete-orphan")

    @validates("role")
    def validate_role(self, key, value):
        if value not in ROLES:
            raise ValueError(f"role must be one of {ROLES}, got {value!r}")
        return value

    @validates("email")
    def normalise_email(self, key, value):
        # Store emails lower-case so "Ahaan@X.com" and "ahaan@x.com" are one account.
        return value.strip().lower()

    @property
    def is_staff(self):
        """Staff powers: create courses, post campus events, official uploads. Admins have them too."""
        return self.role in ("staff", "admin")

    @property
    def is_admin(self):
        return self.role == "admin"

    @property
    def is_verified(self):
        return self.email_verified_at is not None

    def mark_verified(self):
        self.email_verified_at = utc_naive()

    def set_password(self, password):
        """Hash and store a password; the plain text is never saved.

        This also changes password_fingerprint, which logs the account out on
        every other device and makes old password-reset links stop working.
        """
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def password_fingerprint(self):
        """A short value that changes whenever the password changes.

        It is a hash of the password hash, so it reveals nothing about the password.
        """
        return hashlib.sha256(self.password_hash.encode()).hexdigest()[:16]

    def get_id(self):
        """What Flask-Login stores in the login cookie: "<id>:<password fingerprint>".

        Storing only the id would keep a stolen or old login cookie working
        after the password is changed. With the fingerprint in it, load_user()
        rejects every cookie made before the change.
        """
        return f"{self.id}:{self.password_fingerprint}"

    # --- Locking after too many wrong passwords ----------------------------------

    def lock_minutes_left(self, now=None):
        """Minutes until the account unlocks (rounded up), or 0 if it isn't locked."""
        now = now or utc_naive()
        if self.locked_until is None or self.locked_until <= now:
            return 0
        return math.ceil((self.locked_until - now).total_seconds() / 60)

    def record_failed_login(self, now=None):
        """Count a wrong password; the MAX_FAILED_LOGINS-th in a row locks the account."""
        self.failed_logins = (self.failed_logins or 0) + 1
        if self.failed_logins >= MAX_FAILED_LOGINS:
            self.locked_until = (now or utc_naive()) + LOCKOUT
            self.failed_logins = 0  # a fresh count once the lock ends

    def clear_failed_logins(self):
        self.failed_logins = 0
        self.locked_until = None

    def __repr__(self):
        return f"<User {self.email} ({self.role})>"


@login_manager.user_loader
def load_user(cookie_id):
    """Turn the "<id>:<fingerprint>" in the login cookie back into a User.

    Returns None (logged out) if the cookie is malformed, the account is gone,
    or the password changed after the cookie was made.
    """
    user_id, _, fingerprint = cookie_id.partition(":")
    if not user_id.isdigit():
        return None
    user = db.session.get(User, int(user_id))
    if user is None or not hmac.compare_digest(user.password_fingerprint, fingerprint):
        return None
    return user


class EmailCode(db.Model):
    """The 6-digit code emailed to prove someone owns their address (see app/auth/codes.py).

    One row per user: sending a new code replaces the old one. A separate table,
    not columns on User, so existing databases get it from create_all().
    """

    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), primary_key=True)
    email = db.Column(db.String(120), nullable=False)  # the address it was sent to
    code_hash = db.Column(db.String(64), nullable=False)  # never the code itself
    expires_at = db.Column(db.DateTime, nullable=False)  # UTC
    tries_left = db.Column(db.Integer, nullable=False)


class Course(db.Model):
    """A course that users enrol in, e.g. CS101, Intro to Programming, Fall 2026."""

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    term = db.Column(db.String(30), nullable=False)

    students = db.relationship("User", secondary=enrollment, back_populates="courses")
    resources = db.relationship(
        "Resource", back_populates="course", order_by="Resource.created_at.desc()"
    )
    class_slots = db.relationship("ClassSlot", back_populates="course")
    times = db.relationship("CourseTime", back_populates="course", cascade="all, delete-orphan",
                            order_by="(CourseTime.weekday, CourseTime.start_time)")
    events = db.relationship("Event", back_populates="course", order_by="Event.start_at")
    threads = db.relationship(
        "Thread", back_populates="course", order_by="Thread.created_at.desc()"
    )

    # The same code can run in different terms, but not twice in one term.
    __table_args__ = (db.UniqueConstraint("code", "term"),)

    def __repr__(self):
        return f"<Course {self.code} {self.term}>"


class Resource(db.Model):
    """A study resource in a course: either an uploaded file or a saved link."""

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    kind = db.Column(db.String(10), nullable=False)
    file_path = db.Column(db.String(300))  # set when kind == "file"
    url = db.Column(db.String(500))  # set when kind == "link"
    type = db.Column(db.String(20), nullable=False, default="other")
    tags = db.Column(db.String(200), nullable=False, default="")  # comma-separated
    is_official = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    uploader_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    course = db.relationship("Course", back_populates="resources")
    uploader = db.relationship("User", back_populates="resources")

    # Enforced by the database itself: a file has a path and no URL, a link the opposite.
    __table_args__ = (
        db.CheckConstraint(
            "(kind = 'file' AND file_path IS NOT NULL AND url IS NULL)"
            " OR (kind = 'link' AND url IS NOT NULL AND file_path IS NULL)",
            name="file_xor_link",
        ),
    )

    @validates("kind")
    def validate_kind(self, key, value):
        if value not in RESOURCE_KINDS:
            raise ValueError(f"kind must be one of {RESOURCE_KINDS}, got {value!r}")
        return value

    @validates("type")
    def validate_type(self, key, value):
        if value not in RESOURCE_TYPES:
            raise ValueError(f"type must be one of {RESOURCE_TYPES}, got {value!r}")
        return value

    @property
    def tag_list(self):
        """Tags as a clean list, e.g. "midterm, Week 3 ," -> ["midterm", "week 3"]."""
        return split_tags(self.tags)

    def __repr__(self):
        return f"<Resource {self.title!r} ({self.kind})>"


class Event(db.Model):
    """A one-off event: campus-wide (no course) or belonging to one course.

    Campus events are posted by staff and shown to everyone. Course events
    (exams, deadlines, study groups) are added by the course's members and
    shown to people who joined that course.

    Named start_at/end_at because END is a reserved word in SQL; the calendar
    API will send them to FullCalendar as "start" and "end".
    """

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    start_at = db.Column(db.DateTime, nullable=False)
    end_at = db.Column(db.DateTime, nullable=False)
    location = db.Column(db.String(120), nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")

    creator_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    creator = db.relationship("User")
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"))  # empty = campus-wide
    course = db.relationship("Course", back_populates="events")

    __table_args__ = (db.CheckConstraint("end_at > start_at", name="event_ends_after_start"),)

    @property
    def is_campus(self):
        return self.course_id is None

    def __repr__(self):
        return f"<Event {self.title!r} {self.start_at:%Y-%m-%d %H:%M}>"


class Venue(db.Model):
    """A room or place on campus that events can be booked in, e.g. "Lecture hall 1".

    The event form picks from this list instead of a free text box, so one room
    can't be booked under two spellings ("LH1", "Lecture Hall 1") and slip past
    the clash check. Staff keep the list. Events store the venue's name (not an
    id), so existing databases need no new column.
    """

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)

    def __repr__(self):
        return f"<Venue {self.name!r}>"


class WeeklyTime:
    """What ClassSlot and CourseTime share: a weekday, a start and end time, and a room.

    A plain mixin (not a table): each model that inherits it gets these columns.
    """

    UID_PREFIX = "weekly"  # keeps ids apart in calendar feeds and .ics files

    weekday = db.Column(db.Integer, nullable=False)  # 0 = Monday ... 6 = Sunday
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    room = db.Column(db.String(50), nullable=False, default="")

    @property
    def uid(self):
        return f"{self.UID_PREFIX}-{self.id}"

    @property
    def weekday_name(self):
        return WEEKDAYS[self.weekday]

    @property
    def room_label(self):
        """"204" -> "Room 204", but "Lab 3" stays "Lab 3" (not "Room Lab 3")."""
        return f"Room {self.room}" if self.room.isdigit() else self.room

    def same_time_as(self, other):
        return (self.weekday, self.start_time, self.end_time, self.room) == \
               (other.weekday, other.start_time, other.end_time, other.room)

    def __repr__(self):
        return f"<{type(self).__name__} day={self.weekday} {self.start_time}-{self.end_time}>"


class ClassSlot(WeeklyTime, db.Model):
    """One weekly class in a user's own timetable, e.g. CS101 every Monday 10:00-11:30.

    It stores the weekday and times only; FullCalendar repeats it every week.
    """

    UID_PREFIX = "class"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    user = db.relationship("User", back_populates="class_slots")
    course = db.relationship("Course", back_populates="class_slots")

    __table_args__ = (
        db.CheckConstraint("weekday BETWEEN 0 AND 6", name="valid_weekday"),
        db.CheckConstraint("end_time > start_time", name="slot_ends_after_start"),
    )


class CourseTime(WeeklyTime, db.Model):
    """When a course meets each week, e.g. CS101 lecture every Monday 9:00-10:30 in 204.

    Staff set these. They show on the course's calendar, and joining a course
    copies them into your own timetable (as ClassSlots, which you can then change).
    """

    UID_PREFIX = "course-time"
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    course = db.relationship("Course", back_populates="times")

    __table_args__ = (
        db.CheckConstraint("weekday BETWEEN 0 AND 6", name="course_time_valid_weekday"),
        db.CheckConstraint("end_time > start_time", name="course_time_ends_after_start"),
    )

    def as_class_slot(self, user):
        """A copy of this time for `user`'s own timetable."""
        return ClassSlot(user=user, course=self.course, weekday=self.weekday,
                         start_time=self.start_time, end_time=self.end_time, room=self.room)


class Thread(db.Model):
    """A discussion topic on a course's board; replies are Posts."""

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    course = db.relationship("Course", back_populates="threads")
    author = db.relationship("User")

    # Replies read top to bottom, oldest first. Deleting a thread deletes its replies.
    posts = db.relationship(
        "Post", back_populates="thread", order_by="Post.created_at",
        cascade="all, delete-orphan",
    )

    @property
    def reply_count(self):
        return len(self.posts)

    def __repr__(self):
        return f"<Thread {self.title!r}>"


class Post(db.Model):
    """A reply in a thread, optionally with one attached file.

    The attachment is a Resource, so forum uploads reuse the library's upload
    code and safety checks instead of duplicating them.
    """

    id = db.Column(db.Integer, primary_key=True)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    thread_id = db.Column(db.Integer, db.ForeignKey("thread.id"), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    attachment_resource_id = db.Column(db.Integer, db.ForeignKey("resource.id"))
    thread = db.relationship("Thread", back_populates="posts")
    author = db.relationship("User")
    attachment = db.relationship("Resource")

    def __repr__(self):
        return f"<Post {self.id} in thread {self.thread_id}>"
