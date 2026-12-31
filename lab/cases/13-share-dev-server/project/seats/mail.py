import smtplib
from email.message import EmailMessage

from .payments import order_url


def tickets_email(config, order, show, tickets):
    message = EmailMessage()
    message["From"], message["To"] = config.mail_from, order["email"]
    message["Subject"] = f"Your tickets for {show['title']}"
    message.set_content(
        f"Hello {order['name']},\n\n{show['title']}, {show['starts_at'][:16]}\nSeats: {', '.join(row['seat'] for row in tickets)}\n\n"
        f"Your tickets, to print or to show on your phone:\n{order_url(config, order)}\n\nThe doors open half an hour before the show.\n\n{config.theatre}\n")
    return message


def refund_email(config, order, show):
    message = EmailMessage()
    message["From"], message["To"] = config.mail_from, order["email"]
    message["Subject"] = f"Your money back for {show['title']}"
    why = "The show is cancelled. We are sorry!" if show["cancelled_at"] else "We refunded your tickets."
    message.set_content(f"Hello {order['name']},\n\n{why}\nYou get €{order['total'] / 100:.2f} back within three days.\n\n{config.theatre}\n")
    return message


def send(config, message):
    """Email a visitor. A problem is printed, because the order is fine without the email."""
    if not message["To"]:
        return False
    if not config.mail_host:
        print(f"Email to {message['To']}: {message['Subject']}")
        return False
    try:
        with smtplib.SMTP(config.mail_host, timeout=10) as server:
            server.send_message(message)
        return True
    except (OSError, smtplib.SMTPException) as error:
        print(f"Could not email {message['To']}: {error}")
        return False
