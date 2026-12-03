"""Tests for email: sending, verifying sign-ups, password reset, lockout and settings."""

import re
import smtplib
from datetime import timedelta

import pytest

from app.auth import tokens
from app.auth.tokens import TokenError, make_token, read_token
from app.extensions import db
from app.mail import MailError, read_outbox, send_email
from app.models import MAX_FAILED_LOGINS, User, utc_naive
from conftest import TEST_PASSWORD, log_in

SIGNUP = {"name": "Nia New", "email": "nia@plaksha.edu.in", "password": "long-enough-pw",
          "confirm": "long-enough-pw"}


def last_link(path):
    """The newest emailed link whose path starts with `path`, e.g. "/auth/verify/"."""
    for email in read_outbox():
        match = re.search(r"http://localhost(" + re.escape(path) + r"\S+)", email["body"])
        if match:
            return match.group(1)
    raise AssertionError(f"no {path} link in the outbox")


def wrong_login(client, user, times=1):
    for _ in range(times):
        response = client.post("/auth/login", data={"email": user.email, "password": "wrong-password"})
    return response


@pytest.fixture
def student(make_user):
    return make_user()


# --- Sending ----------------------------------------------------------------------

def test_without_a_mail_server_emails_go_to_the_outbox(app):
    with app.test_request_context():
        send_email("a@b.edu", "Hello", "email/verify.txt", user=User(name="A"), link="http://x/1")
    [email] = read_outbox()
    assert email["to"] == "a@b.edu" and email["subject"] == "Hello"
    assert "Hi A," in email["body"] and "http://x/1" in email["body"]


def test_outbox_lists_newest_first_and_is_empty_at_first(app):
    assert read_outbox() == []
    with app.test_request_context():
        for subject in ("first", "second"):
            send_email("a@b.edu", subject, "email/verify.txt", user=User(name="A"), link="x")
    assert [e["subject"] for e in read_outbox()] == ["second", "first"]


class FakeSMTP:
    """Stands in for smtplib.SMTP and records what ORBIT asked it to do."""

    calls = []
    fail = False

    def __init__(self, host, port, timeout):
        self.calls.append(("connect", host, port))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self):
        self.calls.append(("starttls",))

    def login(self, username, password):
        self.calls.append(("login", username))

    def send_message(self, message):
        if self.fail:
            raise smtplib.SMTPRecipientsRefused({})
        self.calls.append(("send", message["To"]))


@pytest.fixture
def smtp(app, monkeypatch):
    FakeSMTP.calls, FakeSMTP.fail = [], False
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    app.config.update(MAIL_SERVER="smtp.example.edu", MAIL_USERNAME="orbit@example.edu")
    return FakeSMTP


def test_with_a_mail_server_emails_are_sent_over_tls(app, smtp):
    with app.test_request_context():
        send_email("a@b.edu", "Hi", "email/reset.txt", user=User(name="A"), link="x")
    assert smtp.calls == [("connect", "smtp.example.edu", 587), ("starttls",),
                          ("login", "orbit@example.edu"), ("send", "a@b.edu")]
    assert read_outbox() == []


def test_mail_server_errors_become_mail_error(app, smtp):
    smtp.fail = True
    with app.test_request_context(), pytest.raises(MailError):
        send_email("a@b.edu", "Hi", "email/reset.txt", user=User(name="A"), link="x")


def test_signup_still_works_when_email_fails(client, smtp):
    smtp.fail = True
    response = client.post("/auth/signup", data=SIGNUP, follow_redirects=True)
    assert "send the email" in response.get_data(as_text=True)
    assert db.session.scalar(db.select(User)) is not None


def test_outbox_page_shows_emails_with_clickable_links(client):
    client.post("/auth/signup", data=SIGNUP)
    page = client.get("/dev/outbox").get_data(as_text=True)
    assert "Verify your ORBIT email" in page and '<a href="http://localhost/auth/verify/' in page


def test_outbox_page_is_hidden_outside_development(app, client, smtp):
    assert client.get("/dev/outbox").status_code == 404  # real email is set up
    app.config["MAIL_SERVER"] = ""
    app.testing = False  # and not running with --debug
    assert client.get("/dev/outbox").status_code == 404


# --- Verifying a new account -----------------------------------------------------------

