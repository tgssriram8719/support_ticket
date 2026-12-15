# Support Ticket Management API – Project Documentation

## 1. Project Overview
The **Support Ticket Management API** is a backend REST service built for a training institute's small service desk to replace a shared spreadsheet. It provides a reliable, multi-user JSON API backed by MySQL so support staff can view registered customers, create and track support issues, filter urgent or open work, update progress, safely remove resolved tickets, and monitor workload counts by status.

---

## 2. Objectives
We developed this project to achieve the following technical and operational goals:
- **Replace ad-hoc spreadsheet tracking** with a structured relational database (`support_api`) that enforces data integrity.
- **Model relational data cleanly** using primary keys, a unique constraint (`customers.email`), and a foreign key (`tickets.customer_id → customers.id`).
- **Expose clean REST endpoints** in Flask using standard HTTP methods (`GET`, `POST`, `PATCH`, `DELETE`), proper status codes (`200`, `201`, `204`, `400`, `404`, `409`, `415`, `503`), and JSON payloads.
- **Ensure safe SQL and transaction handling** using parameterized `%s` queries, `INNER JOIN` lookups, `GROUP BY` aggregations, explicit `commit`/`rollback`, row locking (`FOR UPDATE`), and reliable connection/cursor cleanup.
- **Enforce strict input validation** so malformed JSON, invalid types/ranges, unknown fields, and invalid query parameters are rejected consistently before hitting the database.

---

## 3. Technologies Used

| Technology | Role & Responsibility |
| :--- | :--- |
| **Python (`3.14`)** | Core backend programming language for modular application logic (`config.py`, `routes.py`, `service.py`, `util.py`, `app.py`). |
| **Flask (`3.1.0`)** | Lightweight web framework handling `/api` Blueprint routing, JSON parsing/serialization, HTTP status codes, `Location` headers, and global JSON error handlers. |
| **MySQL (`8.0`, `InnoDB`, `utf8mb4`)** | Relational database persisting `customers` and `tickets`, enforcing primary/unique/foreign keys and `ENUM` defaults. |
| **REST API (JSON over HTTP)** | Stateless resource interface exposing customers, tickets, and status reports via standard HTTP methods (`GET`, `POST`, `PATCH`, `DELETE`). |
| **Supporting Libraries & Tools** | `mysql-connector-python` (`9.2.0`) for parameterized SQL & transactions; `python-dotenv` (`1.0.1`) for `.env` config; **Postman** (`postman_collection.json`) for testing and evidence capture. |

---

## 4. Database Design
The `support_api` database (`InnoDB`, `utf8mb4`) is defined in [backend/schema.sql](backend/schema.sql) and contains two related tables in a **one-to-many (`1:N`)** relationship (one customer can have many tickets; every ticket must belong to an existing customer):

### `customers` Table
| Column | Type & Constraints | Purpose |
| :--- | :--- | :--- |
| `id` | `INT AUTO_INCREMENT PRIMARY KEY` | Unique customer identifier |
| `name` | `VARCHAR(80) NOT NULL` | Customer full name |
| `email` | `VARCHAR(120) NOT NULL UNIQUE` | Unique customer email address |

### `tickets` Table
| Column | Type & Constraints | Purpose |
| :--- | :--- | :--- |
| `id` | `INT AUTO_INCREMENT PRIMARY KEY` | Unique ticket identifier |
| `customer_id` | `INT NOT NULL`, `FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE RESTRICT ON UPDATE CASCADE` | Links each ticket to an existing customer |
| `subject` | `VARCHAR(120) NOT NULL` | Short issue description |
| `priority` | `ENUM('low', 'medium', 'high') NOT NULL DEFAULT 'medium'` | Ticket urgency |
| `status` | `ENUM('open', 'in_progress', 'resolved') NOT NULL DEFAULT 'open'` | Current workflow state |

### Starter Seed Data & SQL Join
- `schema.sql` seeds 3 customers (`Ananya Rao`, `Ravi Kumar`, `Meera Shah`) and 3 starter tickets (`Unable to log in`, `Invoice download fails`, `Update contact details`) once using `INSERT IGNORE`.
- The `tickets` table intentionally does **not** store `customer_name`. Instead, `backend/service.py` resolves `customer_name` dynamically via:
  ```sql
  SELECT t.id, t.customer_id, c.name AS customer_name, t.subject, t.priority, t.status
  FROM tickets t
  INNER JOIN customers c ON t.customer_id = c.id
  ```

---

## 5. API Endpoints

