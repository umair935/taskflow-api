# TaskFlow API

A REST API for team task management: accounts with JWT authentication, projects with members, and tasks with assignees, priorities, due dates, filtering and search. Built with FastAPI, SQLAlchemy 2 and PostgreSQL.

[![CI](https://github.com/umair935/taskflow-api/actions/workflows/ci.yml/badge.svg)](https://github.com/umair935/taskflow-api/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=flat&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?style=flat&logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat&logo=docker&logoColor=white)

<p align="center"><img src="docs/images/poster.jpg" alt="TaskFlow API overview" width="460"></p>

## Screenshots

<p>
  <img src="docs/images/01-a-rest-api-for-team-tasks.jpg" alt="A REST API for team tasks" width="49%">
</p>

## Quick start

```bash
git clone https://github.com/umair935/taskflow-api
cd taskflow-api
echo "JWT_SECRET=$(openssl rand -hex 32)" > .env
docker compose up -d --build
```

Interactive docs are at http://localhost:8000/docs. The first account you register becomes the admin.

## Endpoints

| Method | Path | Who | What |
|---|---|---|---|
| `POST` | `/auth/register` | anyone | Create an account |
| `POST` | `/auth/login` | anyone | Exchange email and password for a JWT (OAuth2 password form) |
| `GET` | `/auth/me` | signed in | Current user |
| `GET` | `/users` | admin | All users, paginated |
| `POST` / `GET` | `/projects` | signed in | Create a project / list projects you own or belong to |
| `GET` / `PATCH` / `DELETE` | `/projects/{id}` | member / owner / owner | Read, rename, delete |
| `GET` / `POST` | `/projects/{id}/members` | member / owner | List members, add one by email |
| `DELETE` | `/projects/{id}/members/{user_id}` | owner, or the member themselves | Remove or leave |
| `POST` / `GET` | `/projects/{id}/tasks` | member | Create a task / list with filters |
| `GET` / `PATCH` / `DELETE` | `/projects/{id}/tasks/{task_id}` | member | Read, update, delete |
| `GET` | `/health` | anyone | Checks the database connection |

Task list filters: `status`, `priority`, `assignee_id`, `due_before`, `q` (search in title and description), `sort` (`created_at`, `due_date`, `priority`, prefix `-` for descending), `limit` and `offset`.

```bash
TOKEN=$(curl -s -X POST localhost:8000/auth/login -d 'username=you@example.com&password=...' | jq -r .access_token)
curl -s localhost:8000/projects/1/tasks?status=todo&sort=due_date -H "Authorization: Bearer $TOKEN"
```

## Design notes

- **Authorization:** a project is visible to its owner, its members and admins. Anyone else gets `404`, not `403`, so project ids cannot be probed. Only the owner renames, deletes or manages members; any member can work on tasks. Assignees must belong to the project.
- **Passwords** are hashed with scrypt from the Python standard library. Logins for unknown emails still run a hash so response time does not reveal which emails exist.
- **Tokens** are HS256 JWTs with an expiry. In production the app refuses to start without a `JWT_SECRET` of at least 32 characters.
- **Schema changes** go through Alembic. CI applies the migrations to PostgreSQL, runs `alembic check` to prove they match the models, and rolls them back.
- The container runs as a non-root user and applies migrations on start.

## Project structure

```
app/
  main.py          FastAPI app, CORS, health check
  config.py        settings from environment variables
  db.py            engine and session
  models.py        SQLAlchemy models
  schemas.py       Pydantic request and response models
  security.py      password hashing and JWTs
  deps.py          current user, admin check, project access
  routers/         auth, users, projects, tasks
migrations/        Alembic
tests/             pytest suite
```

## Configuration

| Variable | Default | |
|---|---|---|
| `DATABASE_URL` | `postgresql+psycopg://taskflow:taskflow@localhost:5432/taskflow` | SQLAlchemy URL |
| `JWT_SECRET` | random per process in development | Required in production, 32+ characters |
| `JWT_EXPIRE_MINUTES` | `60` | Token lifetime |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated |
| `ENVIRONMENT` | `development` | `production` in the Docker image |

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest            # runs on in-memory SQLite
ruff check .
```

CI runs ruff, the test suite on SQLite and again on PostgreSQL 17, the migration check, and a smoke test against the Docker Compose stack.

## License

MIT
