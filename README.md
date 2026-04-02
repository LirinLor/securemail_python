# SecureMail (Python)

Python-implementation of the SecureMail system — digital signature, file encryption, and email delivery.
This is a **modular monolith** that mirrors the functionality of the
[Java microservices version](../architecture_subject_spring/) while being idiomatic Python.

## Architecture

Single FastAPI application with 4 domain modules matching the Java microservices:

| Module     | Java equivalent       | Functionality                                      |
|------------|-----------------------|----------------------------------------------------|
| `auth`     | securemail-auth       | Registration, login, JWT, RBAC (ADMIN/USER/AUDITOR)|
| `document` | securemail-document   | Files, RSA keys, signing, encryption, audit        |
| `email`    | securemail-email      | SMTP send, IMAP receive, outbox pattern            |
| `sync`     | securemail-sync       | Scheduled sync, reports with aggregates            |

No separate API gateway — JWT validation is a FastAPI dependency.
No inter-service HTTP calls — modules call each other directly.

## Tech Stack

| Layer          | Technology                                          |
|----------------|-----------------------------------------------------|
| Web framework  | FastAPI (auto-generated OpenAPI/Swagger)             |
| ORM            | SQLAlchemy 2.0                                      |
| Migrations     | Alembic                                             |
| Validation     | Pydantic v2                                         |
| Auth           | PyJWT + passlib/bcrypt                              |
| Crypto         | `cryptography` (RSA-2048, AES-256/GCM, PBKDF2)     |
| Mail           | smtplib (SMTP) + imaplib (IMAP)                     |
| Scheduler      | APScheduler                                         |
| Database       | PostgreSQL 17 (4 schemas, same as Java)             |
| Server         | Uvicorn                                             |

## Quick Start

### 1. Start infrastructure

```bash
cp .env.example .env
docker-compose up -d
```

This starts PostgreSQL (port 5432) and GreenMail test mail server (SMTP:3025, IMAP:3143).

### 2. Install dependencies

```bash
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows
pip install -r requirements.txt
```

### 3. Run migrations

```bash
alembic upgrade head
```

### 4. Start the app

```bash
uvicorn app.main:app --reload --port 8000
```

### 5. Open Swagger UI

http://localhost:8000/docs

## API Endpoints

### Auth (`/api/auth/*`, `/api/admin/*`)

| Method | Path                        | Auth  | Description           |
|--------|-----------------------------|-------|-----------------------|
| POST   | /api/auth/register          | No    | Register user         |
| POST   | /api/auth/login             | No    | Login, get JWT        |
| GET    | /api/auth/me                | Yes   | Current user info     |
| GET    | /api/admin/users            | ADMIN | List all users        |
| PUT    | /api/admin/users/{id}/roles | ADMIN | Change user roles     |
| DELETE | /api/admin/users/{id}       | ADMIN | Deactivate user       |

### Documents & Keys (`/api/documents/*`, `/api/keys/*`)

| Method | Path                              | Auth | Description              |
|--------|-----------------------------------|------|--------------------------|
| POST   | /api/documents/upload             | Yes  | Upload document          |
| GET    | /api/documents                    | Yes  | List documents           |
| GET    | /api/documents/{id}/download      | Yes  | Download file            |
| POST   | /api/documents/{id}/sign          | Yes  | Sign (SHA256withRSA)     |
| POST   | /api/documents/{id}/encrypt       | Yes  | Encrypt (AES+RSA hybrid) |
| POST   | /api/documents/{id}/decrypt       | Yes  | Decrypt document         |
| POST   | /api/documents/{id}/verify        | Yes  | Verify signature         |
| POST   | /api/documents/{id}/send          | Yes  | Full workflow: sign+encrypt+email |
| POST   | /api/keys/generate                | Yes  | Generate RSA-2048 pair   |
| GET    | /api/keys/{userId}/public         | No   | Get public key           |

### Email (`/api/email/*`)

| Method | Path                  | Auth | Description       |
|--------|-----------------------|------|-------------------|
| GET    | /api/email/tasks      | Yes  | List email tasks  |
| GET    | /api/email/tasks/{id} | Yes  | Get task status   |
| GET    | /api/email/incoming   | Yes  | List received     |

### Sync & Reports (`/api/sync/*`, `/api/reports/*`)

| Method | Path                   | Auth         | Description            |
|--------|------------------------|--------------|------------------------|
| POST   | /api/sync/trigger      | Yes          | Manual sync            |
| POST   | /api/sync/period       | Yes          | Period sync            |
| GET    | /api/sync/history      | Yes          | Sync history           |
| GET    | /api/reports/emails    | ADMIN/AUDITOR| Email statistics       |
| GET    | /api/reports/operations| ADMIN/AUDITOR| Crypto ops stats       |
| GET    | /api/reports/summary   | ADMIN/AUDITOR| Combined report        |

## Typical Workflow

```bash
# 1. Register two users
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","email":"alice@test.com","password":"password123"}'

curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"username":"bob","email":"bob@test.com","password":"password123"}'

# 2. Login as Alice
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"password123"}' | jq -r .token)

# 3. Generate keys for Alice
curl -X POST http://localhost:8000/api/keys/generate \
  -H "Authorization: Bearer $TOKEN"

# 4. Upload a document
curl -X POST http://localhost:8000/api/documents/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@mydocument.pdf"

# 5. Sign → Encrypt → Send (full workflow)
curl -X POST "http://localhost:8000/api/documents/{doc_id}/send?recipient_id={bob_id}&recipient_email=bob@test.com" \
  -H "Authorization: Bearer $TOKEN"
```

## Testing

```bash
# Unit tests (crypto — no DB needed)
pytest tests/test_crypto.py -v

# Integration tests (need PostgreSQL running)
pytest tests/ -v
```

## Database

Same PostgreSQL layout as the Java version — 4 schemas:

| Schema            | Module   | Tables                              |
|-------------------|----------|-------------------------------------|
| `auth_schema`     | auth     | users, roles, user_roles            |
| `document_schema` | document | documents, user_keys, audit_log     |
| `email_schema`    | email    | email_tasks, incoming_emails        |
| `sync_schema`     | sync     | sync_log                            |

## Differences from Java Version

| Aspect                | Java                            | Python                         |
|-----------------------|---------------------------------|--------------------------------|
| Architecture          | 5 microservices + gateway       | Modular monolith (1 app)      |
| Framework             | Spring Boot 3.x                 | FastAPI                        |
| API spec              | OpenAPI YAML → code generation  | Code → auto-generated OpenAPI  |
| ORM                   | JPA/Hibernate + Liquibase       | SQLAlchemy + Alembic           |
| Serialization         | MapStruct + Jackson             | Pydantic v2                    |
| Inter-service calls   | WebClient (HTTP)                | Direct function calls          |
| API Gateway           | Spring Cloud Gateway (separate) | JWT middleware (built-in)      |
| Scheduler             | Spring @Scheduled               | APScheduler                    |
| Crypto library        | java.security (JCA/JCE)         | `cryptography`                 |
| Build tool            | Maven (multi-module)            | pip + pyproject.toml           |
| Module split          | api/impl/db per service         | Single package per domain      |
