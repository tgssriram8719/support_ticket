# Project Overview: Support Ticket Management API

## 1. Problem & Scenario
A training institute's small service desk handles support requests covering login access, invoices, and account details. Previously tracked in a shared spreadsheet, these records needed a reliable multi-user backend with data integrity, structured filtering, and workload reporting.

This project replaces that spreadsheet with a **RESTful JSON API** backed by **MySQL**, enabling support staff to:
- View registered customers.
- Create new support tickets linked to existing customers.
- Filter tickets by `status` and `priority`, sorted deterministically and paginated.
- Read individual ticket details (with `customer_name` resolved via SQL `JOIN`).
- Update ticket subjects, priorities, and statuses.
- Delete resolved tickets (while protecting open or in-progress tickets from accidental deletion).
- View real-time ticket counts grouped by status (`open`, `in_progress`, `resolved`) and total remaining tickets.

---

## 2. Technologies Used

| Layer / Tool | Technology | Purpose in This Project |
| :--- | :--- | :--- |
| **Language** | Python 3.14 | Core application logic, input validation, and structured error handling |
| **Web Framework** | Flask 3.1.0 | HTTP routing (`Blueprint`), JSON request/response handling, status codes, and global error handlers |
| **Database** | MySQL 8.0 (`InnoDB`, `utf8mb4`) | Persistent relational storage enforcing primary keys, unique constraints, foreign keys, and enums |
| **DB Driver** | `mysql-connector-python` 9.2.0 | Parameterized SQL execution (`%s` placeholders) and explicit transaction control |
| **Config Management** | `python-dotenv` 1.0.1 | Loads local DB/server credentials from `backend/.env` without hardcoding secrets |
| **API Testing** | Postman (`postman_collection.json`) | Manual & reproducible verification of endpoints, headers, and rejection cases |

---

## 3. Architecture & Module Responsibilities

The backend follows a clean layered architecture inside `backend/`:

- **`backend/app.py`** — Application entrypoint (`create_app()`). Registers the `/api` Blueprint and global JSON error handlers (`400`, `404`, `405`, `415`, `500`) so the API never returns HTML error pages.
- **`backend/config.py`** — Loads environment variables (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, Flask host/port) and defines domain constants (valid enums, pagination limits, `INT32` bounds, read-only fields).
- **`backend/routes.py`** — HTTP controller layer (`api_bp`). Maps REST endpoints to request validators and service calls, sets the `Location` header on `201 Created`, and returns an empty body on `204 No Content`.
- **`backend/service.py`** — Data-access & business logic layer. Contains all parameterized SQL queries, `INNER JOIN` lookups for `customer_name`, `GROUP BY` status aggregation, and `SELECT ... FOR UPDATE` transactional updates/deletes.
- **`backend/util.py`** — Shared infrastructure & validation layer. Provides the `db_cursor()` context manager (`commit` / `rollback` / `close` + `503` DB error sanitization), `ApiError`, and strict JSON, field, and query-parameter validators.
- **`backend/schema.sql`** — Database DDL (`support_api`, `customers`, `tickets`) and one-time starter seed records (`INSERT IGNORE`).

---

## 4. Database Design & Relationship

- **One-to-Many Relationship (`1:N`):** One row in `customers` can have many rows in `tickets` via `tickets.customer_id → customers.id` (`ON DELETE RESTRICT ON UPDATE CASCADE`).
- **Constraints:**
  - `customers`: `id` (`INT AUTO_INCREMENT PRIMARY KEY`), `name` (`VARCHAR(80) NOT NULL`), `email` (`VARCHAR(120) NOT NULL UNIQUE`).
  - `tickets`: `id` (`INT AUTO_INCREMENT PRIMARY KEY`), `customer_id` (`INT NOT NULL` FK), `subject` (`VARCHAR(120) NOT NULL`), `priority` (`ENUM('low', 'medium', 'high') DEFAULT 'medium'`), `status` (`ENUM('open', 'in_progress', 'resolved') DEFAULT 'open'`).
- **No Redundant Customer Name:** `tickets` stores only `customer_id`; every ticket response retrieves `customer_name` dynamically using:
  ```sql
  INNER JOIN customers c ON t.customer_id = c.id
  ```

---

## 5. Key Engineering Choices

### Transactions & Resource Safety
- Every database operation uses `util.db_cursor()`, which disables autocommit (`autocommit=False`), commits write operations only on success, rolls back on any error, and closes cursors/connections in `finally`.
- `PATCH` and `DELETE` lock the target row with `SELECT ... FOR UPDATE` inside the transaction before updating or enforcing the `409 Conflict` check on non-resolved deletions.
- Database failures raise `ApiError("Database service unavailable.", 503)` without leaking connection strings, passwords, stack traces, or raw SQL.

### Strict Input & Query Validation
- **Media Type & JSON:** Missing/non-JSON `Content-Type` returns `415`; malformed JSON, non-object JSON, empty `{}` objects, `null` values, unknown fields, and read-only fields (`id`, `customer_name`, and `customer_id` on `PATCH`) return `400`.
- **Type Safety:** `customer_id` rejects booleans (`isinstance(value, bool)`) and enforces `1..2147483647`. `subject` is whitespace-trimmed and checked for `1..120` characters.
- **Query String Strictness:** `GET /api/tickets` rejects unknown parameters, repeated parameters (`len(args.getlist(key)) > 1`), invalid enums, and out-of-range pagination (`page` `1..1000000`, `page_size` `1..100`) with `400`.

---

## 6. Verification & Evidence
- Importable Postman suite: [postman_collection.json](postman_collection.json)
- Captured Postman response screenshots: [postman_screenshots/](postman_screenshots/)
  - `Initial Reads & Status Report/` (customers, tickets, single ticket, initial report)
  - `Required Demonstrations/` (filtered `high` + `open` list, `page=99` empty page, `201` create with `Location` header, `PATCH` update & idempotent repeat, resolve, `204` delete, `404` re-fetch, before/after report counts)
  - `Validation & Business Rule Rejections/` (blank subject, invalid customer, invalid priority, empty `PATCH`, malformed JSON, invalid pagination)
- Setup & curl walkthrough: [README.md](README.md)
