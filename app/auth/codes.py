"""One-time codes for verifying an email address, like "482913".

How it works:
- new_code() makes a random 6-digit code, stores a hash of it, and returns the
  code so it can be emailed. Only the hash is kept, so someone who reads the
  database still can't verify an account.
- check_code() compares what the user typed with that hash.

Why it's safe with only a million possible codes: each code works for 10
minutes and allows 5 tries, so a guesser has a 5 in 1,000,000 chance before
they need a new code, and new codes are limited to one a minute.
"""

import hashlib
import hmac
import secrets
from datetime import timedelta

from flask import current_app

from app.models import EmailCode, utc_naive

CODE_LIFETIME = timedelta(minutes=10)
MAX_TRIES = 5


class CodeError(Exception):
    """The typed code can't verify the account. `reason` says why:

    "wrong"   - not the code we sent (tries_left says how many tries remain)
    "expired" - older than CODE_LIFETIME
    "missing" - no code to check: never sent, used up, or sent to an old email
    """

    def __init__(self, reason, tries_left=0):
        super().__init__(reason)
        self.reason = reason
        self.tries_left = tries_left


def _hash(code):
    # Keyed with SECRET_KEY: without the key, a database copy can't be used to
    # try all million codes offline.
    return hmac.new(current_app.config["SECRET_KEY"].encode(), code.encode(), hashlib.sha256).hexdigest()


def new_code(user):
    """Give `user` a fresh code (replacing any old one) and return it. The caller commits."""
    code = f"{secrets.randbelow(1_000_000):06d}"  # secrets, not random: unpredictable
    user.email_code = EmailCode(email=user.email, code_hash=_hash(code),
                                expires_at=utc_naive() + CODE_LIFETIME, tries_left=MAX_TRIES)
    return code


def check_code(user, typed):
    """Use up `user`'s code if `typed` matches it. The caller commits either way.

    Raises:
        CodeError: if the code is wrong, expired or missing. A wrong guess uses
        up one try, and the last wrong try deletes the code.
    """
    record = user.email_code
    if record is None or record.email != user.email:
        raise CodeError("missing")
    if record.expires_at < utc_naive():
        user.email_code = None
        raise CodeError("expired")
    # compare_digest takes the same time however many characters match.
    if not hmac.compare_digest(record.code_hash, _hash(typed)):
        record.tries_left -= 1
        if record.tries_left <= 0:
            user.email_code = None
        raise CodeError("wrong", tries_left=record.tries_left)
    user.email_code = None  # a code works once
