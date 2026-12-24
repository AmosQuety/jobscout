"""Sending email over SMTP.

Works with any SMTP provider (Gmail app password, Brevo, Mailgun, Resend,
Amazon SES ...). With no ``MAIL_SERVER`` set, messages are logged instead of
sent, so everything can be tried locally.
"""
import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import make_msgid
from typing import List, Optional

from flask import current_app

logger = logging.getLogger(__name__)

# Messages "sent" while no SMTP server is configured (handy in tests).
outbox: List[EmailMessage] = []


def send_email(to: str, subject: str, text: str, html: Optional[str] = None) -> bool:
    cfg = current_app.config
    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = cfg.get('MAIL_FROM')
    msg['To'] = to
    msg['Message-ID'] = make_msgid(domain='jobscout')
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype='html')

    server = cfg.get('MAIL_SERVER')
    if not server:
        outbox.append(msg)
        del outbox[:-50]
        logger.info('MAIL_SERVER not set; email to %s not sent. Subject: %s\n%s', to, subject, text)
        return True

    try:
        port = int(cfg.get('MAIL_PORT', 587))
        if cfg.get('MAIL_USE_SSL'):
            smtp = smtplib.SMTP_SSL(server, port, context=ssl.create_default_context(), timeout=20)
        else:
            smtp = smtplib.SMTP(server, port, timeout=20)
        with smtp:
            if cfg.get('MAIL_USE_TLS') and not cfg.get('MAIL_USE_SSL'):
                smtp.starttls(context=ssl.create_default_context())
            if cfg.get('MAIL_USERNAME'):
                smtp.login(cfg['MAIL_USERNAME'], cfg.get('MAIL_PASSWORD', ''))
            smtp.send_message(msg)
        return True
    except (smtplib.SMTPException, OSError):
        logger.exception('Could not send email "%s"', subject)
        return False
