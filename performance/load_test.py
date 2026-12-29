"""Measure a bounded browsing workload against an isolated app instance."""

import argparse
import collections
import http.client
import json
import math
import os
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlencode, urlsplit


class Client:
    def __init__(self, url, origin, cookie="", timeout=5):
        self.url = url
        self.origin = origin
        self.cookie = cookie
        self.timeout = timeout
        self.connection = None

    def close(self):
        if self.connection:
            self.connection.close()
            self.connection = None

    def request(self, method, path, data=None):
        if self.connection is None:
            cls = (
                http.client.HTTPSConnection
                if self.url.scheme == "https"
                else http.client.HTTPConnection
            )
            self.connection = cls(
                self.url.hostname, self.url.port, timeout=self.timeout
            )
        headers = {"Origin": self.origin}
        if self.cookie:
            headers["Cookie"] = self.cookie
        body = None
        if data is not None:
            body = json.dumps(data)
            headers["Content-Type"] = "application/json"
        try:
            self.connection.request(method, path, body, headers)
            response = self.connection.getresponse()
            content = response.read()
            return response.status, content, response.headers
        except (OSError, http.client.HTTPException):
            self.close()
            raise


def percentile(values, fraction):
    return (
        round(values[max(0, math.ceil(len(values) * fraction) - 1)], 2)
        if values
        else None
    )


def meets_thresholds(request_count, p95, error_rate, max_p95, max_error_rate):
    return bool(request_count and p95 <= max_p95 and error_rate < max_error_rate)


def setup(args, url, origin):
    email = os.environ.get("BENCH_EMAIL")
    password = os.environ.get("BENCH_PASSWORD")
    if not email or not password:
        raise ValueError(
            "Set BENCH_EMAIL and BENCH_PASSWORD for a dedicated test account."
        )
    client = Client(url, origin)
    try:
        credentials = {"email": email, "password": password}
        if args.create_account:
            status, _, _ = client.request("POST", "/api/signup", credentials)
            if status != 201:
                raise ValueError(f"Test account creation returned HTTP {status}.")
        status, _, headers = client.request("POST", "/api/login", credentials)
        if status != 200:
            raise ValueError(f"Test account login returned HTTP {status}.")
        cookies = SimpleCookie()
        for header in headers.get_all("Set-Cookie", []):
            cookies.load(header)
        if "access_token" not in cookies:
            raise ValueError("Login did not return the expected cookie.")
        cookie = "access_token=" + cookies["access_token"].value
        client.cookie = cookie
        ids = []
        total = 0
        for page in (1, 2):
            status, body, _ = client.request(
                "GET", f"/api/problems?page={page}&page_size=100"
            )
            if status != 200:
                raise ValueError(f"Catalog setup returned HTTP {status}.")
            catalog_page = json.loads(body)
            total = catalog_page["total"]
            ids.extend(item["id"] for item in catalog_page["items"])
        if not ids:
            raise ValueError("Seed the isolated catalog before running the benchmark.")
        return cookie, ids, min(100, max(1, math.ceil(total / 15)))
    finally:
        client.close()


