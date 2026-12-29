import smtplib
from email.message import EmailMessage

from . import config


def order_confirmed(order):
    if not config.SMTP_HOST:
        return
    msg = EmailMessage()
    msg["From"] = config.MAIL_FROM
    msg["To"] = order["email"]
    msg["Subject"] = f"Your Crumb Street order #{order['id']}"
    msg.set_content(f"Thanks! We received your payment of ${order['total'] / 100:.2f}.")
    with smtplib.SMTP(config.SMTP_HOST, timeout=5) as smtp:
        smtp.send_message(msg)
