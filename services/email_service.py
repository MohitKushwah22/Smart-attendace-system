"""SMTP email delivery helpers."""
import smtplib
from email.message import EmailMessage


def send_password_reset_email(app, recipient, reset_url, role):
    server = app.config.get('MAIL_SERVER')
    sender = app.config.get('MAIL_DEFAULT_SENDER') or app.config.get('MAIL_USERNAME')
    username = app.config.get('MAIL_USERNAME')
    password = app.config.get('MAIL_PASSWORD')

    if not server or not sender:
        raise RuntimeError('SMTP server and sender must be configured.')
    if username and not password:
        raise RuntimeError('SMTP password must be configured when SMTP username is set.')
    if username and not app.config.get('MAIL_USE_TLS'):
        raise RuntimeError('TLS must be enabled when SMTP authentication is used.')

    account_label = 'administrator' if role == 'admin' else 'teacher'
    message = EmailMessage()
    message['Subject'] = 'Reset your SmartAttend password'
    message['From'] = sender
    message['To'] = recipient
    message.set_content(
        f'We received a request to reset the password for your {account_label} account.\n\n'
        f'Use this link within 15 minutes:\n{reset_url}\n\n'
        'If you did not request this change, you can ignore this email.'
    )

    with smtplib.SMTP(server, app.config.get('MAIL_PORT', 587), timeout=10) as smtp:
        smtp.ehlo()
        if app.config.get('MAIL_USE_TLS'):
            smtp.starttls()
            smtp.ehlo()
        if username:
            smtp.login(username, password)
        smtp.send_message(message)
