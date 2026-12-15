"""Application configuration and domain constants."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

INT32_MIN = 1
INT32_MAX = 2_147_483_647

MAX_SUBJECT_LENGTH = 120

VALID_PRIORITIES = ("low", "medium", "high")
VALID_STATUSES = ("open", "in_progress", "resolved")

DEFAULT_PRIORITY = "medium"
DEFAULT_STATUS = "open"

DEFAULT_PAGE = 1
MAX_PAGE = 1_000_000
DEFAULT_PAGE_SIZE = 10
MAX_PAGE_SIZE = 100

READ_ONLY_TICKET_FIELDS = frozenset({"id", "customer_name"})


def _parse_int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


class Config:
    """Runtime settings loaded from environment variables."""

    DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT = _parse_int_env("DB_PORT", 3306)
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "support_api")
    DB_CONNECT_TIMEOUT = _parse_int_env("DB_CONNECT_TIMEOUT", 5)

    FLASK_HOST = os.getenv("FLASK_HOST", "127.0.0.1")
    FLASK_PORT = _parse_int_env("FLASK_PORT", 5000)
    FLASK_DEBUG = os.getenv("FLASK_DEBUG", "false").strip().lower() == "true"
