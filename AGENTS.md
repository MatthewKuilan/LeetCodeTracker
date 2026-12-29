# LeetCode Tracker

## Architecture

- React, TypeScript, and Vite provide the browser UI.
- FastAPI serves the API. SQLAlchemy accesses PostgreSQL.
- Alembic manages schema migrations. Docker Compose runs the services.
- `main` is the production branch and `development` is the working branch.

## Navigation

Start with the files relevant to the task, then follow their imports, callers,
and tests as needed.

### Frontend

- `frontend/src/App.tsx` — routes and authentication gates
- `frontend/src/context/AuthContext.tsx` — session state and authenticated requests
- `frontend/src/api.ts` — HTTP client and response errors
- `frontend/src/pages/login/` — login and signup form
- `frontend/src/pages/problems/` — catalog, filters, pagination, and progress
- `frontend/src/components/` — topic bar, problem toolbar, and notes editor
- `frontend/src/types/problem.ts` — frontend problem types
- `frontend/tests/` — React regression tests

### Backend

- `backend/app/main.py` — FastAPI setup, middleware, and router registration
- `backend/app/routers/` — authentication, catalog, progress, and note endpoints
- `backend/app/schemas/` — Pydantic request and response schemas
- `backend/app/services/auth.py` — password hashing and JWT validation
- `backend/app/models.py` — SQLAlchemy models and relationships
- `backend/app/database.py` — engine, sessions, and database dependency
- `backend/app/config.py` — environment configuration
- `backend/app/observability.py` — structured logging
- `backend/migrations/versions/` — Alembic revisions
- `backend/tests/` — PostgreSQL integration and migration tests
- `backend/seed_problems.py` — imports catalog metadata from the local CSV

### Deployment

- `docker-compose.yaml` — development services
- `docker-compose.production.yaml` — production services and migration step
- `backend/Dockerfile` and `frontend/Dockerfile` — image build targets
- `frontend/nginx.conf` — production frontend and API proxy
- `.github/workflows/ci.yml` — automated checks
- `DEPLOYMENT.md` — deployment and database backup instructions

## Change conventions

- Preserve API contracts unless the task calls for a change. Check both
  frontend consumers and backend schemas when changing a response.
- Use an Alembic migration for database schema changes and test the migration.
- Keep user notes and progress scoped to the authenticated user.
- Keep test and development dependencies out of production runtime images.
- Add or update focused tests for changed behavior. Avoid editing generated
  build output, caches, and virtual environments.

## Verification

Run checks relevant to the change. The CI workflow contains the full checks.

- From `frontend/` — `npm test`, `npm run lint`, `npm run build`
- From `backend/` — `python -m pytest` and `ruff check .`
- From the repository root — `ruff format --check backend`

Backend tests require `TEST_DATABASE_URL` pointing to a disposable PostgreSQL
database whose name ends in `_test`. The tests run migrations on that database.
