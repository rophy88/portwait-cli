'''Capped-backoff TCP readiness checks.'''

from __future__ import annotations

import socket
import time
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class WaitConfig:
    host: str
    port: int
    timeout: float = 30.0
    interval: float = 0.5
    max_interval: float = 4.0
    backoff: float = 1.6


@dataclass
class WaitResult:
    target: str
    ok: bool
    attempts: int
    elapsed_s: float
    error: Optional[str] = None
    delays: list[float] = field(default_factory=list)


def parse_target(value: str) -> tuple[str, int]:
    raw = value.strip()
    if not raw or ':' not in raw:
        raise ValueError('target must be host:port')
    host, port_text = raw.rsplit(':', 1)
    if host.startswith('[') and host.endswith(']'):
        host = host[1:-1]
    if not host:
        raise ValueError('host is required')
    try:
        port = int(port_text)
    except ValueError as exc:
        raise ValueError('port must be an integer') from exc
    if not 1 <= port <= 65535:
        raise ValueError('port must be between 1 and 65535')
    return host, port


def probe(host: str, port: int, connect_timeout: float = 1.0) -> tuple[bool, float, Optional[str]]:
    started = time.monotonic()
    try:
        with socket.create_connection((host, port), timeout=connect_timeout):
            return True, (time.monotonic() - started) * 1000.0, None
    except OSError as exc:
        return False, (time.monotonic() - started) * 1000.0, str(exc)


def wait_for_port(config, store=None, probe_fn=probe, clock=time.monotonic, sleep=time.sleep):
    target = f'{config.host}:{config.port}'
    started = clock()
    deadline = started + max(0.0, config.timeout)
    interval = max(0.01, config.interval)
    max_interval = max(interval, config.max_interval)
    attempts = 0
    delays = []
    last_error = None
    while True:
        attempts += 1
        ok, latency_ms, error = probe_fn(config.host, config.port)
        if store is not None:
            store.record(target, attempts, ok, latency_ms, error)
        if ok:
            return WaitResult(target, True, attempts, max(0.0, clock() - started), None, delays)
        last_error = error or 'connection refused'
        now = clock()
        if now >= deadline:
            return WaitResult(target, False, attempts, max(0.0, now - started), last_error, delays)
        wait_for = min(interval, max(0.0, deadline - now))
        if wait_for <= 0:
            return WaitResult(target, False, attempts, max(0.0, now - started), last_error, delays)
        delays.append(wait_for)
        sleep(wait_for)
        interval = min(max_interval, interval * max(1.0, config.backoff))
