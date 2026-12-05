"""Summarize cumulative Codex token snapshots without exposing log content."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys


class AuditError(ValueError):
    """The input cannot be safely summarized."""


@dataclass(frozen=True)
class Counters:
    input: int
    cached: int
    output: int

    @classmethod
    def parse(cls, data):
        if not isinstance(data, dict):
            raise AuditError("expected token counters")
        fields = ("input_tokens", "cached_input_tokens", "output_tokens")
        values = [data.get(key) for key in fields]
        for key, value in zip(fields, values):
            if type(value) is not int or value < 0:
                raise AuditError(f"{key} must be a nonnegative integer")
        if values[1] > values[0]:
            raise AuditError("cached input exceeds total input")
        return cls(*values)

    def buckets(self):
        return self.cached, self.input - self.cached, self.output


def usage_events(lines):
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except (ValueError, RecursionError):
            raise AuditError(f"line {line_number}: invalid JSON") from None
        if not isinstance(row, dict):
            raise AuditError(f"line {line_number}: expected a JSON object")
        payload = row.get("payload")
        if row.get("type") != "event_msg" or not isinstance(payload, dict):
            continue
        if payload.get("type") != "token_count" or payload.get("info") is None:
            continue
        info = payload["info"]
        try:
            yield line_number, Counters.parse(
                info.get("total_token_usage") if isinstance(info, dict) else None
            )
        except AuditError as exc:
            raise AuditError(f"line {line_number}: {exc}") from None


def audit(lines, *, include_series=False):
    previous = None
    samples = changes = 0
    peak_growth = None
    series = [] if include_series else None
    for line_number, current in usage_events(lines):
        samples += 1
        if previous is not None:
            if any(new < old for new, old in zip(current.buckets(), previous.buckets())):
                raise AuditError(
                    f"line {line_number}: cumulative counters decreased; "
                    "use one unchanged session log at a time"
                )
            if current != previous:
                changes += 1
                growth = current.input - previous.input
                peak_growth = growth if peak_growth is None else max(peak_growth, growth)
                if series is not None:
                    cached, uncached, output = (
                        new - old for new, old in zip(current.buckets(), previous.buckets())
                    )
                    series.append({
                        "input_token_increase": growth,
                        "cached_input_token_increase": cached,
                        "uncached_input_token_increase": uncached,
                        "output_token_increase": output,
                    })
        previous = current
    if previous is None:
        raise AuditError("no cumulative token snapshots found")
    report = {
        "input_tokens": previous.input,
        "cached_input_tokens": previous.cached,
        "uncached_input_tokens": previous.input - previous.cached,
        "output_tokens": previous.output,
        "cached_input_percent": (
            round(100 * previous.cached / previous.input, 2) if previous.input else None
        ),
        "snapshots_seen": samples,
        "changes_between_snapshots": changes,
        "largest_input_increase_between_snapshots": peak_growth,
    }
    if series is not None:
        report["snapshot_intervals"] = series
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", help="one Codex rollout JSONL file, or - for stdin")
    parser.add_argument("--series", action="store_true",
                        help="include numeric changes between distinct snapshots")
    args = parser.parse_args()
    try:
        if args.log == "-":
            report = audit(sys.stdin, include_series=args.series)
        else:
            with Path(args.log).open(encoding="utf-8") as lines:
                report = audit(lines, include_series=args.series)
    except AuditError as exc:
        parser.exit(2, f"token-audit: {exc}\n")
    except (OSError, UnicodeError):
        parser.exit(2, "token-audit: could not read UTF-8 input\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
