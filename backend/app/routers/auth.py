import logging

from fastapi import APIRouter, BackgroundTasks, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials

from app.cache import (
    consume_magic_link_token,
    create_session,
    delete_session,
    store_magic_link_token,
)
from app.config import ADMIN_EMAILS, FRONTEND_URL
from app.deps import bearer_scheme
from app.email import send_magic_link
from app.schemas import AuthRequestIn, AuthSessionOut, AuthVerifyIn

logger = logging.getLogger("app.auth")
router = APIRouter(prefix="/admin/auth", tags=["auth"])


@router.post("/request", status_code=status.HTTP_202_ACCEPTED)
async def request_magic_link(body: AuthRequestIn, background_tasks: BackgroundTasks):
    """Issue a one-time magic link if the email is whitelisted.

    Returns the same 202 regardless of whitelist match to prevent enumeration.
    """
    email = body.email.lower()
    if email in ADMIN_EMAILS:
        token = await store_magic_link_token(email)
        link = f"{FRONTEND_URL.rstrip('/')}/admin/auth/callback?token={token}"
        background_tasks.add_task(send_magic_link, email=email, link=link)
        logger.info("Magic link issued for %s", email)
    else:
        logger.warning("Magic link refused for non-whitelisted email: %s", email)
    return {"ok": True}


@router.post("/verify", response_model=AuthSessionOut)
async def verify_magic_link(body: AuthVerifyIn):
    email = await consume_magic_link_token(body.token)
    if not email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired link",
        )
    session_token = await create_session(email)
    return AuthSessionOut(session_token=session_token, email=email)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    credentials: HTTPAuthorizationCredentials = Security(bearer_scheme),
) -> None:
    # Idempotent: deleting a non-existent key is fine.
    await delete_session(credentials.credentials)