def test_signup_emails_a_verification_link(client):
    client.post("/auth/signup", data=SIGNUP)
    [email] = read_outbox()
    assert email["to"] == "nia@plaksha.edu.in" and "Nia New" in email["body"]


def test_unverified_accounts_are_sent_to_check_their_email(client):
    client.post("/auth/signup", data=SIGNUP)
    for page in ("/", "/courses/", "/calendar/", "/auth/profile", "/admin/"):
        response = client.get(page)
        assert response.status_code == 302 and response.headers["Location"] == "/auth/verify", page


def test_unverified_user_can_fix_a_mistyped_email(client):
    client.post("/auth/signup", data={**SIGNUP, "email": "nia@plaksha.edu.inn"})
    assert client.get("/auth/settings").status_code == 200
    response = client.post("/auth/settings/details", data={"name": "Nia New", "email": "nia@plaksha.edu.in"})
    assert response.headers["Location"] == "/auth/verify"
    assert read_outbox()[0]["to"] == "nia@plaksha.edu.in"
    client.get(last_link("/auth/verify/"))
    assert db.session.scalar(db.select(User)).is_verified


def test_clicking_the_link_verifies_the_account(client):
    client.post("/auth/signup", data=SIGNUP)
    response = client.get(last_link("/auth/verify/"))
    assert response.headers["Location"] == "/auth/profile"
    assert db.session.scalar(db.select(User)).is_verified
    assert client.get("/courses/").status_code == 200


def test_link_works_without_being_logged_in(client):
    client.post("/auth/signup", data=SIGNUP)
    link = last_link("/auth/verify/")
    client.post("/auth/logout")
    response = client.get(link, follow_redirects=True)
    assert "Email verified" in response.get_data(as_text=True)
    assert response.request.path == "/auth/login"


def test_using_the_link_twice_is_harmless(client):
    client.post("/auth/signup", data=SIGNUP)
    link = last_link("/auth/verify/")
    client.get(link)
    assert "already verified" in client.get(link, follow_redirects=True).get_data(as_text=True)


def test_verified_user_visiting_the_check_email_page_goes_to_profile(client, student):
    log_in(client, student)
    assert client.get("/auth/verify").headers["Location"] == "/auth/profile"
    assert client.post("/auth/verify/resend").headers["Location"] == "/auth/profile"


@pytest.mark.parametrize("token", ["nonsense", "a.b.c"])
def test_broken_links_get_a_clear_page(client, token):
    response = client.get(f"/auth/verify/{token}")
    assert response.status_code == 400 and b"That link didn" in response.data


def test_tampered_token_is_rejected(app, student):
    with app.test_request_context():
        token = make_token(student, "verify-email")
        with pytest.raises(TokenError):
            read_token(token[:-2] + ("AA" if token[-2:] != "AA" else "BB"), "verify-email")


def test_expired_link(client, monkeypatch):
    client.post("/auth/signup", data=SIGNUP)
    link = last_link("/auth/verify/")
    monkeypatch.setitem(tokens.PURPOSES, "verify-email",
                        (timedelta(seconds=-1), tokens.PURPOSES["verify-email"][1]))
    response = client.get(link)
    assert response.status_code == 400 and b"This link has expired." in response.data


def test_a_verify_link_cannot_reset_a_password(app, student):
    with app.test_request_context():
        token = make_token(student, "verify-email")
        with pytest.raises(TokenError):
            read_token(token, "reset-password")


def test_link_for_an_old_email_stops_working(client):
    client.post("/auth/signup", data=SIGNUP)
    link = last_link("/auth/verify/")
    user = db.session.scalar(db.select(User))
    user.email = "changed@plaksha.edu.in"
    db.session.commit()
    assert client.get(link).status_code == 400


def test_resend_waits_a_minute_between_emails(client):
    client.post("/auth/signup", data=SIGNUP)
    response = client.post("/auth/verify/resend", follow_redirects=True)
    assert "Please wait" in response.get_data(as_text=True)
    assert len(read_outbox()) == 1

    with client.session_transaction() as session:
        session["last_verify_email"] -= 61  # pretend a minute has passed
    response = client.post("/auth/verify/resend", follow_redirects=True)
    assert "Sent a new link" in response.get_data(as_text=True)
    assert len(read_outbox()) == 2


