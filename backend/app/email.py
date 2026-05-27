import logging

import httpx

from app.config import RESEND_API_KEY

logger = logging.getLogger("app.email")

_RESEND_URL = "https://api.resend.com/emails"


async def send_application_confirmation(
    applicant_name: str,
    applicant_email: str,
    job_title: str,
) -> None:
    payload = {
        "from": "Job Board <onboarding@resend.dev>",
        "to": [applicant_email],
        "subject": f"Application received: {job_title}",
        "html": (
            f"<p>Hi {applicant_name},</p>"
            f"<p>We received your application for <strong>{job_title}</strong>. "
            "We'll be in touch soon!</p>"
            "<p>— The Job Board Team</p>"
        ),
    }
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                _RESEND_URL,
                json=payload,
                headers={"Authorization": f"Bearer {RESEND_API_KEY}"},
                timeout=10,
            )
            response.raise_for_status()
    except httpx.HTTPError as exc:
        # Runs in a BackgroundTask after the 201 response; log so Railway
        # surfaces delivery failures instead of swallowing them silently.
        logger.error("Resend email failed for %s: %s", applicant_email, exc)
