
from app.core.email import send_email

send_email(
    to_email="yulyvaw09@gmail.com",
    subject="Проверка Health Check",
    body=(
        "Привет!\n\n"
        "Это тестовое письмо от Health Check API.\n"
        "Если ты получил его, SMTP Mail.ru работает."
    ),
)

print("Письмо успешно отправлено!")
