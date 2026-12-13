
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr

from app.core.config import settings


def send_email(
    to_email: str,
    subject: str,
    body: str,
) -> None:
    """
    Отправляет обычное текстовое письмо через SMTP Mail.ru.
    """

    # Проверяем наличие SMTP-настроек
    required_settings = {
        "SMTP_HOST": settings.smtp_host,
        "SMTP_USERNAME": settings.smtp_username,
        "SMTP_PASSWORD": settings.smtp_password,
        "SMTP_FROM_EMAIL": settings.smtp_from_email,
    }

    missing = [
        name
        for name, value in required_settings.items()
        if not value
    ]

    if missing:
        raise RuntimeError(
            f"Не заданы настройки SMTP: {', '.join(missing)}"
        )

    # Формируем письмо
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = formataddr(
        (settings.smtp_from_name, settings.smtp_from_email)
    )
    message["To"] = to_email
    message.set_content(body)

    # SSL-соединение с Mail.ru
    try:
        context = ssl.create_default_context()

        with smtplib.SMTP_SSL(
            settings.smtp_host,
            settings.smtp_port,
            context=context,
            timeout=20,
        ) as server:
            server.login(
                settings.smtp_username,
                settings.smtp_password,
            )

            server.send_message(message)

    except (smtplib.SMTPException, OSError) as error:
        raise RuntimeError(
            f"Не удалось отправить письмо: {error}"
        ) from error