def test_check_email_page_disables_the_button_while_waiting(client):
    client.post("/auth/signup", data=SIGNUP)
    page = client.get("/auth/verify").get_data(as_text=True)
    assert "disabled" in page and "Open the outbox" in page


# --- Forgotten password -------------------------------------------------------------

def test_login_page_links_to_forgot_password(client):
    assert b'href="/auth/forgot"' in client.get("/auth/login").data


def test_forgot_password_emails_a_reset_link(client, student):
    response = client.post("/auth/forgot", data={"email": " Student@Plaksha.edu.in "})
    assert response.headers["Location"] == "/auth/login"
    [email] = read_outbox()
    assert email["subject"] == "Reset your ORBIT password" and "/auth/reset/" in email["body"]


def test_unknown_email_gets_the_same_answer_and_no_email(client):
    response = client.post("/auth/forgot", data={"email": "nobody@plaksha.edu.in"}, follow_redirects=True)
    assert "If nobody@plaksha.edu.in has an ORBIT account" in response.get_data(as_text=True)
    assert read_outbox() == []


def test_forgot_password_waits_between_emails(client, student):
    client.post("/auth/forgot", data={"email": student.email})
    response = client.post("/auth/forgot", data={"email": student.email})
    assert b"Please wait" in response.data and len(read_outbox()) == 1


def test_forgot_password_shows_mail_errors(client, student, smtp):
    smtp.fail = True
    response = client.post("/auth/forgot", data={"email": student.email})
    assert b"send the email" in response.data


def test_reset_link_sets_a_new_password(client, student):
    client.post("/auth/forgot", data={"email": student.email})
    link = last_link("/auth/reset/")
    assert b"Choose a new password." in client.get(link).data

    response = client.post(link, data={"password": "a-brand-new-one", "confirm": "a-brand-new-one"})
    assert response.headers["Location"] == "/auth/login"
    assert client.post("/auth/login", data={"email": student.email, "password": TEST_PASSWORD}).status_code == 401
    assert client.post("/auth/login", data={"email": student.email, "password": "a-brand-new-one"}).status_code == 302


def test_reset_link_works_only_once(client, student):
    client.post("/auth/forgot", data={"email": student.email})
    link = last_link("/auth/reset/")
    client.post(link, data={"password": "a-brand-new-one", "confirm": "a-brand-new-one"})
    response = client.get(link)
    assert response.status_code == 400 and b"already used" in response.data


def test_reset_form_checks_the_new_password(client, student):
    client.post("/auth/forgot", data={"email": student.email})
    response = client.post(last_link("/auth/reset/"), data={"password": "short", "confirm": "short"})
    assert b"at least 8 characters" in response.data


def test_expired_reset_link(client, student, monkeypatch):
    client.post("/auth/forgot", data={"email": student.email})
    monkeypatch.setitem(tokens.PURPOSES, "reset-password",
                        (timedelta(seconds=-1), tokens.PURPOSES["reset-password"][1]))
    response = client.get(last_link("/auth/reset/"))
    assert b"expired" in response.data and b'href="/auth/forgot"' in response.data


def test_reset_verifies_and_unlocks_the_account(client, make_user):
    user = make_user(verified=False)
    wrong_login(client, user, MAX_FAILED_LOGINS)
    client.post("/auth/forgot", data={"email": user.email})
    client.post(last_link("/auth/reset/"), data={"password": "a-brand-new-one", "confirm": "a-brand-new-one"})
    assert user.is_verified and user.lock_minutes_left() == 0


def test_reset_while_logged_in_logs_you_out(client, student):
    log_in(client, student)
    client.post("/auth/forgot", data={"email": student.email})
    client.post(last_link("/auth/reset/"), data={"password": "a-brand-new-one", "confirm": "a-brand-new-one"})
    assert client.get("/courses/").status_code == 302


# --- Locking after too many wrong passwords -----------------------------------------

def test_account_locks_after_too_many_wrong_passwords(client, student):
    assert wrong_login(client, student, MAX_FAILED_LOGINS - 1).status_code == 401
    assert wrong_login(client, student).status_code == 401  # this one locks it
    # Now even the right password is refused until the lock ends.
    response = client.post("/auth/login", data={"email": student.email, "password": TEST_PASSWORD})
    assert response.status_code == 429
    assert b"locked for 15 more minutes" in response.data


