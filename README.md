# Wish Master

A personal shopping wish list tracker API built with **Flask**, **SQLAlchemy**, and **Flask-Migrate**.

Shoppers can register an account, save items they plan to buy, browse and filter wish list items, update details like price, priority, or purchased status as plans change, and delete items they have bought or no longer want. Ownership rules ensure that only the logged-in owner of a wish list item can modify or delete it.

---

## Features

- **Application Factory Pattern:** `create_app(config_name)` in `app/__init__.py` with separate `development` and `testing` configurations.
- **Environment-Driven Config:** Loads secrets, database URIs, and runtime flags from `.env` via `python-dotenv` (with `.env.example` committed as a safe template).
- **Shopper Authentication & Ownership:** Session-based registration, login, logout, and ownership enforcement (`401` before `404`, and `403` before payload validation on `PATCH`/`DELETE`).
- **Wish List CRUD + Filtering & Sorting:** Full REST endpoints with query validation (`priority`, `purchased`, `sort`, `limit`) and strict payload validation.
- **Database Migrations:** Schema versioned with Alembic via Flask-Migrate (`users` and `wishlist_items`).
- **Automated Test Suite:** `pytest` suite covering public reads, query/body validation, authentication, ownership, and status-code check order.

---

## Tech Stack

- **Language:** Python 3.12+
- **Web Framework:** Flask 3
- **ORM & Migrations:** Flask-SQLAlchemy (SQLAlchemy 2), Flask-Migrate (Alembic)
- **Database:** SQLite (local development and in-memory SQLite for testing)
- **Configuration:** `python-dotenv`
- **Testing:** `pytest`

---

## Project Structure

```text
wish_master/
├── .env.example                 # Template for required environment variables
├── .gitignore                   # Excludes .venv/, .env, instance/, *.db, caches
├── README.md
├── pytest.ini                   # Configures pytest discovery and pythonpath
├── requirements.txt             # Pinned Python dependencies
├── wsgi.py                      # WSGI / Flask CLI entry point
├── app/
│   ├── __init__.py              # create_app(config_name) factory
│   ├── auth.py                  # get_current_user() and @login_required helpers
│   ├── config.py                # BaseConfig, DevelopmentConfig, TestingConfig
│   ├── extensions.py            # Unbound SQLAlchemy (db) and Migrate (migrate)
│   ├── models/
│   │   ├── __init__.py          # Exports models for Alembic auto-discovery
│   │   ├── user.py              # User (shopper) model
│   │   └── wishlist_item.py     # WishlistItem model (FK -> users.id)
│   └── blueprints/
│       ├── __init__.py
│       ├── auth.py              # /auth/register, /auth/login, /auth/logout, /auth/me
│       └── wishlist.py          # /health and /wishlist-items endpoints
├── migrations/                  # Alembic migration environment and versions
│   └── versions/
│       └── ba3248301d86_create_users_and_wishlist_items_tables.py
└── tests/
    └── test_wishlist.py         # Automated endpoint, auth, and ownership tests
```

---

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/one2die4/wish_master.git
cd wish_master
```

### 2. Create and activate a virtual environment

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows (PowerShell):**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Copy `.env.example` to `.env` and update `SECRET_KEY` as needed:

```bash
cp .env.example .env
```

| Variable | Description | Default / Example |
| --- | --- | --- |
| `FLASK_APP` | Entry point for Flask CLI | `wsgi:app` |
| `FLASK_CONFIG` | Active config profile (`development` or `testing`) | `development` |
| `FLASK_RUN_HOST` | Host interface for `flask run` | `127.0.0.1` |
| `FLASK_RUN_PORT` | Port for `flask run` | `5000` |
| `SECRET_KEY` | Secret key used to sign session cookies | *(set a random string)* |
| `DATABASE_URL` | SQLAlchemy URI for development | `sqlite:///wish_master.db` |
| `TEST_DATABASE_URL` | SQLAlchemy URI for `TestingConfig` | `sqlite:///:memory:` |
| `SQLALCHEMY_ECHO` | Set to `true` to log generated SQL queries | `false` |

### 5. Apply database migrations

```bash
flask db upgrade
```

### 6. Start the development server

```bash
flask run
```

The API will be available at `http://127.0.0.1:5000`.

---

## Data Models

### `User` (`users`)
| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `username` | String(80) | Unique, required |
| `email` | String(120) | Unique, required (stored lowercase) |
| `password_hash` | String(256) | Hashed via Werkzeug |
| `created_at` | DateTime (UTC) | Auto-populated |

