# portwait-cli

`portwait` waits for a TCP endpoint to accept connections. It uses capped exponential backoff and records each attempt in SQLite so a failed readiness check leaves an auditable trace.

## Quick start

```sh
python -m portwait 127.0.0.1:5432 --timeout 30 --interval 0.5
```

A successful wait exits 0 and prints a compact summary.

```text
ready 127.0.0.1:5432 after 3 attempts in 1.52s
```

## Flags

| Flag | Default | Description |
| --- | --- | --- |
| `target` | required | `host:port` endpoint to probe. |
| `--timeout` | `30` | Total seconds before the wait is abandoned. |
| `--interval` | `0.5` | Initial delay between failed probes, in seconds. |
| `--max-interval` | `4.0` | Upper bound for the backoff delay. |
| `--backoff` | `1.6` | Multiplier applied after each failed probe. |
| `--db` | `portwait.sqlite3` | SQLite file used for attempt records. |
| `--no-store` | off | Disable SQLite recording for this run. |
| `--json` | off | Emit the result as JSON instead of text. |

Exit codes: `0` ready, `1` timeout, `2` invalid arguments or runtime error.

## Backoff

Each failed probe sleeps for the current interval, then multiplies it by `--backoff` up to `--max-interval`. The timeout is checked against a monotonic deadline, so long DNS or socket delays cannot extend the run indefinitely.

Attempt rows contain target, attempt number, success flag, latency in milliseconds, error text, and an ISO timestamp. Query the default database with:

```sh
sqlite3 portwait.sqlite3 'select target, attempt, ok, latency_ms from attempts order by id desc limit 5;'
```

## JSON output

```json
{"target":"127.0.0.1:5432","ok":true,"attempts":3,"elapsed_s":1.52,"error":null}
```

## Tests

```sh
python -m unittest discover -s tests -v
```

The tests use fake clocks and probe callbacks; they do not open real sockets.

## Limitations

TCP only. The command treats any accepted connection as ready and closes it immediately. IPv6 literals must be bracketed, for example `[::1]:5432`.
