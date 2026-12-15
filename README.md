# Support Ticket Management API

A RESTful backend built with **Python**, **Flask**, and **MySQL** (`InnoDB`, `utf8mb4`) to replace a shared service-desk spreadsheet. It manages seeded customers and support tickets with strict JSON/query validation, parameterized SQL, SQL joins, filtering, pagination, `GROUP BY` status reporting, and explicit transaction handling.

> See [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) for a complete overview of the problem, technology stack, architecture, database design, and engineering choices.

## Project Structure

```text
.
├── backend/
│   ├── app.py                  # Flask entrypoint & global JSON error handlers
│   ├── config.py               # Environment configuration & domain constants
│   ├── routes.py               # Flask Blueprint (/api) route definitions
│   ├── service.py              # Business logic, parameterized SQL, joins & transactions
│   ├── util.py                 # DB session/cleanup helper, validators & ApiError class
│   ├── schema.sql              # support_api database DDL and one-time seed data
│   ├── requirements.txt        # Python dependencies
│   └── .env.example            # Environment variable template (no real passwords)
├── postman_screenshots/        # Captured Postman screenshots for all demonstrations
├── postman_collection.json     # Postman collection for endpoints & required demos
├── PROJECT_OVERVIEW.md         # Project overview, tech stack & architecture doc
└── README.md
```

---

## Setup Instructions

### 1. Initialize the MySQL Database
Ensure MySQL 8.0+ is running locally, then run `backend/schema.sql` to create the `support_api` database, `customers` and `tickets` tables, and seed the 3 starter customers and 3 starter tickets:

```powershell
# PowerShell:
cmd /c "mysql -u root -p < backend\schema.sql"
```

### 2. Configure Python Environment
Create and activate a virtual environment inside `backend/`, then install dependencies:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 3. Configure Database Credentials
Copy `backend\.env.example` to `backend\.env` and set your local MySQL credentials (never commit `.env` or real passwords):

```powershell
Copy-Item .env.example .env
```

Edit `backend\.env`:
```env
DB_HOST=127.0.0.1
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_mysql_password_here
DB_NAME=support_api
FLASK_HOST=127.0.0.1
FLASK_PORT=5000
FLASK_DEBUG=false
```

### 4. Run the API Server
From inside `backend/`:

```powershell
python app.py
```

The API will listen on `http://127.0.0.1:5000`.

---

## API Endpoints & Examples

| Method | Path | Description | Success |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/customers` | List seeded customers | `200` |
| `POST` | `/api/tickets` | Create an open ticket (`Location` header returned) | `201` |
| `GET` | `/api/tickets` | Filter (`status`, `priority` with `AND`), sort by ID, paginate | `200` |
| `GET` | `/api/tickets/{id}` | Read one ticket (joined `customer_name`) | `200` |
| `PATCH` | `/api/tickets/{id}` | Edit any non-empty subset of `subject`, `priority`, `status` | `200` |
| `DELETE` | `/api/tickets/{id}` | Delete a `resolved` ticket (empty body) | `204` |
| `GET` | `/api/reports/tickets` | Count tickets by status (`GROUP BY`) + `total` | `200` |

### Create Ticket (`POST /api/tickets`)
```powershell
curl.exe -i -X POST http://127.0.0.1:5000/api/tickets `
  -H "Content-Type: application/json" `
  -d "{\"customer_id\": 1, \"subject\": \"Reset password\", \"priority\": \"high\"}"
```
Expected `201 Created` with header `Location: /api/tickets/4`:
```json
{
  "id": 4,
  "customer_id": 1,
  "customer_name": "Ananya Rao",
  "subject": "Reset password",
  "priority": "high",
  "status": "open"
}
```

### Filter & Paginate (`GET /api/tickets`)
```powershell
# High-priority open tickets
curl.exe -i "http://127.0.0.1:5000/api/tickets?priority=high&status=open"

# Page beyond available records -> 200 with items: []
curl.exe -i "http://127.0.0.1:5000/api/tickets?page=99"
```