def test_lock_ends_after_fifteen_minutes(client, student):
    wrong_login(client, student, MAX_FAILED_LOGINS)
    student.locked_until = utc_naive() - timedelta(seconds=1)
    db.session.commit()
    assert client.post("/auth/login", data={"email": student.email, "password": TEST_PASSWORD}).status_code == 302


def test_correct_password_resets_the_count(client, student):
    wrong_login(client, student, MAX_FAILED_LOGINS - 1)
    log_in(client, student)
    client.post("/auth/logout")
    assert wrong_login(client, student, MAX_FAILED_LOGINS - 1).status_code == 401  # not locked


def test_lock_minutes_left_rounds_up(student):
    now = utc_naive()
    student.locked_until = now + timedelta(minutes=1, seconds=1)
    assert student.lock_minutes_left(now) == 2
    assert student.lock_minutes_left(now + timedelta(minutes=2)) == 0


def test_one_minute_left_is_singular(client, student):
    student.locked_until = utc_naive() + timedelta(seconds=30)
    db.session.commit()
    response = client.post("/auth/login", data={"email": student.email, "password": TEST_PASSWORD})
    assert b"locked for 1 more minute." in response.data


# --- Changing a password logs out old sessions -------------------------------------

def test_old_login_cookies_stop_working_after_a_password_change(app, student):
    laptop, phone = app.test_client(), app.test_client()
    log_in(laptop, student)
    log_in(phone, student)
    student.set_password("a-brand-new-one")
    db.session.commit()
    assert laptop.get("/courses/").status_code == 302
    assert phone.get("/courses/").status_code == 302


@pytest.mark.parametrize("cookie_id", ["1", "abc:def", "1:wrong", ":", "999:x"])
def test_bad_login_cookie_values_mean_logged_out(app, student, cookie_id):
    from app.models import load_user
    assert load_user(cookie_id) is None


# --- Account settings ---------------------------------------------------------------

def test_settings_needs_login(client):
    assert client.get("/auth/settings").status_code == 302


def test_profile_links_to_settings(client, student):
    log_in(client, student)
    assert b'href="/auth/settings"' in client.get("/auth/profile").data


def test_change_your_name(client, student):
    log_in(client, student)
    response = client.post("/auth/settings/details", data={"name": "Sam S.", "email": student.email})
    assert response.headers["Location"] == "/auth/settings"
    assert student.name == "Sam S." and student.is_verified


def test_changing_email_needs_verifying_again(client, student):
    log_in(client, student)
    response = client.post("/auth/settings/details", data={"name": student.name, "email": "Sam@plaksha.edu.in"})
    assert response.headers["Location"] == "/auth/verify"
    assert student.email == "sam@plaksha.edu.in" and not student.is_verified
    assert read_outbox()[0]["to"] == "sam@plaksha.edu.in"
    client.get(last_link("/auth/verify/"))
    assert student.is_verified


def test_email_change_reports_mail_errors(client, student, smtp):
    smtp.fail = True
    log_in(client, student)
    response = client.post("/auth/settings/details", data={"name": student.name, "email": "x@plaksha.edu.in"},
                           follow_redirects=True)
    assert "send the email" in response.get_data(as_text=True)


def test_cannot_take_someone_elses_email(client, student, make_user):
    other = make_user(email="other@plaksha.edu.in")
    log_in(client, student)
    response = client.post("/auth/settings/details", data={"name": "x", "email": other.email})
    assert response.status_code == 400 and b"Another account already uses this email." in response.data


def change_password(client, current=TEST_PASSWORD, new="a-brand-new-one", confirm=None):
    return client.post("/auth/settings/password", data={
        "current_password": current, "password": new, "confirm": confirm or new})


def test_change_password_keeps_you_logged_in_here_only(app, client, student):
    other_device = app.test_client()
    log_in(other_device, student)
    log_in(client, student)
    assert change_password(client).headers["Location"] == "/auth/settings"
    assert client.get("/courses/").status_code == 200
    assert other_device.get("/courses/").status_code == 302
    assert student.check_password("a-brand-new-one")


