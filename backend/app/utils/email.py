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
        subject="Verifikoni llogarinë tuaj në SchoolBridge",
        recipients=[email],
        body=f"""
        <h2>Verifikimi i SchoolBridge</h2>

        <p>Kodi juaj i verifikimit është:</p>

        <h1>{code}</h1>

        <p>Ju lutem vendosni këtë kod në SchoolBridge.</p>
        """,
        subtype="html",
    )

    fm = FastMail(conf)

    await fm.send_message(message)