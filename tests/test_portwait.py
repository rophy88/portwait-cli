import unittest

from portwait.__main__ import build_parser
from portwait.store import AttemptStore
from portwait.waiter import WaitConfig, parse_target, wait_for_port


class FakeClock:
    def __init__(self):
        self.value = 0.0
        self.sleeps = []

    def monotonic(self):
        return self.value

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.value += seconds


class ParseTargetTests(unittest.TestCase):
    def test_ipv4(self):
        self.assertEqual(parse_target('127.0.0.1:5432'), ('127.0.0.1', 5432))

    def test_bracketed_ipv6(self):
        self.assertEqual(parse_target('[::1]:6379'), ('::1', 6379))

    def test_rejects_missing_port(self):
        with self.assertRaises(ValueError):
            parse_target('localhost')

    def test_rejects_bad_range(self):
        with self.assertRaises(ValueError):
            parse_target('localhost:70000')


class WaiterTests(unittest.TestCase):
    def test_success_on_first_probe(self):
        clock = FakeClock()
        result = wait_for_port(
            WaitConfig('db', 5432, timeout=5, interval=0.5),
            probe_fn=lambda host, port: (True, 4.0, None),
            clock=clock.monotonic,
            sleep=clock.sleep,
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(result.target, 'db:5432')

    def test_timeout_uses_capped_delays(self):
        clock = FakeClock()
        result = wait_for_port(
            WaitConfig('db', 5432, timeout=1.0, interval=0.5, max_interval=1.2, backoff=2.0),
            probe_fn=lambda host, port: (False, 1.0, 'refused'),
            clock=clock.monotonic,
            sleep=clock.sleep,
        )
        self.assertFalse(result.ok)
        self.assertEqual(result.attempts, 3)
        self.assertEqual(clock.sleeps, [0.5, 0.5])
        self.assertEqual(result.error, 'refused')


class StoreTests(unittest.TestCase):
    def test_records_and_reads_attempts(self):
        with AttemptStore(':memory:') as store:
            store.record('db:5432', 1, False, 2.5, 'refused')
            store.record('db:5432', 2, True, 1.5, None)
            rows = store.recent(1)
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]['ok'])
        self.assertEqual(rows[0]['attempt'], 2)


class CliTests(unittest.TestCase):
    def test_parser_defaults(self):
        args = build_parser().parse_args(['db:5432'])
        self.assertEqual(args.timeout, 30.0)
        self.assertEqual(args.interval, 0.5)
        self.assertFalse(args.json)

    def test_json_flag_is_boolean(self):
        args = build_parser().parse_args(['db:5432', '--json'])
        self.assertTrue(args.json)
