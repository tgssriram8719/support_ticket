"""Database helpers, request validators, and custom API exceptions."""

from contextlib import contextmanager
import re
from typing import Any, Iterator

import mysql.connector
from mysql.connector import Error as MySQLError
from werkzeug.exceptions import BadRequest

from config import (
    Config,
    DEFAULT_PAGE,
    DEFAULT_PAGE_SIZE,
    DEFAULT_PRIORITY,
    DEFAULT_STATUS,
    INT32_MAX,
    INT32_MIN,
    MAX_PAGE,
    MAX_PAGE_SIZE,
    MAX_SUBJECT_LENGTH,
    READ_ONLY_TICKET_FIELDS,
    VALID_PRIORITIES,
    VALID_STATUSES,
)

_POSITIVE_INT_PATTERN = re.compile(r"^[0-9]+$")


class ApiError(Exception):
    """Structured HTTP error serialized as JSON."""

    def __init__(self, message: str, status_code: int) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@contextmanager
def db_cursor(
    *, dictionary: bool = True, write: bool = False
) -> Iterator[tuple[Any, Any]]:
    """Open a MySQL connection and cursor, managing transactions and cleanup."""
    conn = None
    cursor = None
    try:
        conn = mysql.connector.connect(
            host=Config.DB_HOST,
            port=Config.DB_PORT,
            user=Config.DB_USER,
            password=Config.DB_PASSWORD,
            database=Config.DB_NAME,
            charset="utf8mb4",
            use_unicode=True,
            autocommit=False,
            connection_timeout=Config.DB_CONNECT_TIMEOUT,
        )
        cursor = conn.cursor(dictionary=dictionary)
        yield conn, cursor
        if write:
            conn.commit()
    except ApiError:
        if conn is not None and write:
            try:
                conn.rollback()
            except MySQLError:
                pass
        raise
    except MySQLError as exc:
        if conn is not None and write:
            try:
                conn.rollback()
            except MySQLError:
                pass
        raise ApiError("Database service unavailable.", 503) from exc
    finally:
        if cursor is not None:
            try:
                cursor.close()
            except MySQLError:
                pass
        if conn is not None:
            try:
                conn.close()
            except MySQLError:
                pass


def parse_json_object(req: Any) -> dict[str, Any]:
    """Validate Content-Type and parse a non-empty JSON object without null values."""
    if req.mimetype != "application/json":
        raise ApiError("Content-Type must be application/json.", 415)

    try:
        payload = req.get_json(force=False, silent=False)
    except BadRequest as exc:
        raise ApiError("Malformed JSON request body.", 400) from exc

    if not isinstance(payload, dict):
        raise ApiError("Request body must be a JSON object.", 400)

    if not payload:
        raise ApiError("Request body must not be empty.", 400)

    for key, value in payload.items():
        if value is None:
            raise ApiError(f"Field '{key}' must not be null.", 400)

    return payload


def validate_int32(value: Any, field_name: str) -> int:
    """Validate a JSON integer within 32-bit signed positive range (rejecting booleans)."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ApiError(
            f"Field '{field_name}' must be an integer between {INT32_MIN} and {INT32_MAX}.",
            400,
        )
    if value < INT32_MIN or value > INT32_MAX:
        raise ApiError(
            f"Field '{field_name}' must be between {INT32_MIN} and {INT32_MAX}.",
            400,
        )
    return value


def validate_subject(value: Any) -> str:
    """Trim subject and enforce length 1..120 characters."""
    if not isinstance(value, str):
        raise ApiError("Field 'subject' must be a string.", 400)
    trimmed = value.strip()
    if not (1 <= len(trimmed) <= MAX_SUBJECT_LENGTH):
        raise ApiError(
            f"Field 'subject' must be 1 to {MAX_SUBJECT_LENGTH} characters after trimming.",
            400,
        )
    return trimmed


def validate_enum(value: Any, allowed: tuple[str, ...], field_name: str) -> str:
    """Validate that a field is a string belonging to an allowed enum set."""
    if not isinstance(value, str) or value not in allowed:
        options = ", ".join(allowed)
        raise ApiError(f"Field '{field_name}' must be one of: {options}.", 400)
    return value


def validate_create_ticket_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize fields for POST /api/tickets."""
    allowed_fields = {"customer_id", "subject", "priority", "status"}
    _reject_disallowed_fields(payload, allowed_fields)

    if "customer_id" not in payload:
        raise ApiError("Field 'customer_id' is required.", 400)
    if "subject" not in payload:
        raise ApiError("Field 'subject' is required.", 400)

    customer_id = validate_int32(payload["customer_id"], "customer_id")
    subject = validate_subject(payload["subject"])

    priority = DEFAULT_PRIORITY
    if "priority" in payload:
        priority = validate_enum(payload["priority"], VALID_PRIORITIES, "priority")

    status = DEFAULT_STATUS
    if "status" in payload:
        status = validate_enum(payload["status"], VALID_STATUSES, "status")
        if status != DEFAULT_STATUS:
            raise ApiError("A new ticket must have status 'open'.", 400)

    return {
        "customer_id": customer_id,
        "subject": subject,
        "priority": priority,
        "status": status,
    }