def run_stage(args, url, origin, cookie, ids, max_page, users, repeat):
    start = threading.Event()
    deadline = [0.0]

    def worker(index):
        rng = random.Random(args.seed + index)
        client = Client(url, origin, cookie, args.timeout)
        times = []
        errors = collections.Counter()
        start.wait()
        # Spread arrivals over a short interval to reduce startup bursts.
        time.sleep(min(rng.uniform(0, args.ramp), args.duration))
        while time.monotonic() < deadline[0]:
            choice = rng.random()
            data = None
            if choice < 0.70:
                method, path = (
                    "GET",
                    f"/api/problems?page={rng.randint(1, max_page)}&page_size=15",
                )
            elif choice < 0.85:
                method, path = (
                    "GET",
                    "/api/problems?" + urlencode({"q": "Sum", "page_size": 15}),
                )
            elif choice < 0.95 or args.read_only:
                method, path = "GET", f"/api/problems/{rng.choice(ids)}/notes"
            else:
                # Each worker uses a separate problem when the catalog is large enough.
                method, path = "PUT", f"/api/problems/{ids[index % len(ids)]}/progress"
                data = {"is_solved": bool(rng.getrandbits(1))}
            before = time.perf_counter()
            try:
                status, _, _ = client.request(method, path, data)
                if status != 200:
                    errors[f"http_{status}"] += 1
            except (OSError, http.client.HTTPException) as exc:
                errors[type(exc).__name__] += 1
            times.append((time.perf_counter() - before) * 1000)
            pause = rng.uniform(args.think_min, args.think_max)
            time.sleep(min(pause, max(0, deadline[0] - time.monotonic())))
        client.close()
        return times, errors

    with ThreadPoolExecutor(max_workers=users) as pool:
        futures = [pool.submit(worker, i) for i in range(users)]
        began = time.monotonic()
        deadline[0] = began + args.duration
        start.set()
        results = [future.result() for future in futures]
        elapsed = time.monotonic() - began
    times = sorted(value for values, _ in results for value in values)
    errors = collections.Counter()
    for _, counts in results:
        errors.update(counts)
    error_rate = sum(errors.values()) / len(times) if times else 1.0
    p95 = percentile(times, 0.95)
    return {
        "users": users,
        "repeat": repeat,
        "seconds": round(elapsed, 2),
        "requests": len(times),
        "requests_per_second": round(len(times) / elapsed, 2),
        "p50_ms": percentile(times, 0.50),
        "p95_ms": p95,
        "p99_ms": percentile(times, 0.99),
        "errors": dict(errors),
        "error_rate": round(error_rate, 4),
        "passed": meets_thresholds(
            len(times), p95, error_rate, args.p95_ms, args.max_error_rate
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:18080")
    parser.add_argument(
        "--origin", help="Browser origin if different from the base URL"
    )
    parser.add_argument("--allow-remote", action="store_true")
    parser.add_argument("--create-account", action="store_true")
    parser.add_argument(
        "--read-only",
        action="store_true",
        help="Replace progress writes with note reads",
    )
    parser.add_argument("--users", default="10,25,50,100,120,140")
    parser.add_argument("--duration", type=float, default=20)
    parser.add_argument("--ramp", type=float, default=2)
    parser.add_argument("--think-min", type=float, default=1)
    parser.add_argument("--think-max", type=float, default=3)
    parser.add_argument("--timeout", type=float, default=5)
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--p95-ms", type=float, default=500)
    parser.add_argument("--max-error-rate", type=float, default=0.01)
    parser.add_argument("--continue-on-failure", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    url = urlsplit(args.base_url)
    local = url.hostname in {"127.0.0.1", "localhost", "::1"}
    if (
        url.scheme not in {"http", "https"}
        or not url.hostname
        or url.path not in {"", "/"}
    ):
        parser.error("base URL must be an HTTP(S) origin without a path")
    if not local and (not args.allow_remote or args.create_account):
        parser.error(
            "remote targets require --allow-remote and an existing test account"
        )
    try:
        levels = [int(value) for value in args.users.split(",")]
    except ValueError:
        parser.error("--users must contain comma-separated integers")
    if not levels or min(levels) < 1 or max(levels) > 200:
        parser.error("user levels must be between 1 and 200")
    if (
        args.duration <= 0
        or args.ramp < 0
        or args.think_min < 0
        or args.think_max < args.think_min
        or args.timeout <= 0
        or args.repeat < 1
        or args.p95_ms <= 0
        or not 0 < args.max_error_rate <= 1
    ):
        parser.error("invalid timing, repetition, or threshold values")
    origin = args.origin or f"{url.scheme}://{url.netloc}"
    cookie, ids, max_page = setup(args, url, origin)
    report = {
        "workload": {
            "users": levels,
            "duration": args.duration,
            "ramp": args.ramp,
            "think_min": args.think_min,
            "think_max": args.think_max,
            "timeout": args.timeout,
            "repeat": args.repeat,
            "seed": args.seed,
            "p95_ms": args.p95_ms,
            "max_error_rate": args.max_error_rate,
            "read_only": args.read_only,
            "catalog_sample_size": len(ids),
            "browse_page_limit": max_page,
        },
        "stages": [],
    }
    failed = False
    for users in levels:
        for repeat in range(1, args.repeat + 1):
            result = run_stage(args, url, origin, cookie, ids, max_page, users, repeat)
            report["stages"].append(result)
            print(json.dumps(result), flush=True)
            failed |= not result["passed"]
        if failed and not args.continue_on_failure:
            break
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
