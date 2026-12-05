import smtplib
import ssl
from email.message import EmailMessage

from twenty.settings import setting

PROVIDERS = {
    "gmail.com": ("smtp.gmail.com", 587), "googlemail.com": ("smtp.gmail.com", 587),
    "outlook.com": ("smtp-mail.outlook.com", 587), "hotmail.com": ("smtp-mail.outlook.com", 587),
    "live.com": ("smtp-mail.outlook.com", 587), "msn.com": ("smtp-mail.outlook.com", 587),
    "yahoo.com": ("smtp.mail.yahoo.com", 587), "ymail.com": ("smtp.mail.yahoo.com", 587),
}


class MailError(RuntimeError):
    pass


def guess_server(email: str) -> tuple[str, int] | None:
    return PROVIDERS.get(email.rsplit("@", 1)[-1].lower()) if "@" in email else None


def mail_config(overrides: dict | None = None) -> dict | None:
    values = overrides or {}
    email = (values.get("email") or setting("SMTP_EMAIL")).strip()
    password = (values.get("password") or setting("SMTP_PASSWORD")).replace(" ", "")
    if not email or not password:
        return None
    guessed = guess_server(email)
    host = (values.get("host") or setting("SMTP_HOST") or (guessed[0] if guessed else "")).strip()
    port = values.get("port") or setting("SMTP_PORT") or (guessed[1] if guessed else 587)
    if not host:
        return None
    return {"email": email, "password": password, "host": host, "port": int(port)}


def mail_enabled() -> bool:
    return mail_config() is not None


def send(to: str, subject: str, body: str, config: dict | None = None) -> None:
    config = config or mail_config()
    if config is None:
        raise MailError("Password reset is off. Add an email in Settings.")
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = config["email"]
    message["To"] = to
    message.set_content(body)
    context = ssl.create_default_context()
    try:
        if config["port"] == 465:
            with smtplib.SMTP_SSL(config["host"], 465, context=context, timeout=20) as smtp:
                smtp.login(config["email"], config["password"])
                smtp.send_message(message)
        else:
            with smtplib.SMTP(config["host"], config["port"], timeout=20) as smtp:
                smtp.starttls(context=context)
                smtp.login(config["email"], config["password"])
                smtp.send_message(message)
    except smtplib.SMTPAuthenticationError as error:
        raise MailError("The mail server refused the email or app password.") from error
    except (smtplib.SMTPException, OSError) as error:
        raise MailError(f"Could not send mail: {error.__class__.__name__}") from error
