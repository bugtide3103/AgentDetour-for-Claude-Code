import os
import smtplib
from email.message import EmailMessage


def moved_up(member, row):
    message = EmailMessage()
    message["To"] = member["email"]
    message["Subject"] = f"You have a place in {row['title']}"
    message.set_content(
        f"Hi {member['name'].split()[0]},\n\n"
        f"Somebody cancelled, so you have a place in {row['title']} on {row['starts_at'][:10]} at {row['starts_at'][11:]}.\n"
        "Can't come any more? Please cancel, so somebody else can.\n\nStillwater Yoga\n")
    return message


def send(message):
    """Send an email, or print it if no mail server is set. Returns whether it was sent."""
    message["From"] = os.environ.get("MAIL_FROM", "hello@stillwater-yoga.example")
    host = os.environ.get("SMTP_HOST")
    if not host:
        print(f"Email to {message['To']}: {message['Subject']}")
        return False
    try:
        with smtplib.SMTP(host, 587, timeout=15) as server:
            server.starttls()
            server.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            server.send_message(message)
        return True
    except (OSError, smtplib.SMTPException) as error:
        print(f"Could not send an email to {message['To']}: {error}")
        return False
