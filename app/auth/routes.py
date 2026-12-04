"""Routes for the accounts Blueprint. All URLs here start with /auth."""

import time
from urllib.parse import urlsplit

from flask import current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.auth import bp
from app.auth.codes import CodeError, check_code, new_code
from app.auth.forms import (
    AccountForm, ChangePasswordForm, ForgotPasswordForm, LoginForm, ResetPasswordForm, SignupForm,
    VerifyCodeForm,
)
from app.auth.tokens import TokenError, make_token, read_token
from app.extensions import db
from app.mail import MailError, demo_inbox_for, outbox_page_available, send_email
from app.models import User

# Pages someone who hasn't verified their email yet may still open. Settings is
# one of them, so a typo in the email can be fixed and a new link sent.
OPEN_BEFORE_VERIFYING = {
    "auth.verify_pending", "auth.resend_verification", "auth.verify_email", "auth.logout",
    "auth.forgot_password", "auth.reset_password", "auth.settings", "auth.update_details",
    "auth.change_password", "dev_outbox", "static",
}
# Seconds to wait before another email can be requested from the same browser.
RESEND_WAIT = 60


def is_safe_next_url(target):
    """Allow only links back into this site, e.g. "/auth/profile".

    Without this check, a link like /auth/login?next=https://evil.example could
    send someone to a fake site straight after they log in (an "open redirect").
    """
    if not target or "\\" in target:
        # Browsers read "/\evil.example" as "//evil.example", another site.
        return False
    parts = urlsplit(target)
    return not parts.scheme and not parts.netloc and target.startswith("/")


def wait_before_next_email(kind):
    """Seconds left before this browser may request another `kind` email (0 = go ahead).

    Stops a button being clicked 100 times to flood someone's inbox.
    """
    last = session.get(f"last_{kind}_email", 0)
    return max(0, int(last + RESEND_WAIT - time.time()))


def note_email_sent(kind):
    session[f"last_{kind}_email"] = time.time()


def verification_required():
    return current_app.config["REQUIRE_EMAIL_VERIFICATION"]


def send_verification(user):
    """Email the user a 6-digit code (and a link, as a backup) to verify their address.

    Returns False if sending failed.
    """
    code = new_code(user)
    db.session.commit()
    link = url_for("auth.verify_email", token=make_token(user, "verify-email"), _external=True)
    try:
        send_email(user.email, f"{code} is your ORBIT code", "email/verify.txt",
                   user=user, code=code, link=link)
    except MailError:
        return False
    note_email_sent("verify")
    return True


@bp.before_app_request
def require_verified_email():
    """Until someone clicks the link we emailed, every other page sends them to "check your email"."""
    if (verification_required() and current_user.is_authenticated and not current_user.is_verified
            and request.endpoint and request.endpoint not in OPEN_BEFORE_VERIFYING):
        return redirect(url_for("auth.verify_pending"))
    return None


# --- Signing up and verifying the email --------------------------------------------

@bp.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    form = SignupForm()
    if form.validate_on_submit():
        # Students, or staff and admins who typed the right code (checked by the
        # form, which only accepts these three choices).
        user = User(name=form.name.data, email=form.email.data, role=form.account_type.data)
        user.set_password(form.password.data)
        if not verification_required():
            user.mark_verified()  # verification is switched off: ready straight away
        db.session.add(user)
        db.session.commit()

        login_user(user)
        if user.is_verified:
            flash("Welcome to ORBIT! Your account is ready.", "success")
            return redirect(url_for("auth.profile"))
        if not send_verification(user):
            flash("Your account is ready, but we couldn't send the email. Try “Send a new code”.", "error")
        return redirect(url_for("auth.verify_pending"))

    return render_template("auth/signup.html", form=form)


CODE_PROBLEMS = {
    "expired": "That code has expired. Codes work for 10 minutes, so send a new one.",
    "missing": "That code doesn't work any more. Send a new one.",
}


@bp.route("/verify", methods=["GET", "POST"])
@login_required
def verify_pending():
    """"Check your email" page: type the 6-digit code to finish signing up."""
    user = current_user._get_current_object()
    if user.is_verified or not verification_required():
        return redirect(url_for("auth.profile"))

    form = VerifyCodeForm()
    status = 200
    if form.validate_on_submit():
        try:
            check_code(user, form.code.data)
        except CodeError as error:
            if error.reason != "wrong":
                message = CODE_PROBLEMS[error.reason]
            elif error.tries_left:
                message = f"That code isn't right. {error.tries_left} {'try' if error.tries_left == 1 else 'tries'} left."
            else:
                message = "That code isn't right, and that was the last try. Send a new code."
            form.code.errors.append(message)
            status = 400
        else:
            user.mark_verified()
            db.session.commit()
            flash("Email verified. Welcome to ORBIT!", "success")
            return redirect(url_for("auth.profile"))
        db.session.commit()  # save the used-up try
    elif form.is_submitted():
        status = 400
    return render_template("auth/verify_pending.html", form=form, wait=wait_before_next_email("verify"),
                           show_outbox=outbox_page_available(),
                           demo_email=demo_inbox_for(user.email)), status


@bp.route("/verify/resend", methods=["POST"])
@login_required
def resend_verification():
    if current_user.is_verified:
        return redirect(url_for("auth.profile"))
    wait = wait_before_next_email("verify")
    if wait:
        flash(f"Please wait {wait} seconds before asking for another email.", "warning")
    elif send_verification(current_user):
        flash(f"Sent a new code to {current_user.email}.", "success")
    else:
        flash("We couldn't send the email just now. Please try again in a minute.", "error")
    return redirect(url_for("auth.verify_pending"))