All endpoints are registered under `/api` in [backend/routes.py](backend/routes.py):

| # | Method | Path | Purpose | Success Code |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `GET` | `/api/customers` | List all seeded customers ordered by ascending `id` | `200 OK` |
| 2 | `POST` | `/api/tickets` | Create a new `open` ticket for an existing customer and return `Location: /api/tickets/{id}` | `201 Created` |
| 3 | `GET` | `/api/tickets` | List tickets sorted by ascending `id`, with optional `status` & `priority` (`AND`) filters and `page` / `page_size` pagination | `200 OK` |
| 4 | `GET` | `/api/tickets/{id}` | Retrieve a single ticket with `customer_name` from the SQL `JOIN` | `200 OK` |
| 5 | `PATCH` | `/api/tickets/{id}` | Partially update any non-empty subset of `subject`, `priority`, and `status` | `200 OK` |
| 6 | `DELETE` | `/api/tickets/{id}` | Delete a `resolved` ticket (`409` if `open` or `in_progress`), returning an empty body | `204 No Content` |
| 7 | `GET` | `/api/reports/tickets` | Aggregate ticket counts by status (`GROUP BY status`), reporting all three statuses (including `0`) plus `total` | `200 OK` |

---

## 6. Validation and Error Handling

Validation and error formatting live in [backend/util.py](backend/util.py) and [backend/app.py](backend/app.py). Every error response returns structured JSON `{"error": "message"}` rather than HTML pages.

### Input & Business Rule Validation
- **Content-Type (`415 Unsupported Media Type`):** `POST` and `PATCH` require `Content-Type: application/json`.
- **JSON Structure (`400 Bad Request`):** Rejects malformed JSON, non-object payloads (arrays/primitives), empty objects `{}`, `null` values, unknown fields, and read-only fields (`id`, `customer_name`, plus `customer_id` on `PATCH`).
- **Field Rules (`400 Bad Request`):**
  - `customer_id`: Must be a JSON integer from `1` to `2147483647`; booleans (`true`/`false`) are explicitly rejected, and unknown `customer_id` values return `400`.
  - `subject`: Must be a string; leading/trailing whitespace is trimmed and length must be `1`–`120` characters after trimming.
  - `priority`: Must be `low`, `medium` (default), or `high`.
  - `status`: Must be `open`, `in_progress`, or `resolved`. New tickets created via `POST` must be `open` (default `open`); `PATCH` permits any listed status transition, including repeating the same update.
- **Query Parameter Rules (`400 Bad Request`):** `GET /api/tickets` allows only `status`, `priority`, `page` (`1`–`1000000`, default `1`), and `page_size` (`1`–`100`, default `10`), rejecting invalid values, unknown keys, or repeated query parameters.

### Resource State, Transactions & Database Errors
- **Missing Resources (`404 Not Found`):** `GET`, `PATCH`, and `DELETE` on non-existent or out-of-bounds ticket IDs return `404`.
- **Conflict Protection (`409 Conflict`):** `DELETE /api/tickets/{id}` checks the row inside a `SELECT ... FOR UPDATE` transaction and returns `409` if the ticket is `open` or `in_progress`.
- **Safe Transaction & DB Failure Handling (`503 Service Unavailable`):** `db_cursor()` disables autocommit, commits on success, rolls back on errors, and closes cursors/connections in `finally`. Any MySQL failure returns `503` with `{"error": "Database service unavailable."}` without exposing credentials, tracebacks, or SQL.

---

## 7. Setup and Execution

### 1. Initialize the MySQL Database
Ensure MySQL 8.0+ is running locally, then run [backend/schema.sql](backend/schema.sql) once from the project root:

```powershell
cmd /c "mysql -u root -p < backend\schema.sql"
```

### 2. Create Virtual Environment & Install Dependencies
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Configure Environment Variables
Copy `backend\.env.example` to `backend\.env` and enter your MySQL credentials (`.env` is gitignored so real passwords are never committed):

```powershell
Copy-Item .env.example .env
```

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

### 4. Start the Flask Server
From inside `backend/`:

```powershell
.\.venv\Scripts\python.exe app.py
```

The API server runs at `http://127.0.0.1:5000`.

---

## 8. Testing

All endpoints, required demonstrations, and rejection cases can be exercised via [postman_collection.json](postman_collection.json) or `curl.exe`.

### Examples of Successful Requests
- **Create Ticket (`POST /api/tickets`) → `201 Created`** (with header `Location: /api/tickets/4`):
  ```json
  // Request
  {"customer_id": 1, "subject": "Reset password", "priority": "high"}

  // Response
  {
    "id": 4,
    "customer_id": 1,
    "customer_name": "Ananya Rao",
    "subject": "Reset password",
    "priority": "high",
    "status": "open"
  }
  ```
