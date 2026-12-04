"""Tests for the 6-digit email codes that verify a new account (app/auth/codes.py)."""

import re
from datetime import timedelta

import pytest

from app.auth import codes
from app.extensions import db
from app.mail import read_outbox
from app.models import EmailCode, User, utc_naive

SIGNUP = {"name": "Nia New", "email": "nia@plaksha.edu.in", "password": "long-enough-pw",
          "confirm": "long-enough-pw"}


def emailed_code():
    """The code in the newest email."""
    return re.search(r"^\s+(\d{6})$", read_outbox()[0]["body"], re.MULTILINE).group(1)


def wrong(code):
    """A 6-digit code that isn't `code`."""
    return f"{(int(code) + 1) % 1_000_000:06d}"


def nia():
    return db.session.scalar(db.select(User).filter_by(email="nia@plaksha.edu.in"))


@pytest.fixture
def signed_up(client):
    client.post("/auth/signup", data=SIGNUP)
    return emailed_code()


def test_signup_emails_a_six_digit_code(signed_up):
    [email] = read_outbox()
    assert email["subject"] == f"{signed_up} is your ORBIT code"
    assert "10 minutes" in email["body"]


def test_only_a_hash_of_the_code_is_stored(signed_up):
    record = db.session.get(EmailCode, nia().id)
    assert signed_up not in record.code_hash and len(record.code_hash) == 64


def test_right_code_verifies_the_account(client, signed_up):
    response = client.post("/auth/verify", data={"code": signed_up})
    assert response.status_code == 302 and response.headers["Location"] == "/auth/profile"
    assert nia().is_verified
    assert nia().email_code is None  # used up
    assert client.get("/courses/").status_code == 200


def test_spaces_in_the_code_are_ignored(client, signed_up):
    client.post("/auth/verify", data={"code": f" {signed_up[:3]} {signed_up[3:]} "})
    assert nia().is_verified


def test_wrong_code_counts_down_the_tries(client, signed_up):
    response = client.post("/auth/verify", data={"code": wrong(signed_up)})
    assert response.status_code == 400
    assert "4 tries left" in response.get_data(as_text=True)
    assert not nia().is_verified


def test_fifth_wrong_code_uses_it_up(client, signed_up):
    for _ in range(codes.MAX_TRIES):
        response = client.post("/auth/verify", data={"code": wrong(signed_up)})
    assert "that was the last try" in response.get_data(as_text=True)
    # Now even the right code is refused until a new one is sent.
    response = client.post("/auth/verify", data={"code": signed_up})
    assert "Send a new one" in response.get_data(as_text=True)
    assert not nia().is_verified


def test_expired_code_is_refused(client, signed_up):
    nia().email_code.expires_at = utc_naive() - timedelta(seconds=1)
    db.session.commit()
    response = client.post("/auth/verify", data={"code": signed_up})
    assert "That code has expired" in response.get_data(as_text=True)
    assert not nia().is_verified


@pytest.mark.parametrize("typed", ["", "12345", "1234567", "abcdef"])
def test_code_must_be_six_digits(client, signed_up, typed):
    response = client.post("/auth/verify", data={"code": typed})
    assert response.status_code == 400
    assert nia().email_code.tries_left == codes.MAX_TRIES  # not a real guess, so no try used


def test_a_new_code_replaces_the_old_one(client, signed_up):
    with client.session_transaction() as session:
        session["last_verify_email"] -= 61  # pretend a minute has passed
    client.post("/auth/verify/resend")
    new = emailed_code()
    if new != signed_up:  # 1 in a million they match
        client.post("/auth/verify", data={"code": signed_up})
        assert not nia().is_verified
    client.post("/auth/verify", data={"code": new})
    assert nia().is_verified


def test_code_for_an_old_email_stops_working(client, signed_up):
    nia().email = "changed@plaksha.edu.in"
    db.session.commit()
    response = client.post("/auth/verify", data={"code": signed_up})
    assert "work any more" in response.get_data(as_text=True)


def test_verify_page_has_the_code_box(client, signed_up):
    page = client.get("/auth/verify").get_data(as_text=True)
    assert 'autocomplete="one-time-code"' in page and 'inputmode="numeric"' in page


def test_resend_wait_is_handed_to_the_live_countdown(client, signed_up):
    # Just signed up, so a new code has to wait; resend-timer.js counts down from this number.
    page = client.get("/auth/verify").get_data(as_text=True)
    wait = int(re.search(r'data-wait-seconds="(\d+)"', page).group(1))
    assert 0 < wait <= 60
    assert "js/resend-timer.js" in page


def test_demo_inbox_is_off_unless_switched_on(client, signed_up):
    assert "Demo inbox" not in client.get("/auth/verify").get_data(as_text=True)


def test_demo_inbox_shows_my_own_email_with_the_code(app, client, make_user):
    app.config["DEMO_INBOX"] = True
    # Someone else's email is in the outbox too, and must never show.
    other = make_user(email="other@plaksha.edu.in", verified=False)
    with app.test_request_context():
        from app.auth.routes import send_verification
        send_verification(other)
    other_code = emailed_code()

    client.post("/auth/signup", data=SIGNUP)
    mine = emailed_code()
    page = client.get("/auth/verify").get_data(as_text=True)
    assert "Demo inbox" in page and mine in page
    assert other_code not in page or other_code == mine  # 1 in a million they match


def test_demo_inbox_is_never_used_with_a_real_mail_server(app, client, signed_up):
    app.config.update(DEMO_INBOX=True, MAIL_SERVER="smtp.example.com")
    assert "Demo inbox" not in client.get("/auth/verify").get_data(as_text=True)


def test_codes_are_random(app, make_user):
    user = make_user(verified=False)
    with app.test_request_context():
        made = {codes.new_code(user) for _ in range(20)}
    assert len(made) > 1 and all(re.fullmatch(r"\d{6}", c) for c in made)