@pytest.mark.parametrize("kwargs, message", [
    ({"current": "not-my-password"}, b"That isn&#39;t your current password."),
    ({"new": "short"}, b"at least 8 characters"),
    ({"confirm": "different-one"}, b"Passwords must match."),
])
def test_change_password_errors(client, student, kwargs, message):
    log_in(client, student)
    response = change_password(client, **kwargs)
    assert response.status_code == 400 and message in response.data
    assert student.check_password(TEST_PASSWORD)


# --- Admins and email ---------------------------------------------------------------

@pytest.fixture
def admin(make_user):
    return make_user(email="admin@plaksha.edu.in", role="admin", name="Ada Admin")


def admin_edit(client, user, **overrides):
    data = {"name": user.name, "email": user.email, "role": user.role, "new_password": "",
            "email_verified": "y" if user.is_verified else ""}
    data.update(overrides)
    return client.post(f"/admin/users/{user.id}", data=data)


def test_admin_sees_unverified_and_locked_accounts(client, admin, make_user):
    user = make_user(verified=False)
    user.locked_until = utc_naive() + timedelta(minutes=5)
    db.session.commit()
    log_in(client, admin)
    page = client.get("/admin/").get_data(as_text=True)
    assert "Unverified" in page and "Locked" in page
    page = client.get(f"/admin/users/{user.id}").get_data(as_text=True)
    assert "Not verified" in page and "5 more minutes" in page


def test_admin_can_verify_and_unverify_an_email(client, admin, make_user):
    user = make_user(verified=False)
    log_in(client, admin)
    admin_edit(client, user, email_verified="y")
    assert user.is_verified
    admin_edit(client, user, email_verified="")
    assert not user.is_verified


def test_admin_can_unlock_an_account(client, admin, student):
    wrong_login(client, student, MAX_FAILED_LOGINS)
    log_in(client, admin)
    response = admin_edit(client, student, unlock="y")
    assert response.status_code == 302 and student.lock_minutes_left() == 0


def test_admin_new_password_also_unlocks(client, admin, student):
    wrong_login(client, student, MAX_FAILED_LOGINS)
    log_in(client, admin)
    admin_edit(client, student, new_password="set-by-admin")
    assert student.lock_minutes_left() == 0


def test_forgot_password_page_loads(client):
    page = client.get("/auth/forgot").get_data(as_text=True)
    assert "Reset it by email." in page and 'href="/dev/outbox"' in page


def test_resend_reports_mail_errors(client, smtp):
    client.post("/auth/signup", data=SIGNUP)
    smtp.fail = True
    with client.session_transaction() as session:
        session["last_verify_email"] = 0  # skip the one-minute wait
    response = client.post("/auth/verify/resend", follow_redirects=True)
    assert "send the email just now" in response.get_data(as_text=True)


# --- Verification switched off (e.g. a demo on the local Wi-Fi) ----------------------

@pytest.fixture
def no_verification(app):
    app.config["REQUIRE_EMAIL_VERIFICATION"] = False


def test_without_verification_new_accounts_are_ready_at_once(client, no_verification):
    response = client.post("/auth/signup", data=SIGNUP)
    assert response.headers["Location"] == "/auth/profile"
    assert db.session.scalar(db.select(User)).is_verified
    assert client.get("/courses/").status_code == 200
    assert client.get("/auth/verify").headers["Location"] == "/auth/profile"
    assert read_outbox() == []  # no email sent


def test_without_verification_old_unverified_accounts_are_let_in(client, make_user, no_verification):
    log_in(client, make_user(verified=False))
    assert client.get("/courses/").status_code == 200


def test_without_verification_changing_email_sends_nothing(client, student, no_verification):
    log_in(client, student)
    response = client.post("/auth/settings/details", data={"name": student.name, "email": "new@plaksha.edu.in"})
    assert response.headers["Location"] == "/auth/settings"
    assert student.is_verified and read_outbox() == []
    assert "verification link" not in client.get("/auth/settings").get_data(as_text=True)


def test_forgot_password_link_is_hidden_when_no_email_can_arrive(app, client):
    app.testing = False  # no --debug, so no outbox page, and no mail server
    assert b"Forgot password?" not in client.get("/auth/login").data
    app.config["MAIL_SERVER"] = "smtp.example.edu"
    assert b"Forgot password?" in client.get("/auth/login").data
