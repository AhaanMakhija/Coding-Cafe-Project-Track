"""Sending email, and a local outbox for when no mail server is set up.

With MAIL_SERVER set, emails go out through that server (SMTP), e.g. Gmail.
Without it, each email is saved as a .eml file in the outbox folder instead of
sent, so sign-up and password reset still work on a laptop with no mail
account. While running with --debug, /dev/outbox shows those saved emails.

Only Python's standard library is used (smtplib and email), so there is no
extra package to install.
"""

import os
import smtplib
import uuid
from datetime import datetime
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import formatdate, make_msgid

from flask import abort, current_app, render_template


class MailError(Exception):
    """The email could not be sent (wrong settings, server down, ...)."""


def send_email(to, subject, template, **context):
    """Send a plain-text email whose body is the Jinja template `template`.

    Raises:
        MailError: if the mail server refused or could not be reached.
    """
    config = current_app.config
    message = EmailMessage()
    message["From"] = config["MAIL_SENDER"]
    message["To"] = to
    message["Subject"] = subject
    message["Date"] = formatdate(localtime=True)
    message["Message-ID"] = make_msgid(domain="orbit.local")
    message.set_content(render_template(template, **context))

    if not config["MAIL_SERVER"]:
        save_to_outbox(message)
        return
    deliver(message, config)


def deliver(message, settings):
    """Send `message` through the SMTP server in `settings` (the MAIL_* keys).

    Separate from send_email so `flask setup-email` can try new settings before
    saving them.

    Raises:
        MailError: if the server refused (e.g. a wrong password) or couldn't be reached.
    """
    try:
        with smtplib.SMTP(settings["MAIL_SERVER"], settings["MAIL_PORT"], timeout=10) as server:
            if settings["MAIL_USE_TLS"]:
                server.starttls()  # encrypt the connection before sending the password
            if settings["MAIL_USERNAME"]:
                server.login(settings["MAIL_USERNAME"], settings["MAIL_PASSWORD"])
            server.send_message(message)
    except (smtplib.SMTPException, OSError) as error:
        # Logged for whoever runs the server; the user just sees "try again".
        current_app.logger.error("Could not send email to %s: %s", message["To"], error)
        raise MailError(str(error)) from error


def outbox_folder():
    return current_app.config["MAIL_OUTBOX"]


def save_to_outbox(message):
    """Write the email to the outbox folder as a .eml file (any mail app can open one)."""
    os.makedirs(outbox_folder(), exist_ok=True)
    # The time first, so sorting the names sorts the emails oldest to newest.
    name = f"{datetime.now():%Y%m%d-%H%M%S-%f}-{uuid.uuid4().hex[:8]}.eml"
    with open(os.path.join(outbox_folder(), name), "wb") as file:
        file.write(message.as_bytes())
    current_app.logger.info("Email to %s saved to the outbox: %s", message["To"], name)


def read_outbox(limit=30):
    """The newest saved emails first, as dicts with to, subject, date and body."""
    folder = outbox_folder()
    if not os.path.isdir(folder):
        return []
    names = sorted((n for n in os.listdir(folder) if n.endswith(".eml")), reverse=True)[:limit]
    emails = []
    for name in names:
        with open(os.path.join(folder, name), "rb") as file:
            message = BytesParser(policy=policy.default).parse(file)
        emails.append({
            "to": message["To"], "subject": message["Subject"], "date": message["Date"],
            "body": message.get_body(("plain",)).get_content(),
        })
    return emails


def register(app):
    """Set the outbox folder and add the /dev/outbox page."""
    app.config.setdefault("MAIL_OUTBOX", os.path.join(app.instance_path, "outbox"))

    @app.context_processor
    def email_status():
        """Lets templates hide "Forgot password?" when no email could reach anyone."""
        return {"email_can_arrive": email_can_arrive()}

    @app.route("/dev/outbox")
    def dev_outbox():
        if not outbox_page_available():
            abort(404)
        return render_template("dev_outbox.html", emails=read_outbox())


def outbox_page_available():
    """Whether /dev/outbox exists. It holds everyone's links, so only on a developer's
    own machine: never when real email is set up, and only when running with --debug."""
    return not current_app.config["MAIL_SERVER"] and (current_app.debug or current_app.testing)


def demo_inbox_for(address):
    """The newest saved email sent to `address`, or None. Used by the demo inbox.

    With DEMO_INBOX on and no mail server, the "check your email" page shows the
    person their own email (with the code), so the sign-up code step can be shown
    on any device without setting up real email. It only ever shows the logged-in
    person's own emails, never anyone else's, but it means an address isn't really
    proved, so it's for demos only.
    """
    if current_app.config["MAIL_SERVER"] or not current_app.config["DEMO_INBOX"]:
        return None
    return next((e for e in read_outbox(limit=200) if e["to"] == address), None)


def email_can_arrive():
    """True if a sent email can actually be read: a real mail server, or the dev outbox."""
    return bool(current_app.config["MAIL_SERVER"]) or outbox_page_available()
