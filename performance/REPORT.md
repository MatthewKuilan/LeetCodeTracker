# Connection pool investigation

## Findings

The original synchronous database dependency allowed requests to reach the
SQLAlchemy pool from FastAPI's shared worker threads. Authentication and the
endpoint can run in separate worker invocations while sharing a session. Under
load, workers waiting for connections can occupy the worker pool while requests
already holding connections still need a worker to finish. This creates a
resource starvation cycle until a timeout or a worker becomes available.

The local diagnostic run at 140 simulated users recorded 411 client timeouts
in 830 requests. Pool instrumentation recorded 178 waits of at least 100 ms,
with a maximum near 30 seconds, and 96 connection holds of at least 250 ms,
also reaching about 30 seconds. A thread snapshot showed 40 worker threads
in pool checkout and authentication-related work. PostgreSQL showed sessions
idle in transaction during the stall. Together these observations support
worker and connection-pool contention as the cause of the observed stalls.
The snapshot does not establish the precise dependency chain for every
individual stalled request. Pool checkout timing also includes connection
creation time.

The fix in `backend/app/database.py` waits asynchronously for a per-process
slot before entering synchronous database work. The slot is released after
session cleanup, including on failure. `backend/app/main.py` creates the
limiter during application startup. The explicit pool size is 5 plus up to
10 overflow connections per process. Requests unable to obtain a slot within
30 seconds receive HTTP 503. The limiter does not cover work that bypasses
`get_db` or coordinate across processes.

## Before and after

The ordinary baseline and fixed runs used the same catalog, account, workload
seed, user levels and timing. Progress written by earlier runs persisted.
The diagnostic run was separate and included instrumentation overhead.
Each ordinary stage ran for 20 seconds with three repetitions. Each simulated
user waited 1–3 seconds between requests.

| Users | Baseline p95 range | Fixed p95 range | Fixed errors |
| ---: | ---: | ---: | ---: |
| 100 | 354–2051 ms | 424–699 ms | 0% |
| 130 | 453–709 ms | 974–2709 ms | 0% |
| 140 | 279–609 ms | 589–2826 ms | 0% |

The ordinary baseline had no errors in these nine stages. The separate
diagnostic baseline reproduced timeouts, while the ordinary fixed runs had
none. These results show that the fix bounded the observed failure mode in
the tested runs. They do not establish a consistent latency improvement.
The fixed version missed the 500 ms p95 target in seven of nine stages.
See `reports/baseline.json`, `reports/diagnostic.json` and
`reports/after.json` for individual results.

## Capacity and limitations

The local machine used an Intel Core i7-8565U with 4 cores and 8 logical
processors. Docker reported 8 CPUs and approximately 7.65 GiB of memory.
The tests used the production images and a local Docker proxy, one backend
process, PostgreSQL and a catalog of approximately 2,800 problems. One account
was shared across all simulated users. This is not representative of independent
accounts, real internet latency or a production database.

No intended production server was available for measurement. A defensible
production capacity estimate therefore remains unverified. Use the staging
procedure in `README.md` on the intended server or an equivalent instance.
Repeat longer runs with representative data and independent accounts before
setting a production limit. Track CPU, memory, connection counts and latency
and leave headroom for bursts.

The highest tested local level that passed all three 20-second stages was
20 simulated users. Its p95 ranged from 42 to 81 ms with no errors. At 25
users one of three stages exceeded 500 ms. At 50 and 75 users the results
also varied between passing and failing. The tests do not establish a hard
maximum, and local results should not be used as a production limit.

## Verification

The PostgreSQL-backed backend suite passed, including tests for asynchronous
waiting, slot release and timeout behavior. CI also checks metric calculations
and runs a small isolated load smoke check. The smoke check detects gross
regressions and does not certify production capacity. Local capacity results
are recorded in `reports/capacity-local.json` and `reports/capacity-low.json`.
