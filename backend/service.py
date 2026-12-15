"""Business logic and parameterized SQL queries for customers, tickets, and reports."""

from typing import Any

from config import VALID_STATUSES
from util import ApiError, db_cursor

_TICKET_JOIN_SELECT = """
    SELECT
        t.id,
        t.customer_id,
        c.name AS customer_name,
        t.subject,
        t.priority,
        t.status
    FROM tickets t
    INNER JOIN customers c ON t.customer_id = c.id
"""


def list_customers() -> list[dict[str, Any]]:
    """Return all customers ordered by ascending ID."""
    with db_cursor(dictionary=True, write=False) as (_conn, cursor):
        cursor.execute("SELECT id, name, email FROM customers ORDER BY id ASC")
        return cursor.fetchall()


def create_ticket(data: dict[str, Any]) -> dict[str, Any]:
    """Create a ticket for an existing customer and return the joined ticket record."""
    with db_cursor(dictionary=True, write=True) as (_conn, cursor):
        cursor.execute(
            "SELECT id FROM customers WHERE id = %s",
            (data["customer_id"],),
        )
        if cursor.fetchone() is None:
            raise ApiError("Customer not found for the given customer_id.", 400)

        cursor.execute(
            """
            INSERT INTO tickets (customer_id, subject, priority, status)
            VALUES (%s, %s, %s, %s)
            """,
            (
                data["customer_id"],
                data["subject"],
                data["priority"],
                data["status"],
            ),
        )
        ticket_id = cursor.lastrowid

        cursor.execute(
            f"{_TICKET_JOIN_SELECT} WHERE t.id = %s",
            (ticket_id,),
        )
        ticket = cursor.fetchone()
        if ticket is None:
            raise ApiError("Failed to retrieve created ticket.", 503)
        return ticket


def list_tickets(
    *,
    status: str | None,
    priority: str | None,
    page: int,
    page_size: int,
) -> dict[str, Any]:
    """Filter, sort, and paginate tickets joined with customer names."""
    conditions: list[str] = []
    params: list[Any] = []

    if status is not None:
        conditions.append("t.status = %s")
        params.append(status)
    if priority is not None:
        conditions.append("t.priority = %s")
        params.append(priority)

    where_clause = f" WHERE {' AND '.join(conditions)}" if conditions else ""
    offset = (page - 1) * page_size

    query = f"{_TICKET_JOIN_SELECT}{where_clause} ORDER BY t.id ASC LIMIT %s OFFSET %s"
    params.extend([page_size, offset])

    with db_cursor(dictionary=True, write=False) as (_conn, cursor):
        cursor.execute(query, tuple(params))
        items = cursor.fetchall()

    return {
        "items": items,
        "page": page,
        "page_size": page_size,
    }


def get_ticket(ticket_id: int) -> dict[str, Any]:
    """Fetch a single ticket joined with its customer name, or raise 404."""
    with db_cursor(dictionary=True, write=False) as (_conn, cursor):
        cursor.execute(
            f"{_TICKET_JOIN_SELECT} WHERE t.id = %s",
            (ticket_id,),
        )
        ticket = cursor.fetchone()

    if ticket is None:
        raise ApiError("Ticket not found.", 404)
    return ticket


def update_ticket(ticket_id: int, updates: dict[str, Any]) -> dict[str, Any]:
    """Update a subset of ticket fields in a transaction and return the joined record."""
    allowed_columns = ("subject", "priority", "status")
    set_clauses: list[str] = []
    params: list[Any] = []

    for col in allowed_columns:
        if col in updates:
            set_clauses.append(f"{col} = %s")
            params.append(updates[col])

    with db_cursor(dictionary=True, write=True) as (_conn, cursor):
        cursor.execute(
            "SELECT id FROM tickets WHERE id = %s FOR UPDATE",
            (ticket_id,),
        )
        if cursor.fetchone() is None:
            raise ApiError("Ticket not found.", 404)

        update_sql = f"UPDATE tickets SET {', '.join(set_clauses)} WHERE id = %s"
        params.append(ticket_id)
        cursor.execute(update_sql, tuple(params))

        cursor.execute(
            f"{_TICKET_JOIN_SELECT} WHERE t.id = %s",
            (ticket_id,),
        )
        ticket = cursor.fetchone()
        if ticket is None:
            raise ApiError("Ticket not found.", 404)
        return ticket


def delete_ticket(ticket_id: int) -> None:
    """Delete a ticket only if its status is 'resolved' (404 missing, 409 otherwise)."""
    with db_cursor(dictionary=True, write=True) as (_conn, cursor):
        cursor.execute(
            "SELECT id, status FROM tickets WHERE id = %s FOR UPDATE",
            (ticket_id,),
        )
        row = cursor.fetchone()
        if row is None:
            raise ApiError("Ticket not found.", 404)
        if row["status"] != "resolved":
            raise ApiError("Only resolved tickets can be deleted.", 409)

        cursor.execute("DELETE FROM tickets WHERE id = %s", (ticket_id,))


def get_ticket_report() -> dict[str, int]:
    """Return ticket counts for all three statuses (including 0) and total."""
    counts = {status: 0 for status in VALID_STATUSES}

    with db_cursor(dictionary=True, write=False) as (_conn, cursor):
        cursor.execute(
            "SELECT status, COUNT(*) AS count FROM tickets GROUP BY status"
        )
        for row in cursor.fetchall():
            status_name = row["status"]
            if status_name in counts:
                counts[status_name] = int(row["count"])

    counts["total"] = sum(counts.values())
    return counts
