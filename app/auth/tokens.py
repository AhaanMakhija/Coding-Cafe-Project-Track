"""Signed links for emails: "verify your email" and "reset your password".

A token is the user's id plus a check value, signed with SECRET_KEY by
itsdangerous (installed with Flask). Nobody can make or change one without the
key, and nothing has to be stored in the database. Each link stops working when:

- it is older than its max age (3 days to verify, 1 hour to reset), or
- the check value no longer matches: a verify link is tied to the email it was
  sent to, and a reset link to the current password, so once the password is
  reset the same link can't be used again.
"""

from datetime import timedelta

from flask import current_app
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.extensions import db
from app.models import User

PURPOSES = {
    # purpose: (how long the link works, the user value it must still match)
    "verify-email": (timedelta(days=3), lambda user: user.email),
    "reset-password": (timedelta(hours=1), lambda user: user.password_fingerprint),
}


class TokenError(Exception):
    """The link is broken, was changed, has expired or was already used."""

    def __init__(self, expired=False):
        super().__init__("expired" if expired else "invalid")
        self.expired = expired


def _serializer(purpose):
    # The salt keeps purposes apart: a verify token can't be used as a reset token.
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=purpose)


def make_token(user, purpose):
    _, check = PURPOSES[purpose]
    return _serializer(purpose).dumps({"id": user.id, "check": check(user)})


def read_token(token, purpose):
    """Return the User a token was made for.

    Raises:
        TokenError: with .expired True if it is too old, False if it is invalid
        or no longer matches the account.
    """
    max_age, check = PURPOSES[purpose]
    try:
        data = _serializer(purpose).loads(token, max_age=int(max_age.total_seconds()))
    except SignatureExpired as error:
        raise TokenError(expired=True) from error
    except BadSignature as error:
        raise TokenError() from error

    user = db.session.get(User, data.get("id")) if isinstance(data, dict) else None
    if user is None or check(user) != data.get("check"):
        raise TokenError()
    return user