### `WishlistItem` (`wishlist_items`)
| Column | Type | Notes |
| --- | --- | --- |
| `id` | Integer | Primary key |
| `user_id` | Integer | Foreign key → `users.id`, indexed, required |
| `title` | String(200) | Required, non-empty |
| `price` | Numeric(10, 2) | Optional, must be `>= 0` |
| `priority` | String(20) | `low`, `medium` (default), or `high` |
| `url` | String(500) | Optional product link |
| `notes` | Text | Optional freeform notes |
| `purchased` | Boolean | Defaults to `false` |
| `created_at` | DateTime (UTC) | Auto-populated |
| `updated_at` | DateTime (UTC) | Auto-updated on change |

---

## API Reference

### Health & Authentication

| Endpoint | Access | Success | Notes |
| --- | --- | --- | --- |
| `GET /health` | Public | `200` | Verifies database connectivity (`SELECT 1`) and active environment |
| `POST /auth/register` | Public | `201` | Creates a shopper account (`username`, `email`, `password` ≥ 6 chars) and starts a session (`400` invalid, `409` duplicate) |
| `POST /auth/login` | Public | `200` | Authenticates with `email` and `password`, setting a signed session cookie (`401` invalid credentials) |
| `POST /auth/logout` | Public | `204` | Clears the current session |
| `GET /auth/me` | Logged-in only | `200` | Returns the currently logged-in shopper (`401` if not logged in) |

### Wish List Items

| Endpoint | Access | Success | `400` Bad Request | `401` Unauthorized | `403` Forbidden | `404` Not Found |
| --- | --- | --- | --- | --- | --- | --- |
| `POST /wishlist-items` | Logged-in only | `201` – item created | Missing `title`, unknown fields, negative `price`, wrong types, or bad JSON | Not logged in / invalid session | N/A | N/A |
| `GET /wishlist-items` | Public | `200` – JSON array (`[]` if empty) | Invalid `priority`, `purchased`, `sort`, or non-positive `limit` | N/A | N/A | N/A |
| `GET /wishlist-items/{item_id}` | Public | `200` – requested item | Malformed `item_id` (not a positive integer) | N/A | N/A | Item does not exist |
| `PATCH /wishlist-items/{item_id}` | Logged-in owner | `200` – updated item | Malformed `item_id`, unknown/invalid fields, empty body, or bad JSON | Not logged in / invalid session | Authenticated user does not own item | Item does not exist |
| `DELETE /wishlist-items/{item_id}` | Logged-in owner | `204` – deleted (no body) | Malformed `item_id` | Not logged in / invalid session | Authenticated user does not own item | Item does not exist |

> **Check Order on `PATCH` and `DELETE`:**
> 1. Verify authentication (`401`)
> 2. Validate `item_id` format (`400`) and look up the item (`404`)
> 3. Verify ownership (`item.user_id == current_user.id`, returning `403` if not)
> 4. Validate and apply payload updates (`400` / `200` / `204`)

#### Query Parameters for `GET /wishlist-items`

- `priority`: `low` | `medium` | `high`
- `purchased`: `true` | `false`
- `sort`: `created_at` (default) | `-created_at` | `price` | `-price` | `title` | `-title` | `priority`
- `limit`: positive integer (e.g., `limit=10`)

---

## Example `curl` Walkthrough

```bash
# 1. Check service health & public empty list
curl http://127.0.0.1:5000/health
curl http://127.0.0.1:5000/wishlist-items

# 2. Register a shopper (stores session cookie in cookies.txt)
curl -c cookies.txt -X POST http://127.0.0.1:5000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"sean","email":"sean@example.com","password":"password123"}'

# 3. Create a wish list item (201)
curl -b cookies.txt -X POST http://127.0.0.1:5000/wishlist-items \
  -H "Content-Type: application/json" \
  -d '{"title":"Noise-Canceling Headphones","price":249.99,"priority":"high","notes":"Wait for holiday sale"}'

# 4. Browse & filter public items (200)
curl "http://127.0.0.1:5000/wishlist-items?priority=high&sort=-price"
curl http://127.0.0.1:5000/wishlist-items/1

# 5. Update price and mark purchased as owner (200)
curl -b cookies.txt -X PATCH http://127.0.0.1:5000/wishlist-items/1 \
  -H "Content-Type: application/json" \
  -d '{"price":199.99,"purchased":true}'

# 6. Delete item as owner (204)
curl -i -b cookies.txt -X DELETE http://127.0.0.1:5000/wishlist-items/1
```

---

## Database Migrations

```bash
# Inspect current revision and history
flask db current
flask db history

# After modifying models in app/models/
flask db migrate -m "describe schema change"
flask db upgrade
```

---

## Running Tests

Tests run against an isolated in-memory SQLite database via `TestingConfig`:

```bash
python -m pytest -v
```