def validate_patch_ticket_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize fields for PATCH /api/tickets/{id}."""
    allowed_fields = {"subject", "priority", "status"}
    _reject_disallowed_fields(payload, allowed_fields, extra_read_only={"customer_id"})

    updates: dict[str, Any] = {}
    if "subject" in payload:
        updates["subject"] = validate_subject(payload["subject"])
    if "priority" in payload:
        updates["priority"] = validate_enum(
            payload["priority"], VALID_PRIORITIES, "priority"
        )
    if "status" in payload:
        updates["status"] = validate_enum(payload["status"], VALID_STATUSES, "status")

    if not updates:
        raise ApiError(
            "Provide at least one updatable field: subject, priority, or status.",
            400,
        )
    return updates


def _reject_disallowed_fields(
    payload: dict[str, Any],
    allowed_fields: set[str],
    extra_read_only: set[str] | None = None,
) -> None:
    read_only = set(READ_ONLY_TICKET_FIELDS)
    if extra_read_only:
        read_only.update(extra_read_only)

    for key in payload:
        if key in read_only:
            raise ApiError(f"Field '{key}' is read-only.", 400)
        if key not in allowed_fields:
            raise ApiError(f"Unknown field '{key}'.", 400)


def validate_ticket_query_params(args: Any) -> dict[str, Any]:
    """Validate filters and pagination query parameters for GET /api/tickets."""
    allowed_params = {"status", "priority", "page", "page_size"}
    for key in args.keys():
        if key not in allowed_params:
            raise ApiError(f"Unknown query parameter '{key}'.", 400)
        if len(args.getlist(key)) > 1:
            raise ApiError(f"Repeated query parameter '{key}' is not allowed.", 400)

    status = None
    if "status" in args:
        status = validate_enum(args["status"], VALID_STATUSES, "status")

    priority = None
    if "priority" in args:
        priority = validate_enum(args["priority"], VALID_PRIORITIES, "priority")

    page = DEFAULT_PAGE
    if "page" in args:
        page = _parse_bounded_query_int(args["page"], "page", 1, MAX_PAGE)

    page_size = DEFAULT_PAGE_SIZE
    if "page_size" in args:
        page_size = _parse_bounded_query_int(
            args["page_size"], "page_size", 1, MAX_PAGE_SIZE
        )

    return {
        "status": status,
        "priority": priority,
        "page": page,
        "page_size": page_size,
    }


def _parse_bounded_query_int(
    raw: str, name: str, minimum: int, maximum: int
) -> int:
    if not _POSITIVE_INT_PATTERN.match(raw):
        raise ApiError(
            f"Query parameter '{name}' must be an integer between {minimum} and {maximum}.",
            400,
        )
    value = int(raw)
    if value < minimum or value > maximum:
        raise ApiError(
            f"Query parameter '{name}' must be between {minimum} and {maximum}.",
            400,
        )
    return value


def validate_ticket_id(ticket_id: int) -> int:
    """Ensure route ticket ID fits positive 32-bit INT bounds; otherwise 404."""
    if ticket_id < INT32_MIN or ticket_id > INT32_MAX:
        raise ApiError("Ticket not found.", 404)
    return ticket_id
