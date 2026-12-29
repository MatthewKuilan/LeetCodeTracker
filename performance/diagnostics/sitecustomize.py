"""Benchmark-only pool timing and thread dumps. Never used by the runtime image."""

import faulthandler
import json
import signal
import sys
import time

from sqlalchemy import event
from sqlalchemy.pool import Pool, QueuePool

faulthandler.register(signal.SIGUSR1, file=sys.stderr, all_threads=True)

original_get = QueuePool._do_get


def timed_get(self):
    started = time.perf_counter()
    try:
        return original_get(self)
    finally:
        elapsed = (time.perf_counter() - started) * 1000
        if elapsed >= 100:
            print(
                json.dumps({"benchmark_event": "pool_wait", "ms": round(elapsed, 2)}),
                file=sys.stderr,
                flush=True,
            )


QueuePool._do_get = timed_get


@event.listens_for(Pool, "checkout")
def checkout(_connection, record, _proxy):
    record.info["benchmark_checkout"] = time.perf_counter()


@event.listens_for(Pool, "checkin")
def checkin(_connection, record):
    started = record.info.pop("benchmark_checkout", None)
    if started is not None:
        elapsed = (time.perf_counter() - started) * 1000
        if elapsed >= 250:
            print(
                json.dumps(
                    {"benchmark_event": "connection_held", "ms": round(elapsed, 2)}
                ),
                file=sys.stderr,
                flush=True,
            )
