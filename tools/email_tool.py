"""Email sending - ONLY ever called from main.py after a human has approved the draft.

This is deliberately a plain function and NOT a CrewAI tool: if an agent could call it,
the AI could email customers on its own. Keeping it out of the agents' hands means the
human approval step in main.py cannot be skipped.

Settings (.env):
    SMTP_HOST, SMTP_PORT (587), SMTP_USER, SMTP_PASSWORD, EMAIL_FROM
If SMTP_HOST is empty (or EMAIL_MODE=dry) nothing is sent; the email is saved as a
.eml file in ./outbox instead, which is perfect for demos and testing.
"""

import difflib
import os
import re
import smtplib
import ssl
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

OUTBOX_DIR = Path(__file__).resolve().parent.parent / "outbox"
DEFAULT_SUBJECT = "Re: your support request"
_ADDRESS = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def is_valid_address(address: str) -> bool:
    return bool(_ADDRESS.match(address.strip()))


_COMMON_DOMAINS = (
    "gmail.com",
    "yahoo.com",
    "outlook.com",
    "hotmail.com",
    "icloud.com",
    "yahoo.co.in",
    "rediffmail.com",
    "protonmail.com",
)


def suggest_address_fix(address: str) -> str | None:
    """Catch typos like 'name@gmai.com'. Returns the corrected address, or None if it looks fine."""
    name, _, domain = address.strip().partition("@")
    domain = domain.lower()
    if domain in _COMMON_DOMAINS:
        return None
    close = difflib.get_close_matches(domain, _COMMON_DOMAINS, n=1, cutoff=0.8)
    return f"{name}@{close[0]}" if close else None


def parse_email_draft(text: str) -> tuple[str, str]:
    """Split the email writer's output ('SUBJECT: ...' + body) into (subject, body)."""
    lines = text.strip().splitlines()
    if lines and lines[0].upper().startswith("SUBJECT:"):
        subject = lines[0].split(":", 1)[1].strip() or DEFAULT_SUBJECT
        return subject, "\n".join(lines[1:]).strip()
    return DEFAULT_SUBJECT, text.strip()


def mask_address(address: str) -> str:
    """j***@example.com - used in logs so full customer addresses are not stored."""
    name, _, domain = address.partition("@")
    return f"{name[:1]}***@{domain}"


def _build_message(to_email: str, subject: str, body: str) -> EmailMessage:
    message = EmailMessage()
    message["From"] = os.getenv("EMAIL_FROM") or os.getenv("SMTP_USER") or "support@localhost"
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)
    return message


def _save_to_outbox(message: EmailMessage) -> str:
    OUTBOX_DIR.mkdir(exist_ok=True)
    path = OUTBOX_DIR / f"{datetime.now():%Y%m%d-%H%M%S-%f}.eml"
    path.write_bytes(bytes(message))
    if not os.getenv("SMTP_HOST"):
        reason = "SMTP_HOST is empty in .env"
    else:
        reason = "EMAIL_MODE=dry in .env - remove that line, save .env, restart"
    return f"DRY RUN - nothing was sent (reason: {reason}). Email saved to outbox/{path.name}."


def _send_with_smtp(message: EmailMessage) -> None:
    host = os.environ["SMTP_HOST"]
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER")
    password = os.getenv("SMTP_PASSWORD", "")
    if host.endswith("gmail.com"):
        password = password.replace(" ", "")  # Google shows App Passwords as 4 groups of 4
    context = ssl.create_default_context()

    if port == 465:  # implicit TLS
        server = smtplib.SMTP_SSL(host, port, context=context, timeout=30)
    else:  # plain connection upgraded with STARTTLS
        server = smtplib.SMTP(host, port, timeout=30)
        server.ehlo()
        if server.has_extn("starttls"):
            server.starttls(context=context)
            server.ehlo()
        elif user:
            server.quit()
            raise RuntimeError("SMTP server does not offer TLS; refusing to send the password.")

    with server:
        if user:
            server.login(user, password)
        server.send_message(message)


def is_dry_run() -> bool:
    """True when emails are only saved to ./outbox instead of being sent."""
    return not os.getenv("SMTP_HOST") or os.getenv("EMAIL_MODE", "").lower() == "dry"


def send_support_email(to_email: str, subject: str, body: str) -> str:
    """Send (or, in dry-run mode, save) the email. Returns a one-line status message."""
    if not is_valid_address(to_email):
        return f"FAILED: '{to_email}' is not a valid email address."

    message = _build_message(to_email.strip(), subject, body)
    if is_dry_run():
        return _save_to_outbox(message)

    try:
        _send_with_smtp(message)
    except Exception as e:  # wrong password, network down, server refused...
        return f"FAILED to send email ({type(e).__name__}: {e})"
    return f"Email sent to {to_email.strip()}"
