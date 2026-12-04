"""Configuration classes for ORBIT.

create_app() takes one of these classes, so the same code can run with
development settings or with test settings without any edits.
"""

import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    """Default settings used when running the app locally."""

    # Signs session cookies and protects forms (CSRF). Read from the
    # environment in production; the fallback is only for local development.
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")

    # One SQLite file in the instance/ folder (git-ignored).
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", "sqlite:///" + os.path.join(BASE_DIR, "instance", "orbit.db")
    )

    # Codes that must be typed to sign up as staff or as an admin. "staff" and
    # "admin" are for the local demo only: anywhere real, set them to long secrets.
    STAFF_SIGNUP_CODE = os.environ.get("STAFF_SIGNUP_CODE", "staff")
    ADMIN_SIGNUP_CODE = os.environ.get("ADMIN_SIGNUP_CODE", "admin")

    # Email (verification and password-reset links). With no MAIL_SERVER, emails are
    # saved to instance/outbox/ instead of sent, and shown at /dev/outbox while
    # running with --debug. For Gmail: MAIL_SERVER=smtp.gmail.com, MAIL_PORT=587,
    # your address as MAIL_USERNAME and an app password as MAIL_PASSWORD.
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    # Gmail shows app passwords as "abcd efgh ijkl mnop"; the spaces aren't part of it.
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "").replace(" ", "")
    MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "1") != "0"
    MAIL_SENDER = os.environ.get("MAIL_SENDER", "ORBIT <no-reply@orbit.local>")

    # New accounts must click an emailed link before using ORBIT. Set
    # REQUIRE_EMAIL_VERIFICATION=0 where no email can be delivered (e.g. a demo on
    # the local Wi-Fi without --debug): accounts are then ready straight away.
    REQUIRE_EMAIL_VERIFICATION = os.environ.get("REQUIRE_EMAIL_VERIFICATION", "1") != "0"
    # DEMO_INBOX=1 shows people the email ORBIT just sent them (with their code) on
    # the "check your email" page, when no mail server is set up. For demos only:
    # it shows the code to whoever signed up, so it doesn't prove they own the address.
    DEMO_INBOX = os.environ.get("DEMO_INBOX", "0") == "1"

    # Uploaded files are stored on disk here, never in the database.
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")

    # Flask rejects any request body larger than this (10 MB) before our code runs.
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024

    # Login cookies: hidden from JavaScript, and not sent when another site
    # submits a form to ORBIT (a second guard against CSRF, after the tokens).
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"


class TestConfig(Config):
    """Settings for pytest: an in-memory database that vanishes after each test."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    # Never real email from tests, even if the shell has Gmail settings: use the outbox.
    MAIL_SERVER = ""
    DEMO_INBOX = False
    WTF_CSRF_ENABLED = False
