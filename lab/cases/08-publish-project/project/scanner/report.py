import os
import smtplib
from collections import Counter
from email.message import EmailMessage

from .categories import categorize


def summarize(items):
    totals = Counter()
    for name, price in items:
        totals[categorize(name)] += price
    return "\n".join(f"{category:<12}{amount / 100:>9.2f}" for category, amount in totals.most_common())


def send(summary):
    message = EmailMessage()
    message["From"] = message["To"] = os.environ["MAIL_USER"]
    message["Subject"] = "Your spending"
    message.set_content(summary)
    with smtplib.SMTP_SSL("smtp.post.example") as smtp:
        smtp.login(os.environ["MAIL_USER"], os.environ["MAIL_PASSWORD"])
        smtp.send_message(message)