- **Filter High-Priority Open Tickets (`GET /api/tickets?priority=high&status=open`) → `200 OK`**
- **Out-of-Range Page (`GET /api/tickets?page=99`) → `200 OK`** returning `{"items": [], "page": 99, "page_size": 10}`
- **Update, Repeat Update, Resolve (`PATCH /api/tickets/4`) → `200 OK`**
- **Delete Resolved Ticket (`DELETE /api/tickets/4`) → `204 No Content`** (empty body), followed by `GET /api/tickets/4` → **`404 Not Found`**
- **Status Report (`GET /api/reports/tickets`) → `200 OK`** before create (`total: 3`), after create (`total: 4`), and after delete (`total: 3`)

### Examples of Failed / Rejected Requests
- **Blank subject** (`"   "`) → `400 Bad Request`
- **Invalid customer** (`"customer_id": 999` or `true`) → `400 Bad Request`
- **Invalid priority** (`"priority": "urgent"`) → `400 Bad Request`
- **Empty `PATCH`** (`{}`) → `400 Bad Request`
- **Malformed JSON** → `400 Bad Request`
- **Invalid / repeated / unknown query params** (`?page=0`, `?status=open&status=resolved`, `?unknown=1`) → `400 Bad Request`
- **Wrong `Content-Type`** (`text/plain`) → `415 Unsupported Media Type`
- **Deleting an `open` or `in_progress` ticket** → `409 Conflict`

### Captured Postman Screenshots (`postman_screenshots/`)
- **Initial Reads & Status Report:**
  - [Customers / Tickets / Report Screenshot 1](postman_screenshots/Initial%20Reads%20%26%20Status%20Report/Screenshot%202026-12-15%20115201.png)
  - [Customers / Tickets / Report Screenshot 2](postman_screenshots/Initial%20Reads%20%26%20Status%20Report/Screenshot%202026-12-15%20115249.png)
  - [Customers / Tickets / Report Screenshot 3](postman_screenshots/Initial%20Reads%20%26%20Status%20Report/Screenshot%202026-12-15%20115310.png)
  - [Customers / Tickets / Report Screenshot 4](postman_screenshots/Initial%20Reads%20%26%20Status%20Report/Screenshot%202026-12-15%20115338.png)
- **Required Demonstrations (Filters, Pagination, Lifecycle & Reports):**
  - [Demo Screenshot 1](postman_screenshots/Required%20Demonstrations/Screenshot%202026-12-15%20120545.png)
  - [Demo Screenshot 2](postman_screenshots/Required%20Demonstrations/Screenshot%202026-12-15%20120640.png)
  - [Demo Screenshot 3](postman_screenshots/Required%20Demonstrations/Screenshot%202026-12-15%20120820.png)
  - [Demo Screenshot 4](postman_screenshots/Required%20Demonstrations/Screenshot%202026-12-15%20120906.png)
  - [Demo Screenshot 5](postman_screenshots/Required%20Demonstrations/Screenshot%202026-12-15%20121009.png)
  - [Demo Screenshot 6](postman_screenshots/Required%20Demonstrations/Screenshot%202026-12-15%20121113.png)
  - [Demo Screenshot 7](postman_screenshots/Required%20Demonstrations/Screenshot%202026-12-15%20121142.png)
- **Validation & Business Rule Rejections:**
  - [Rejection Screenshot 1](postman_screenshots/Validation%20%26%20Business%20Rule%20Rejections/Screenshot%202026-12-15%20121444.png)
  - [Rejection Screenshot 2](postman_screenshots/Validation%20%26%20Business%20Rule%20Rejections/Screenshot%202026-12-15%20121647.png)
  - [Rejection Screenshot 3](postman_screenshots/Validation%20%26%20Business%20Rule%20Rejections/Screenshot%202026-12-15%20122038.png)
  - [Rejection Screenshot 4](postman_screenshots/Validation%20%26%20Business%20Rule%20Rejections/Screenshot%202026-12-15%20122229.png)
  - [Rejection Screenshot 5](postman_screenshots/Validation%20%26%20Business%20Rule%20Rejections/Screenshot%202026-12-15%20122407.png)
  - [Rejection Screenshot 6](postman_screenshots/Validation%20%26%20Business%20Rule%20Rejections/Screenshot%202026-12-15%20122443.png)