### Update, Resolve, Delete & Verify 404 (`PATCH`, `DELETE`, `GET`)
```powershell
# Update ticket
curl.exe -i -X PATCH http://127.0.0.1:5000/api/tickets/4 `
  -H "Content-Type: application/json" `
  -d "{\"subject\": \"Reset student portal password\", \"status\": \"in_progress\"}"

# Repeat identical update (succeeds with 200)
curl.exe -i -X PATCH http://127.0.0.1:5000/api/tickets/4 `
  -H "Content-Type: application/json" `
  -d "{\"subject\": \"Reset student portal password\", \"status\": \"in_progress\"}"

# Resolve ticket
curl.exe -i -X PATCH http://127.0.0.1:5000/api/tickets/4 `
  -H "Content-Type: application/json" `
  -d "{\"status\": \"resolved\"}"

# Delete resolved ticket (204 No Content, empty body)
curl.exe -i -X DELETE http://127.0.0.1:5000/api/tickets/4

# Request deleted ticket again (404 Not Found)
curl.exe -i http://127.0.0.1:5000/api/tickets/4
```

### Status Report (`GET /api/reports/tickets`)
```powershell
curl.exe -i http://127.0.0.1:5000/api/reports/tickets
```

### Validation & Error Examples
```powershell
# Blank subject -> 400
curl.exe -i -X POST http://127.0.0.1:5000/api/tickets -H "Content-Type: application/json" -d "{\"customer_id\": 1, \"subject\": \"   \"}"

# Invalid customer_id -> 400
curl.exe -i -X POST http://127.0.0.1:5000/api/tickets -H "Content-Type: application/json" -d "{\"customer_id\": 999, \"subject\": \"Test\"}"

# Invalid priority -> 400
curl.exe -i -X POST http://127.0.0.1:5000/api/tickets -H "Content-Type: application/json" -d "{\"customer_id\": 1, \"subject\": \"Test\", \"priority\": \"urgent\"}"

# Empty PATCH -> 400
curl.exe -i -X PATCH http://127.0.0.1:5000/api/tickets/1 -H "Content-Type: application/json" -d "{}"

# Malformed JSON -> 400
curl.exe -i -X POST http://127.0.0.1:5000/api/tickets -H "Content-Type: application/json" -d "{\"customer_id\": 1,"

# Invalid / repeated / unknown pagination & query params -> 400
curl.exe -i "http://127.0.0.1:5000/api/tickets?page=0"
curl.exe -i "http://127.0.0.1:5000/api/tickets?status=open&status=resolved"
curl.exe -i "http://127.0.0.1:5000/api/tickets?unknown=1"

# Wrong Content-Type -> 415
curl.exe -i -X POST http://127.0.0.1:5000/api/tickets -H "Content-Type: text/plain" -d "{\"customer_id\": 1, \"subject\": \"Test\"}"

# Delete non-resolved ticket -> 409
curl.exe -i -X DELETE http://127.0.0.1:5000/api/tickets/1
```

You can also import `postman_collection.json` into Postman to run all requests in sequence.

---

## Response Evidence (`postman_screenshots/`)

Postman screenshots demonstrating every required flow and rejection are stored in `postman_screenshots/`:

- **Initial Reads & Status Report** (`postman_screenshots/Initial Reads & Status Report/`):
  - [Screenshot 11:52:01](postman_screenshots/Initial%20Reads%20%26%20Status%20Report/Screenshot%202026-12-15%20115201.png)
  - [Screenshot 11:52:49](postman_screenshots/Initial%20Reads%20%26%20Status%20Report/Screenshot%202026-12-15%20115249.png)
  - [Screenshot 11:53:10](postman_screenshots/Initial%20Reads%20%26%20Status%20Report/Screenshot%202026-12-15%20115310.png)
  - [Screenshot 11:53:38](postman_screenshots/Initial%20Reads%20%26%20Status%20Report/Screenshot%202026-12-15%20115338.png)
