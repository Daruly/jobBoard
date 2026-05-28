import os
import sys


def _require(name: str) -> str:
    value = os.getenv(name)
    if not value:
        print(f"ERROR: required env var {name!r} is not set", file=sys.stderr)
        sys.exit(1)
    return value


TELEGRAM_BOT_TOKEN: str = _require("TELEGRAM_BOT_TOKEN")

_raw_ids = os.getenv("TELEGRAM_ADMIN_IDS", "")
_parsed: list[int] = []
for chunk in _raw_ids.split(","):
    chunk = chunk.strip()
    if not chunk:
        continue
    try:
        _parsed.append(int(chunk))
    except ValueError:
        print(
            f"ERROR: TELEGRAM_ADMIN_IDS contains non-integer value: {chunk!r}",
            file=sys.stderr,
        )
        sys.exit(1)

if not _parsed:
    print(
        "ERROR: required env var 'TELEGRAM_ADMIN_IDS' is not set "
        "(comma-separated Telegram user IDs)",
        file=sys.stderr,
    )
    sys.exit(1)

TELEGRAM_ADMIN_IDS: frozenset[int] = frozenset(_parsed)
