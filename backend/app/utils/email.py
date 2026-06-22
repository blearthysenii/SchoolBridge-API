import resend
from app.core.config import settings


resend.api_key = settings.RESEND_API_KEY


async def send_verification_email(email: str, code: str):
    resend.Emails.send({
        "from": f"SchoolBridge <{settings.RESEND_FROM_EMAIL}>",
        "to": [email],
        "subject": "Verifikoni llogarinë tuaj në SchoolBridge",
        "html": f"""
        <h2>Verifikimi i SchoolBridge</h2>

        <p>Kodi juaj i verifikimit është:</p>

        <h1>{code}</h1>

        <p>Ju lutem vendosni këtë kod në SchoolBridge.</p>
        """,
    })