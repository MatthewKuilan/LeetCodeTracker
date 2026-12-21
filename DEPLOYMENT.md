# Deployment

## Production

Set `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `JWT_SECRET_KEY` (at least 32 random bytes), and `FRONTEND_ORIGINS` in the deployment environment or `.env`. Set `FRONTEND_ORIGINS` to the public HTTPS origin used by browsers, with no trailing slash. Use a URL-safe database password in `POSTGRES_PASSWORD` because Compose interpolates it into `DATABASE_URL`.

Start the production stack with:

```sh
docker compose -f docker-compose.production.yaml up --build -d
```

The frontend container listens on `127.0.0.1:8080`; put a TLS reverse proxy in front of it. The proxy should forward the original `Host` and `Origin` and overwrite `X-Forwarded-For` with the client address. Set `TRUSTED_PROXY_CIDR` to the specific address or CIDR that Nginx sees for this trusted proxy, often the Docker bridge gateway. The default trusts only loopback. Inspect the network and access logs to identify the address before setting it. Never trust arbitrary forwarded headers. Add HSTS at the TLS-terminating proxy. The frontend Nginx server serves the built SPA, proxies `/api/` to FastAPI, and rate-limits login and signup requests. The backend and database are not published to the host.

Database migrations run once in the `migrate` service before FastAPI starts. The runtime backend image contains only application dependencies; the separate migration image adds Alembic. Back up the database before deploying schema migrations. The legacy catalog-wide solved flag is copied to every account that existed at migration time because the old value had no user owner; this only works while the old column still exists. Databases that already dropped it cannot recover those values from this migration. If the email migration reports case-insensitive duplicate accounts, resolve those records before retrying.

## Logs

The backend writes JSON events to standard error. Each request includes an `X-Request-ID` response header that matches the log entry. Request durations measure time until response headers are ready. The backend omits query strings, credentials, cookies, and note contents from these events.

Use `docker compose -f docker-compose.production.yaml logs -f backend frontend` to follow production logs. Configure retention and access controls in your hosting environment.

## Development

The default `docker-compose.yaml` is the development stack. It runs Vite with an `/api` proxy to FastAPI, enables Uvicorn reload, and runs Alembic before starting the backend. Use `.env.example` as the local environment template. For local Python workflows that run the seeder or migrations, install `backend/requirements-migrate.txt`; it includes the runtime packages and Alembic.

## Checks

Install `backend/requirements-test.txt` and set `TEST_DATABASE_URL` to a disposable PostgreSQL database whose name ends in `_test`. Run `python -m pytest` and `ruff check .` from `backend`. The tests run migrations and use transactions to isolate application data. From `frontend`, run `npm ci`, `npm test`, `npm run lint`, and `npm run build`.

## Backups and restoration

Create a compressed PostgreSQL backup from the repository directory and store a copy outside the server with restricted access.

```sh
docker compose -f docker-compose.production.yaml exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > backup.dump
```

Verify restoration in a new database before relying on a backup. The following commands create a separate database and leave the live database untouched.

```sh
docker compose -f docker-compose.production.yaml exec -T db sh -c 'createdb -U "$POSTGRES_USER" restored_check'
docker compose -f docker-compose.production.yaml exec -T db sh -c 'pg_restore --exit-on-error -U "$POSTGRES_USER" -d restored_check' < backup.dump
docker compose -f docker-compose.production.yaml exec -T db sh -c 'psql -U "$POSTGRES_USER" -d restored_check -c "SELECT count(*) FROM problems"'
```

Check the restored data and application behavior before planning any cutover. Database backups contain private user data. Apply your retention policy and remove the temporary verification database when it is no longer needed.