@bp.route("/verify/<token>")
def verify_email(token):
    """The link in the email. Works without being logged in, e.g. on a phone."""
    try:
        user = read_token(token, "verify-email")
    except TokenError as error:
        message = ("This link has expired." if error.expired
                   else "This link doesn't work. It may be incomplete, or for an email you've since changed.")
        return render_template("auth/link_problem.html", message=message, kind="verify"), 400

    if user.is_verified:
        flash("Your email was already verified.", "info")
    else:
        user.mark_verified()
        db.session.commit()
        flash("Email verified. Welcome to ORBIT!", "success")
    return redirect(url_for("auth.profile" if current_user.is_authenticated else "auth.login"))


# --- Logging in and out -------------------------------------------------------------

@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("index"))

    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.lower()
        user = db.session.scalar(db.select(User).filter_by(email=email))

        # Checked before the password, so a locked account can't be guessed at
        # all, even with the right password, until the lock ends.
        minutes = user.lock_minutes_left() if user else 0
        if minutes:
            flash(f"Too many wrong passwords. This account is locked for {minutes} more "
                  f"minute{'s' if minutes != 1 else ''}. Resetting your password unlocks it now.", "error")
            return render_template("auth/login.html", form=form), 429

        # Same message for a wrong email and a wrong password, so the form does
        # not reveal which emails have accounts.
        if user is None or not user.check_password(form.password.data):
            if user:
                user.record_failed_login()
                db.session.commit()
            flash("Incorrect email or password.", "error")
            return render_template("auth/login.html", form=form), 401

        user.clear_failed_logins()
        db.session.commit()
        login_user(user, remember=form.remember.data)
        next_url = request.args.get("next")
        return redirect(next_url if is_safe_next_url(next_url) else url_for("auth.profile"))

    return render_template("auth/login.html", form=form)


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    # POST only, so a link or image on another site cannot log people out.
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# --- Forgotten password -------------------------------------------------------------

@bp.route("/forgot", methods=["GET", "POST"])
def forgot_password():
    form = ForgotPasswordForm()
    if form.validate_on_submit():
        wait = wait_before_next_email("reset")
        if wait:
            flash(f"Please wait {wait} seconds before asking for another email.", "warning")
            return render_template("auth/forgot.html", form=form, show_outbox=outbox_page_available())

        user = db.session.scalar(db.select(User).filter_by(email=form.email.data.lower()))
        if user:
            link = url_for("auth.reset_password", token=make_token(user, "reset-password"), _external=True)
            try:
                send_email(user.email, "Reset your ORBIT password", "email/reset.txt", user=user, link=link)
            except MailError:
                flash("We couldn't send the email just now. Please try again in a minute.", "error")
                return render_template("auth/forgot.html", form=form, show_outbox=outbox_page_available())
        note_email_sent("reset")
        # The same answer whether or not the account exists, so this page can't
        # be used to find out who has an account.
        flash(f"If {form.email.data} has an ORBIT account, a reset link is on its way. "
              "It works for one hour.", "info")
        return redirect(url_for("auth.login"))
    return render_template("auth/forgot.html", form=form, show_outbox=outbox_page_available())


@bp.route("/reset/<token>", methods=["GET", "POST"])
def reset_password(token):
    try:
        user = read_token(token, "reset-password")
    except TokenError as error:
        message = ("This reset link has expired. They work for one hour." if error.expired
                   else "This reset link doesn't work. It may be incomplete or already used.")
        return render_template("auth/link_problem.html", message=message, kind="reset"), 400

    form = ResetPasswordForm()
    if form.validate_on_submit():
        user.set_password(form.password.data)  # also ends every old login
        user.clear_failed_logins()
        if not user.is_verified:
            user.mark_verified()  # they opened a link sent to this address
        db.session.commit()
        if current_user.is_authenticated:
            logout_user()
        flash("Password changed. Log in with your new password.", "success")
        return redirect(url_for("auth.login"))
    return render_template("auth/reset.html", form=form, user=user)


# --- Your own account ---------------------------------------------------------------

@bp.route("/profile")
@login_required
def profile():
    return render_template("auth/profile.html", user=current_user)


def render_settings(account_form=None, password_form=None, status=200):
    user = current_user._get_current_object()
    account_form = account_form or AccountForm(user=user, data={"name": user.name, "email": user.email})
    password_form = password_form or ChangePasswordForm(user=user)
    return render_template("auth/settings.html", account_form=account_form,
                           password_form=password_form), status


@bp.route("/settings")
@login_required
def settings():
    return render_settings()


@bp.route("/settings/details", methods=["POST"])
@login_required
def update_details():
    user = current_user._get_current_object()
    form = AccountForm(user=user)
    if not form.validate_on_submit():
        return render_settings(account_form=form, status=400)

    user.name = form.name.data
    email_changed = form.email.data.lower() != user.email
    if email_changed:
        user.email = form.email.data
        if verification_required():
            # The new address has to be proved too, so the account is unverified until then.
            user.email_verified_at = None
    db.session.commit()

    if email_changed and not user.is_verified:
        if not send_verification(user):
            flash("Saved, but we couldn't send the email. Try “Send a new code”.", "error")
        return redirect(url_for("auth.verify_pending"))
    flash("Saved your details.", "success")
    return redirect(url_for("auth.settings"))


@bp.route("/settings/password", methods=["POST"])
@login_required
def change_password():
    user = current_user._get_current_object()
    form = ChangePasswordForm(user=user)
    if not form.validate_on_submit():
        return render_settings(password_form=form, status=400)

    user.set_password(form.password.data)
    db.session.commit()
    # The new password logs out every other device. Logging in again here gives
    # this browser a cookie with the new fingerprint, so you stay logged in.
    login_user(user)
    flash("Password changed. You've been logged out everywhere else.", "success")
    return redirect(url_for("auth.settings"))
