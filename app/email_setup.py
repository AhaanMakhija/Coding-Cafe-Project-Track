"""`flask setup-email`: connect ORBIT to a Gmail account in one step.

It asks for the Gmail address and an app password (hidden as you type), sends
a test email with them, and only if that works saves them to the .env file,
which Flask loads on start (python-dotenv) and git ignores. So a wrong
password is caught straight away instead of when the first student signs up,
and nobody has to edit a settings file by hand.
"""

import os
import re
import smtplib
from email.message import EmailMessage

import click

from app.mail import MailError, deliver
from config import BASE_DIR

ENV_FILE = os.path.join(BASE_DIR, ".env")
GMAIL_SERVER = "smtp.gmail.com"
GMAIL_PORT = 587


def clean_app_password(typed):
    """"abcd efgh ijkl mnop" -> "abcdefghijklmnop". Google shows it with spaces."""
    return "".join(typed.split())


def looks_like_app_password(password):
    """Google app passwords are exactly 16 letters."""
    return re.fullmatch(r"[A-Za-z]{16}", password) is not None


def gmail_settings(address, password):
    """The MAIL_* settings for sending from this Gmail account."""
    return {
        "MAIL_SERVER": GMAIL_SERVER,
        "MAIL_PORT": GMAIL_PORT,
        "MAIL_USE_TLS": True,
        "MAIL_USERNAME": address,
        "MAIL_PASSWORD": password,
        # Gmail only sends "from" the account itself.
        "MAIL_SENDER": f"ORBIT <{address}>",
    }


def update_env_file(path, values):
    """Set KEY=value lines in a .env file, keeping every other line as it is.

    A line for the key that is commented out ("# MAIL_SERVER=...") is replaced
    in place, so the file stays in the same order; a key not in the file at
    all is added at the end.
    """
    lines = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as file:
            lines = file.read().splitlines()
    for key, value in values.items():
        new_line = f'{key}="{value}"' if " " in str(value) else f"{key}={value}"
        pattern = re.compile(rf"^\s*#?\s*{re.escape(key)}=")
        for i, line in enumerate(lines):
            if pattern.match(line):
                lines[i] = new_line
                break
        else:
            lines.append(new_line)
    with open(path, "w", encoding="utf-8") as file:
        file.write("\n".join(lines) + "\n")


def make_test_email(address):
    message = EmailMessage()
    message["From"] = f"ORBIT <{address}>"
    message["To"] = address
    message["Subject"] = "ORBIT can send email"
    message.set_content("This is a test from `flask setup-email`. ORBIT can now send sign-up codes "
                        "and password reset links from this address.\n\nORBIT")
    return message


@click.command("setup-email")
@click.option("--address", prompt="Gmail address", help="The Gmail account ORBIT sends from.")
@click.option("--password", prompt="App password (hidden as you type)", hide_input=True,
              help="A 16-letter Google app password, not your normal password.")
def setup_email_command(address, password):
    """Send real email through Gmail: test the address and app password, then save them to .env."""
    address = address.strip()
    password = clean_app_password(password)
    if "@" not in address:
        raise click.ClickException("That doesn't look like an email address.")
    if not looks_like_app_password(password):
        raise click.ClickException(
            "Google app passwords are 16 letters, like 'abcd efgh ijkl mnop'. Make one at "
            "https://myaccount.google.com/apppasswords (your normal Gmail password won't work).")

    settings = gmail_settings(address, password)
    click.echo(f"Sending a test email to {address}...")
    try:
        deliver(make_test_email(address), settings)
    except MailError as error:
        if isinstance(error.__cause__, smtplib.SMTPAuthenticationError):
            raise click.ClickException(
                "Gmail refused that address and app password. Check the address, make a new app "
                "password, and make sure 2-Step Verification is on.") from error
        raise click.ClickException(f"Couldn't reach Gmail ({error}). Check the internet "
                                   "connection and try again.") from error

    update_env_file(ENV_FILE, settings)
    click.echo(f"It worked: check {address} for the test email.")
    click.echo("Saved to .env (git ignores it). Restart ORBIT, and it will send real email.")


def register(app):
    app.cli.add_command(setup_email_command)
