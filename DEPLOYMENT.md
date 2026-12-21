# Deployment

## Production

Set `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `JWT_SECRET_KEY` (at least 32 random bytes), and `FRONTEND_ORIGINS` in the deployment environment or `.env`. Set `FRONTEND_ORIGINS` to the public HTTPS origin used by browsers, with no trailing slash. Use a URL-safe database password in `POSTGRES_PASSWORD` because Compose interpolates it into `DATABASE_URL`.

Start the production stack with:

```sh
docker compose -f docker-compose.production.yaml up --build -d
```

The frontend container listens on `127.0.0.1:8080`; put a TLS reverse proxy in front of it. The proxy should forward the original `Host` and `Origin`. Configure the frontend Nginx `set_real_ip_from` and `real_ip_header` directives for the specific trusted proxy address range so its login rate limit uses the real client IP; never trust arbitrary forwarded headers. Add HSTS at the TLS-terminating proxy. The frontend Nginx server serves the built SPA, proxies `/api/` to FastAPI, and rate-limits login and signup requests. The backend and database are not published to the host.

Database migrations run once in the `migrate` service before FastAPI starts. The runtime backend image contains only application dependencies; the separate migration image adds Alembic. Back up the database before deploying schema migrations. The legacy catalog-wide solved flag is copied to every account that existed at migration time because the old value had no user owner; this only works while the old column still exists. Databases that already dropped it cannot recover those values from this migration. If the email migration reports case-insensitive duplicate accounts, resolve those records before retrying.

## Logs

The backend writes JSON events to standard error. Each request includes an `X-Request-ID` response header that matches the log entry. Request durations measure time until response headers are ready. The backend omits query strings, credentials, cookies, and note contents from these events.

Use `docker compose -f docker-compose.production.yaml logs -f backend frontend` to follow production logs. Configure retention and access controls in your hosting environment.

## Development

The default `docker-compose.yaml` is the development stack. It runs Vite with an `/api` proxy to FastAPI, enables Uvicorn reload, and runs Alembic before starting the backend. Use `.env.example` as the local environment template. For local Python workflows that run the seeder or migrations, install `backend/requirements-migrate.txt`; it includes the runtime packages and Alembic.
