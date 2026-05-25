"""Lightweight step timers for receipt pipeline debugging (logs only)."""

from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Iterator


@contextmanager
def step(label: str) -> Iterator[None]:
    t0 = time.perf_counter()
    print(f"[timing] {label} ...", flush=True)
    try:
        yield
    finally:
        print(f"[timing] {label} done in {time.perf_counter() - t0:.2f}s", flush=True)
