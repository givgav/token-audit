import json
from pathlib import Path
import subprocess
import sys
import unittest

from token_audit import audit, AuditError

ROOT = Path(__file__).resolve().parents[1]


def event(inputs, cached, outputs):
    return json.dumps({"type": "event_msg", "payload": {"type": "token_count",
                       "info": {"total_token_usage": {"input_tokens": inputs,
                       "cached_input_tokens": cached, "output_tokens": outputs}}}})


class AuditTests(unittest.TestCase):
    def test_synthetic_fixture(self):
        with (ROOT / "examples" / "synthetic.jsonl").open(encoding="utf-8") as data:
            self.assertEqual(audit(data), {
                "input_tokens": 310, "cached_input_tokens": 280,
                "uncached_input_tokens": 30, "output_tokens": 28,
                "cached_input_percent": 90.32, "snapshots_seen": 3,
                "changes_between_snapshots": 1,
                "largest_input_increase_between_snapshots": 210,
            })

    def test_one_snapshot_is_not_one_call(self):
        self.assertIsNone(audit([event(50, 20, 2)])["largest_input_increase_between_snapshots"])

    def test_zero_input(self):
        self.assertIsNone(audit([event(0, 0, 0)])["cached_input_percent"])

    def test_invalid_cached_tokens(self):
        with self.assertRaisesRegex(AuditError, "exceeds"):
            audit([event(5, 6, 0)])

    def test_boolean_is_not_a_counter(self):
        with self.assertRaisesRegex(AuditError, "nonnegative integer"):
            audit([event(True, 0, 0)])

    def test_decreased_counters_do_not_silently_double_count(self):
        with self.assertRaisesRegex(AuditError, "decreased"):
            audit([event(10, 5, 0), event(11, 7, 0)])

    def test_missing_snapshots(self):
        with self.assertRaisesRegex(AuditError, "no cumulative"):
            audit([json.dumps({"type": "other", "payload": "private text"})])

    def test_bad_line_does_not_echo_private_data(self):
        with self.assertRaisesRegex(AuditError, "^line 2: invalid JSON$"):
            audit(["{}", "private content not JSON"])

    def test_cli_stdin(self):
        result = subprocess.run([sys.executable, str(ROOT / "token_audit.py"), "-"],
                                input=event(25, 20, 1), capture_output=True,
                                text=True, check=True)
        self.assertEqual(json.loads(result.stdout)["cached_input_percent"], 80.0)


if __name__ == "__main__":
    unittest.main()
