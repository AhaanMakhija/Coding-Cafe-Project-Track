"""Tests for `flask setup-email` (app/email_setup.py). A fake Gmail stands in for the real one."""

import smtplib

import pytest

from app import email_setup
from app.email_setup import clean_app_password, looks_like_app_password, update_env_file

ADDRESS = "orbit.demo@gmail.com"
PASSWORD = "abcd efgh ijkl mnop"


class FakeGmail:
    """Records what would have been sent. Set `refuse_login` to act like a wrong password."""

    sent = []
    refuse_login = False

    def __init__(self, host, port, timeout):
        assert (host, port) == ("smtp.gmail.com", 587)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self):
        pass

    def login(self, username, password):
        if FakeGmail.refuse_login:
            raise smtplib.SMTPAuthenticationError(535, b"Username and Password not accepted")
        assert password == "abcdefghijklmnop"  # spaces removed

    def send_message(self, message):
        FakeGmail.sent.append(message)


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text("# Copied from .env.example\n# MAIL_SERVER=smtp.gmail.com\n# MAIL_PASSWORD=\n"
                    "STAFF_SIGNUP_CODE=faculty\n", encoding="utf-8")
    monkeypatch.setattr(email_setup, "ENV_FILE", str(path))
    monkeypatch.setattr(smtplib, "SMTP", FakeGmail)
    FakeGmail.sent, FakeGmail.refuse_login = [], False
    return path


def run(app, *args, **kwargs):
    return app.test_cli_runner().invoke(args=["setup-email", *args], **kwargs)


def test_good_details_send_a_test_email_then_save(app, env_file):
    result = run(app, input=f"{ADDRESS}\n{PASSWORD}\n")
    assert result.exit_code == 0, result.output
    [message] = FakeGmail.sent
    assert message["To"] == ADDRESS and message["Subject"] == "ORBIT can send email"

    text = env_file.read_text(encoding="utf-8")
    assert "MAIL_SERVER=smtp.gmail.com" in text and "# MAIL_SERVER" not in text  # replaced in place
    assert "MAIL_PASSWORD=abcdefghijklmnop" in text
    assert f'MAIL_SENDER="ORBIT <{ADDRESS}>"' in text
    assert "STAFF_SIGNUP_CODE=faculty" in text  # other settings kept
    assert PASSWORD not in result.output and "abcdefghijklmnop" not in result.output  # never echoed


def test_wrong_password_saves_nothing(app, env_file):
    FakeGmail.refuse_login = True
    before = env_file.read_text(encoding="utf-8")
    result = run(app, "--address", ADDRESS, "--password", PASSWORD)
    assert result.exit_code == 1
    assert "Gmail refused that address and app password" in result.output
    assert env_file.read_text(encoding="utf-8") == before


@pytest.mark.parametrize("password", ["my-normal-password", "abcd efgh ijkl", "abcd efgh ijkl mnop q"])
def test_not_an_app_password_is_refused_before_contacting_gmail(app, env_file, password):
    result = run(app, "--address", ADDRESS, "--password", password)
    assert result.exit_code == 1 and "16 letters" in result.output
    assert FakeGmail.sent == []


def test_bad_address_is_refused(app, env_file):
    result = run(app, "--address", "not-an-email", "--password", PASSWORD)
    assert result.exit_code == 1 and "doesn't look like an email" in result.output


def test_no_internet_gives_a_clear_message(app, env_file, monkeypatch):
    def offline(*args, **kwargs):
        raise OSError("Network is unreachable")
    monkeypatch.setattr(smtplib, "SMTP", offline)
    result = run(app, "--address", ADDRESS, "--password", PASSWORD)
    assert result.exit_code == 1 and "Couldn't reach Gmail" in result.output


def test_update_env_file_creates_the_file_and_adds_missing_keys(tmp_path):
    path = tmp_path / ".env"
    update_env_file(path, {"MAIL_PORT": 587})
    update_env_file(path, {"MAIL_PORT": 465, "MAIL_SERVER": "smtp.gmail.com"})
    assert path.read_text(encoding="utf-8") == "MAIL_PORT=465\nMAIL_SERVER=smtp.gmail.com\n"


def test_app_password_helpers():
    assert clean_app_password(" abcd efgh\tijkl mnop ") == "abcdefghijklmnop"
    assert looks_like_app_password("abcdefghijklmnop")
    assert not looks_like_app_password("abcd1234efgh5678")
