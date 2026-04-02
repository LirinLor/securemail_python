import smtplib
from email.message import EmailMessage

from app.config import settings


def send_email(recipient: str, subject: str, body: str = "Encrypted document attached.") -> None:
    """Send a simple email via SMTP (GreenMail in dev)."""
    msg = EmailMessage()
    msg["From"] = settings.mail_username
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP(settings.mail_smtp_host, settings.mail_smtp_port) as server:
        server.send_message(msg)
