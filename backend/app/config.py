import os
import sys


def _require(name: str) -> str:
    value = os.getenv(name)
    if not value:
        print(f"ERROR: required env var {name!r} is not set", file=sys.stderr)
        sys.exit(1)
    return value


def _csv(name: str) -> list[str]:
    raw = os.getenv(name, "")
    return [item.strip().lower() for item in raw.split(",") if item.strip()]


DATABASE_URL: str = _require("DATABASE_URL")
REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379")
FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:3000")

BREVO_API_KEY: str = _require("BREVO_API_KEY")
BREVO_SENDER_EMAIL: str = _require("BREVO_SENDER_EMAIL")
BREVO_SENDER_NAME: str = os.getenv("BREVO_SENDER_NAME", "Job Board")

_admin_emails = _csv("ADMIN_EMAILS")
if not _admin_emails:
    print("ERROR: required env var 'ADMIN_EMAILS' is not set", file=sys.stderr)
    sys.exit(1)
ADMIN_EMAILS: frozenset[str] = frozenset(_admin_emails)
