"""Flask HTTP routes for customers, tickets, and ticket status reports."""

from flask import Blueprint, Response, jsonify, request

import service
from util import (
    parse_json_object,
    validate_create_ticket_payload,
    validate_patch_ticket_payload,
    validate_ticket_id,
    validate_ticket_query_params,
)

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.get("/customers")
def list_customers_route() -> tuple[Response, int]:
    """List seeded customers ordered by ID."""
    customers = service.list_customers()
    return jsonify({"items": customers}), 200


@api_bp.post("/tickets")
def create_ticket_route() -> tuple[Response, int]:
    """Create a new open ticket and return 201 with Location header."""
    payload = parse_json_object(request)
    validated = validate_create_ticket_payload(payload)
    ticket = service.create_ticket(validated)

    response = jsonify(ticket)
    response.headers["Location"] = f"/api/tickets/{ticket['id']}"
    return response, 201


@api_bp.get("/tickets")
def list_tickets_route() -> tuple[Response, int]:
    """List tickets with optional status/priority AND filters and pagination."""
    params = validate_ticket_query_params(request.args)
    result = service.list_tickets(
        status=params["status"],
        priority=params["priority"],
        page=params["page"],
        page_size=params["page_size"],
    )
    return jsonify(result), 200


@api_bp.get("/tickets/<int:ticket_id>")
def get_ticket_route(ticket_id: int) -> tuple[Response, int]:
    """Fetch a single ticket by ID."""
    validated_id = validate_ticket_id(ticket_id)
    ticket = service.get_ticket(validated_id)
    return jsonify(ticket), 200


@api_bp.patch("/tickets/<int:ticket_id>")
def patch_ticket_route(ticket_id: int) -> tuple[Response, int]:
    """Update subject, priority, and/or status on an existing ticket."""
    validated_id = validate_ticket_id(ticket_id)
    payload = parse_json_object(request)
    updates = validate_patch_ticket_payload(payload)
    ticket = service.update_ticket(validated_id, updates)
    return jsonify(ticket), 200


@api_bp.delete("/tickets/<int:ticket_id>")
def delete_ticket_route(ticket_id: int) -> Response:
    """Delete a resolved ticket and return 204 with an empty body."""
    validated_id = validate_ticket_id(ticket_id)
    service.delete_ticket(validated_id)
    return Response(status=204)


@api_bp.get("/reports/tickets")
def ticket_report_route() -> tuple[Response, int]:
    """Return ticket counts grouped by status plus total remaining tickets."""
    report = service.get_ticket_report()
    return jsonify(report), 200
