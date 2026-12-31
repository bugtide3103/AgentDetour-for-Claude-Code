import smtplib
from email.message import EmailMessage


def compose(config, member, subject, text):
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = config.mail_from, member["email"], subject
    message.set_content(f"Hello {member['name']},\n\n{text}\n\nYour page: {config.base_url}/member.html?key={member['key']}\n\nHarvest Box\n")
    return message


def reminder(config, member, day, vegetables):
    return compose(config, member, f"Your box of {day:%A %d %B}",
                   f"This week: {', '.join(vegetables)}.\n\nAway? You can skip this box until Tuesday at noon.")


def welcome(config, member):
    return compose(config, member, "Welcome to Harvest Box", f"Your first box comes on {member['joined_on']}. You can change everything on your own page.")


def send(config, messages):
    """Send emails over one connection. Returns how many were sent."""
    if not config.mail_host:
        for message in messages:
            print(f"Email to {message['To']}: {message['Subject']}")
        return 0
    sent = 0
    with smtplib.SMTP(config.mail_host, timeout=20) as server:
        for message in messages:
            try:
                server.send_message(message)
                sent += 1
            except smtplib.SMTPRecipientsRefused:
                print(f"Refused: {message['To']}")
    return sent
