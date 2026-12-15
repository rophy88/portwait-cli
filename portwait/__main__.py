'''Command line entry point for portwait.'''

from __future__ import annotations

import argparse
import json
import sys

from .store import AttemptStore
from .waiter import WaitConfig, parse_target, wait_for_port


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog='portwait', description='Wait for a TCP port with capped backoff.')
    parser.add_argument('target', help='host:port endpoint')
    parser.add_argument('--timeout', type=float, default=30.0)
    parser.add_argument('--interval', type=float, default=0.5)
    parser.add_argument('--max-interval', type=float, default=4.0)
    parser.add_argument('--backoff', type=float, default=1.6)
    parser.add_argument('--db', default='portwait.sqlite3')
    parser.add_argument('--no-store', action='store_true')
    parser.add_argument('--json', action='store_true')
    return parser


def validate(args) -> None:
    if args.timeout < 0:
        raise ValueError('--timeout must be >= 0')
    if args.interval <= 0:
        raise ValueError('--interval must be > 0')
    if args.max_interval < args.interval:
        raise ValueError('--max-interval must be >= --interval')
    if args.backoff < 1.0:
        raise ValueError('--backoff must be >= 1.0')


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        host, port = parse_target(args.target)
        validate(args)
    except ValueError as exc:
        parser.error(str(exc))
    store = None
    try:
        if not args.no_store:
            store = AttemptStore(args.db)
        result = wait_for_port(
            WaitConfig(host, port, args.timeout, args.interval, args.max_interval, args.backoff),
            store=store,
        )
    except OSError as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2
    finally:
        if store is not None:
            store.close()
    payload = {
        'target': result.target,
        'ok': result.ok,
        'attempts': result.attempts,
        'elapsed_s': round(result.elapsed_s, 2),
        'error': result.error,
    }
    if args.json:
        print(json.dumps(payload, separators=(',', ':')))
    elif result.ok:
        print(f'ready {result.target} after {result.attempts} attempts in {result.elapsed_s:.2f}s')
    else:
        print(f'timeout {result.target} after {result.attempts} attempts in {result.elapsed_s:.2f}s: {result.error}')
    return 0 if result.ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
