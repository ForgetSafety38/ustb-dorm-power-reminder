"""Offline tests. All network responses and credentials are synthetic."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs

import monitor as m


class MonitorTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "state.json"
        self.out = Path(directory.name) / "output"
        self.now = datetime(2026, 1, 1, 12, 0, tzinfo=m.BEIJING)
        self.number = "0000000001"
        self.key = "SCT" + "MockOnly"
        self.enterContext(patch.dict(os.environ, {
            "USTB_AMMETER_NUMBER": self.number, "SERVERCHAN_SENDKEY": self.key,
            "GITHUB_OUTPUT": str(self.out),
        }))
        self.log = self.enterContext(redirect_stdout(io.StringIO()))
        # Never let a test contact either real service.
        self.opener = self.enterContext(patch("monitor.urllib.request.build_opener"))
        self.open = self.opener.return_value.open
        self.response = self.open.return_value.__enter__.return_value
        self.response.read.return_value = b'{"statusCode":"200","ServiceKey":"37.125"}'

    def invoke(self, mode="check"):
        m.run(mode, self.now, self.path)

    def test_private_query(self):
        del os.environ["SERVERCHAN_SENDKEY"]
        self.invoke("query-only")
        request = self.open.call_args.args[0]
        self.assertEqual(request.full_url, m.METER_URL)
        self.assertEqual(parse_qs(request.data.decode()), {"DBNum": [self.number]})
        self.assertIsInstance(self.opener.call_args.args[0], m.NoRedirect)
        self.assertNotIn("37.125", self.log.getvalue())
        self.assertNotIn(self.number, self.log.getvalue())
        self.assertFalse(self.path.exists())

    def test_verify_only_sends_reading_to_user(self):
        self.response.read.side_effect = [self.response.read.return_value, b'{"code":0}']
        self.invoke("verify")
        request = self.open.call_args.args[0]
        self.assertEqual(request.full_url, m.PUSH_BASE + self.key + ".send")
        self.assertIn("37.125", parse_qs(request.data.decode())["title"][0])
        self.assertNotIn(self.number, request.data.decode())
        for value in (self.key, self.number, "37.125"):
            self.assertNotIn(value, self.log.getvalue())
        self.assertFalse(self.path.exists())

    def test_test_message_does_not_query(self):
        del os.environ["USTB_AMMETER_NUMBER"]
        self.response.read.return_value = b'{"code":0}'
        self.invoke("test-wechat")
        self.open.assert_called_once()
        self.assertTrue(self.open.call_args.args[0].full_url.startswith("https://"))

    def test_threshold_deduplication_and_rearming(self):
        readings = map(Decimal, ["10", "9.99", "9", "10", "0", "0"])
        with patch.object(m, "query", side_effect=readings), patch.object(m, "notify") as push:
            for expected in (0, 1, 1, 1, 2, 2):
                self.invoke()
                self.assertEqual(push.call_count, expected)
        self.assertNotIn("9.99", self.log.getvalue())
        saved = self.path.read_text()
        self.assertEqual(set(json.loads(saved)), {"low_sent", "failures", "failure_sent", "day", "sent"})
        self.assertEqual(json.loads(saved)["sent"], 2)
        self.assertEqual(self.out.read_text().splitlines(), ["changed=true"] * 3)
        for value in (self.key, self.number, "9.99", "remaining_kwh", "room_id", "checked_at"):
            self.assertNotIn(value, saved)

    def test_failures_do_not_mean_zero_or_rearm_low(self):
        failure = m.ReminderError("offline")
        sequence = [1, failure, failure, failure, failure, 1, failure, failure, failure]
        with patch.object(m, "query", side_effect=sequence), patch.object(m, "notify") as push:
            for value, count in zip(sequence, (1, 1, 1, 2, 2, 2, 2, 2, 3)):
                if value is failure:
                    with self.assertRaises(m.ReminderError):
                        self.invoke()
                else:
                    self.invoke()
                self.assertEqual(push.call_count, count)
        self.assertTrue(m.State.load(self.path).low_sent)
        self.assertIn("失败", push.call_args.args[0])

    def test_rejected_push_is_retried(self):
        with patch.object(m, "query", return_value=Decimal("3.42")):
            self.response.read.return_value = b'{"code":1}'
            with self.assertRaises(m.ReminderError):
                self.invoke()
            self.assertFalse(m.State.load(self.path).low_sent)
            self.response.read.return_value = b'{"code":0}'
            self.invoke()
            self.assertTrue(m.State.load(self.path).low_sent)
            self.assertEqual(self.open.call_count, 2)

    def test_daily_limit_and_next_day(self):
        m.State(day=self.now.date().isoformat(), sent=4).save(self.path)
        with patch.object(m, "query", return_value=1), patch.object(m, "notify") as push:
            with self.assertRaises(m.ReminderError):
                self.invoke()
            push.assert_not_called()
            self.now += timedelta(days=1)
            self.invoke()
            self.assertEqual(m.State.load(self.path).sent, 1)
            push.assert_called_once()

    def test_query_hours(self):
        for hour, minute, expected in [(0, 19, False), (0, 20, True), (23, 19, True), (23, 20, False)]:
            self.now = self.now.replace(hour=hour, minute=minute)
            self.invoke()
            self.assertEqual(self.open.called, expected)
            self.open.reset_mock()

    def test_invalid_readings(self):
        for raw in (None, True, -1, "NaN", "Infinity", "abc", [], {}):
            self.response.read.return_value = json.dumps({"statusCode": "200", "ServiceKey": raw}).encode()
            with self.assertRaises(m.ReminderError):
                self.invoke("query-only")
        for data in (b"not json", b"[]", b'{"statusCode":"500","ServiceKey":0}', b" " * (m.MAX_BYTES + 1)):
            self.response.read.return_value = data
            with self.assertRaises(m.ReminderError):
                self.invoke("query-only")

    def test_transport_error_never_logs_credentials(self):
        self.open.side_effect = OSError(self.key + self.number)
        with patch("sys.argv", ["monitor.py", "test-wechat"]):
            self.assertEqual(m.main(), 1)
        for value in (self.number, self.key):
            self.assertNotIn(value, self.log.getvalue())

    def test_bad_configuration_stops_before_network(self):
        for value in ("", "x", "0", "4294967296", "1/2"):
            with patch.dict(os.environ, USTB_AMMETER_NUMBER=value), self.assertRaises(m.ReminderError):
                self.invoke()
        with patch.dict(os.environ, SERVERCHAN_SENDKEY=""), self.assertRaises(m.ReminderError):
            self.invoke()
        self.open.assert_not_called()

    def test_reset_replaces_invalid_state(self):
        self.path.write_text('{"low_sent":"yes"}')
        with self.assertRaises(m.ReminderError):
            self.invoke()
        self.invoke("reset-state")
        self.assertEqual(m.State.load(self.path), m.State())
        self.open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