- **Required Demonstrations** (`postman_screenshots/Required Demonstrations/` — filter `priority=high&status=open`, `page=99` empty page, `201` create + `Location` header, `PATCH` update & repeat, resolve, `204` delete, `404` re-fetch, before/after report counts):
  - [Screenshot 12:05:45](postman_screenshots/Required%20Demonstrations/Screenshot%202026-12-15%20120545.png)
  - [Screenshot 12:06:40](postman_screenshots/Required%20Demonstrations/Screenshot%202026-12-15%20120640.png)
  - [Screenshot 12:08:20](postman_screenshots/Required%20Demonstrations/Screenshot%202026-12-15%20120820.png)
  - [Screenshot 12:09:06](postman_screenshots/Required%20Demonstrations/Screenshot%202026-12-15%20120906.png)
  - [Screenshot 12:10:09](postman_screenshots/Required%20Demonstrations/Screenshot%202026-12-15%20121009.png)
  - [Screenshot 12:11:13](postman_screenshots/Required%20Demonstrations/Screenshot%202026-12-15%20121113.png)
  - [Screenshot 12:11:42](postman_screenshots/Required%20Demonstrations/Screenshot%202026-12-15%20121142.png)
- **Validation & Business Rule Rejections** (`postman_screenshots/Validation & Business Rule Rejections/` — blank subject, invalid customer, invalid priority, empty `PATCH`, malformed JSON, invalid pagination):
  - [Screenshot 12:14:44](postman_screenshots/Validation%20%26%20Business%20Rule%20Rejections/Screenshot%202026-12-15%20121444.png)
  - [Screenshot 12:16:47](postman_screenshots/Validation%20%26%20Business%20Rule%20Rejections/Screenshot%202026-12-15%20121647.png)
  - [Screenshot 12:20:38](postman_screenshots/Validation%20%26%20Business%20Rule%20Rejections/Screenshot%202026-12-15%20122038.png)
  - [Screenshot 12:22:29](postman_screenshots/Validation%20%26%20Business%20Rule%20Rejections/Screenshot%202026-12-15%20122229.png)
  - [Screenshot 12:24:07](postman_screenshots/Validation%20%26%20Business%20Rule%20Rejections/Screenshot%202026-12-15%20122407.png)
  - [Screenshot 12:24:43](postman_screenshots/Validation%20%26%20Business%20Rule%20Rejections/Screenshot%202026-12-15%20122443.png)

---

## Design Explanations

### 1. Table Relationship & SQL Join
- `customers` (`id` PK, `email` UNIQUE) and `tickets` (`id` PK, `customer_id` FK referencing `customers.id`) form a **one-to-many** relationship (`ON DELETE RESTRICT ON UPDATE CASCADE`), guaranteeing every ticket belongs to a valid customer.
- `customer_name` is never stored redundantly on `tickets`; instead, `service.py` retrieves it dynamically via `INNER JOIN customers c ON t.customer_id = c.id` on `POST`, `GET`, and `PATCH`.

### 2. Transactions & Resource Handling
- `util.db_cursor()` opens each MySQL connection with `autocommit=False` and manages its lifecycle in a `try / except / finally` context manager.
- Write operations (`create_ticket`, `update_ticket`, `delete_ticket`) execute their existence/status checks (`SELECT ... FOR UPDATE`) and mutations atomically within a single transaction, committing only on success and rolling back on any exception.
- Cursors and connections are always closed in `finally`. Any `mysql.connector.Error` is mapped to HTTP `503` with `{"error": "Database service unavailable."}` so credentials and SQL details are never exposed.

### 3. Validation Choices
- **Strict JSON & Media Type:** `POST` and `PATCH` enforce `Content-Type: application/json` (`415` otherwise) and require a non-empty JSON object without `null`, unknown, or read-only (`id`, `customer_name`, and `customer_id` on `PATCH`) fields (`400`).
- **Type & Range Safety:** `customer_id` explicitly rejects booleans (`isinstance(value, bool)`) and enforces signed 32-bit positive integer bounds (`1` to `2147483647`). `subject` is trimmed and checked for `1..120` characters.
- **Query Parameter Strictness:** `GET /api/tickets` inspects `request.args` for unknown parameters, repeated keys (`len(getlist(key)) > 1`), invalid enums, and out-of-range integer bounds (`page` `1..1000000`, `page_size` `1..100`), rejecting any violation with `400`.
