from fastapi_mail import FastMail, MessageSchema, ConnectionConfig
from app.core.config import settings

conf = ConnectionConfig(
    MAIL_USERNAME=settings.MAIL_USERNAME,
    MAIL_PASSWORD=settings.MAIL_PASSWORD,
    MAIL_FROM=settings.MAIL_FROM,
    MAIL_PORT=settings.MAIL_PORT,
    MAIL_SERVER=settings.MAIL_SERVER,
    MAIL_STARTTLS=True,
    MAIL_SSL_TLS=False,
    USE_CREDENTIALS=True,
)


async def send_verification_email(email: str, code: str):
    message = MessageSchema(
        subject="Verify your SchoolBridge account",
        recipients=[email],
        body=f"""
        <h2>SchoolBridge Verification</h2>

        <p>Your verification code is:</p>

        <h1>{code}</h1>

        <p>Please enter this code in SchoolBridge.</p>
        """,
        subtype="html",
    )

    fm = FastMail(conf)

    await fm.send_message(message)
