import logging

import httpx

from app.config import BREVO_API_KEY, BREVO_SENDER_EMAIL, BREVO_SENDER_NAME

logger = logging.getLogger("app.email")

_BREVO_URL = "https://api.brevo.com/v3/smtp/email"
_TIMEOUT = httpx.Timeout(10.0)


def _headers() -> dict[str, str]:
    return {
        "api-key": BREVO_API_KEY,
        "accept": "application/json",
        "content-type": "application/json",
    }


def _sender() -> dict[str, str]:
    return {"email": BREVO_SENDER_EMAIL, "name": BREVO_SENDER_NAME}


async def _send(payload: dict, recipient: str) -> None:
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            response = await client.post(_BREVO_URL, json=payload, headers=_headers())
            response.raise_for_status()
    except httpx.HTTPError as exc:
        # Background task: log and swallow so the API response is not affected.
        logger.error("Brevo email failed for %s: %s", recipient, exc)


async def send_application_confirmation(
    applicant_name: str,
    applicant_email: str,
    job_title: str,
) -> None:
    payload = {
        "sender": _sender(),
        "to": [{"email": applicant_email, "name": applicant_name}],
        "subject": f"Application received: {job_title}",
        "htmlContent": (
            f"<p>Hi {applicant_name},</p>"
            f"<p>We received your application for <strong>{job_title}</strong>. "
            "We'll be in touch soon!</p>"
            "<p>— The Job Board Team</p>"
        ),
    }
    await _send(payload, applicant_email)


async def send_magic_link(email: str, link: str) -> None:
    payload = {
        "sender": _sender(),
        "to": [{"email": email}],
        "subject": "Your Job Board admin sign-in link",
        "htmlContent": (
            "<p>Click the button below to sign in to the Job Board admin panel.</p>"
            f'<p><a href="{link}" '
            'style="display:inline-block;padding:10px 20px;background:#2563eb;'
            'color:#fff;text-decoration:none;border-radius:8px;font-weight:600;">'
            "Sign in to Admin</a></p>"
            "<p>Or paste this URL into your browser:</p>"
            f'<p><code style="word-break:break-all;">{link}</code></p>'
            "<p>This link expires in 10 minutes. If you didn't request it, ignore this email.</p>"
        ),
    }
    await _send(payload, email)
