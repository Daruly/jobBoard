import os
import sys


def _require(name: str) -> str:
    value = os.getenv(name)
    if not value:
        print(f"ERROR: required env var {name!r} is not set", file=sys.stderr)
        sys.exit(1)
    return value


DATABASE_URL: str = _require("DATABASE_URL")
REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379")
ADMIN_TOKEN: str = _require("ADMIN_TOKEN")
RESEND_API_KEY: str = _require("RESEND_API_KEY")
FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:3000")
