# Performance testing

The standard-library runner exercises the production images through the frontend
proxy. It uses a dedicated account, a seeded catalog, and a reproducible random
seed. Each simulated user pauses between requests. The workload is 70% catalog
browsing, 15% search, 10% note reads and 5% progress updates. It shares one
account across workers, so it does not model independent user accounts.

## Local run

Use a disposable database and a dedicated test account. The benchmark writes
progress unless `--read-only` is supplied. The Compose override binds the
frontend to localhost port 18080. Choose a different unused port in the
override if necessary. Never point the local setup at a database containing
real data.

In PowerShell, set temporary values in the current shell. The examples below
are for an isolated local stack only.

```powershell
$env:POSTGRES_DB = 'perf_app'
$env:POSTGRES_USER = 'perf_user'
$env:POSTGRES_PASSWORD = 'local-only-db-password'
$env:JWT_SECRET_KEY = 'local-only-benchmark-key-at-least-32-characters'
$env:FRONTEND_ORIGINS = 'http://127.0.0.1:18080'
$env:BENCH_EMAIL = 'benchmark@example.com'
$env:BENCH_PASSWORD = 'local-only-account-password'

docker compose -p leetcode-perf-work -f docker-compose.production.yaml -f performance/compose.benchmark.yaml up --build -d
```

Seed the catalog using the project's CSV. This command mounts the local files
only into a temporary migration container.

```powershell
$root = (Resolve-Path backend).Path
docker compose -p leetcode-perf-work -f docker-compose.production.yaml -f performance/compose.benchmark.yaml run --rm --no-deps -T -v "${root}:/app" migrate python seed_problems.py leetcode_problems.csv
python performance/load_test.py --create-account --users 25,50,75,100 --repeat 3 --duration 20 --continue-on-failure --output performance/reports/local.json
```

Omit `--create-account` on subsequent runs with the same database. The runner
returns a nonzero exit code when any stage misses its thresholds, even with
`--continue-on-failure`. The default targets are p95 at most 500 ms and an
error rate below 1%. A stage with no requests fails. The default maximum is
200 simulated users. Reported latency includes client and proxy time.

To remove only this disposable stack and its data after finishing

```powershell
docker compose -p leetcode-perf-work -f docker-compose.production.yaml -f performance/compose.benchmark.yaml down -v --rmi local
```

## Checks and interpretation

CI runs metric unit tests and a small isolated smoke workload against synthetic
catalog data. The smoke threshold is deliberately looser than the capacity
target because hosted runners have variable resources. For meaningful capacity
comparisons, run repeated stages on the same dedicated machine and record its
CPU, memory, database settings, image revision, network path and workload.
The JSON reports include per-stage latency, throughput and errors. A stage
failure is a signal to investigate, and a single passing run is insufficient
to establish capacity.

The optional diagnostics override adds SQLAlchemy pool timing and Python
thread dumps to the backend container. It uses a private SQLAlchemy method
and is intended only for temporary local diagnosis. Apply
`-f performance/compose.diagnostics.yaml` to the same Compose command.
Diagnostics add overhead and should be excluded from normal comparisons.

## Intended production server

No production server was benchmarked for the reports in this directory.
On an authorized, isolated staging instance matching the intended server,
seed representative data and create a dedicated account. Set the account
environment variables and run the same workload with
`--base-url https://your-staging-origin --allow-remote`. Use
`--read-only` if writes are not authorized. Obtain approval for the load
window and limits from the server owner before testing. Start low, monitor
server CPU, memory, database connections and latency, and stop if service
health deteriorates. The highest level that repeatedly meets the targets
provides a workload-specific estimate, subject to operational headroom.
