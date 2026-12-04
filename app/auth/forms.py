"""Forms for the accounts pages. Flask-WTF validates input and adds a CSRF token."""

import hmac

from flask import current_app
from flask_wtf import FlaskForm
from wtforms import (
    BooleanField, EmailField, PasswordField, RadioField, SelectChoice, StringField, SubmitField,
)
from wtforms.validators import DataRequired, Email, EqualTo, Length, Regexp, ValidationError

from app.extensions import db
from app.models import User


# The rule for every new password: sign-up, reset and change.
PASSWORD_RULES = [
    DataRequired(),
    Length(min=8, max=128, message="Password must be at least 8 characters."),
]


def strip_spaces(value):
    """Filter that removes spaces pasted around an input before it is validated."""
    return value.strip() if isinstance(value, str) else value


class SignupForm(FlaskForm):
    name = StringField("Name", filters=[strip_spaces], validators=[DataRequired(), Length(max=100)])
    email = EmailField(
        "Email", filters=[strip_spaces], validators=[DataRequired(), Email(), Length(max=120)]
    )
    password = PasswordField("Password", validators=PASSWORD_RULES)
    confirm = PasswordField(
        "Confirm password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    account_type = RadioField("Account type", default="student", choices=[
        SelectChoice("student", "Student"), SelectChoice("staff", "Staff"), SelectChoice("admin", "Admin"),
    ])
    # Staff get the Official stamp and admins manage accounts, so both need a
    # code from whoever runs ORBIT. Students don't, and their box is ignored.
    access_code = PasswordField("Access code")
    submit = SubmitField("Sign up")

    CODE_SETTINGS = {"staff": "STAFF_SIGNUP_CODE", "admin": "ADMIN_SIGNUP_CODE"}

    def validate_email(self, field):
        """WTForms runs validate_<fieldname> automatically after the built-in checks."""
        if db.session.scalar(db.select(User).filter_by(email=field.data.lower())):
            raise ValidationError("An account with this email already exists.")

    def validate_access_code(self, field):
        setting = self.CODE_SETTINGS.get(self.account_type.data)
        if setting is None:
            return  # a student account
        # compare_digest takes the same time however close a guess is, so the
        # response time never hints at how many characters were right.
        expected = current_app.config[setting]
        if not hmac.compare_digest((field.data or "").encode(), expected.encode()):
            raise ValidationError(f"That {self.account_type.data} code is not right.")


def remove_spaces(value):
    """"482 913" -> "482913": people often copy a code with a space in it."""
    return "".join(value.split()) if isinstance(value, str) else value


class VerifyCodeForm(FlaskForm):
    code = StringField(
        "6-digit code", filters=[remove_spaces],
        validators=[DataRequired(message="Enter the code from the email."),
                    Regexp(r"^\d{6}$", message="The code is 6 digits, like 482913.")],
        # Phones show a number pad and offer the code straight from the email.
        render_kw={"inputmode": "numeric", "autocomplete": "one-time-code", "maxlength": 7},
    )
    submit = SubmitField("Verify")


class LoginForm(FlaskForm):
    email = EmailField("Email", filters=[strip_spaces], validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired()])
    remember = BooleanField("Keep me logged in")
    submit = SubmitField("Log in")


class ForgotPasswordForm(FlaskForm):
    email = EmailField("Email", filters=[strip_spaces], validators=[DataRequired(), Email()])
    submit = SubmitField("Email me a reset link")


class ResetPasswordForm(FlaskForm):
    password = PasswordField("New password", validators=PASSWORD_RULES)
    confirm = PasswordField(
        "Confirm new password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Set new password")


class AccountForm(FlaskForm):
    """Change your own name and email on the settings page."""

    name = StringField("Name", filters=[strip_spaces], validators=[DataRequired(), Length(max=100)])
    email = EmailField("Email", filters=[strip_spaces],
                       validators=[DataRequired(), Email(), Length(max=120)])
    submit = SubmitField("Save details")

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def validate_email(self, field):
        taken = db.session.scalar(db.select(User).filter_by(email=field.data.lower()))
        if taken and taken.id != self.user.id:
            raise ValidationError("Another account already uses this email.")


class ChangePasswordForm(FlaskForm):
    """Change your own password. The current one is asked for, so someone who
    finds a computer left logged in can't lock the owner out."""

    current_password = PasswordField("Current password", validators=[DataRequired()])
    password = PasswordField("New password", validators=PASSWORD_RULES)
    confirm = PasswordField(
        "Confirm new password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )
    submit = SubmitField("Change password")

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def validate_current_password(self, field):
        if not self.user.check_password(field.data):
            raise ValidationError("That isn't your current password.")
