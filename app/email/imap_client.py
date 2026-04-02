import email
import imaplib
from dataclasses import dataclass

from app.config import settings


@dataclass
class FetchedEmail:
    message_id: str
    from_address: str
    subject: str
    has_attachment: bool


def fetch_unseen(folder: str = "INBOX") -> list[FetchedEmail]:
    """Fetch unseen emails from IMAP server (GreenMail in dev)."""
    results: list[FetchedEmail] = []
    with imaplib.IMAP4(settings.mail_imap_host, settings.mail_imap_port) as conn:
        conn.login(settings.mail_username, settings.mail_password)
        conn.select(folder, readonly=True)
        _, data = conn.search(None, "UNSEEN")
        if not data or not data[0]:
            return results

        for num in data[0].split():
            _, msg_data = conn.fetch(num, "(RFC822)")
            if not msg_data or not msg_data[0]:
                continue
            raw = msg_data[0][1]
            msg = email.message_from_bytes(raw)
            message_id = msg.get("Message-ID", f"unknown-{num.decode()}")
            from_addr = msg.get("From", "unknown")
            subject = msg.get("Subject", "")
            has_attach = any(part.get_content_disposition() == "attachment" for part in msg.walk())
            results.append(FetchedEmail(
                message_id=message_id,
                from_address=from_addr,
                subject=subject,
                has_attachment=has_attach,
            ))
    return results
