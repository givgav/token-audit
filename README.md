# Token Audit

A dependency-free Python CLI for answering a basic question about an AI coding session: how much input was sent, and how much was served from cache? It reads one Codex rollout JSONL file locally and emits only numeric summary fields. It does not discover logs, write logs, or make network requests.

## Try it with synthetic data

Requires Python 3.10 or later. No installation or account is required.

    python3 token_audit.py examples/synthetic.jsonl
    python3 -m unittest discover -s tests -v

To use a file you already have permission to read, pass its path explicitly:

    python3 token_audit.py /path/to/one-session.jsonl

Use `-` to read from standard input. **Do not upload real session logs when reporting a bug:** they may contain prompts, code, paths, or credentials. Create a synthetic example instead.

## See changes across a session

    python3 token_audit.py --series examples/synthetic.jsonl

The optional `snapshot_intervals` array contains only numeric increases between
consecutive, distinct snapshots. The first snapshot is a baseline, repeated
snapshots are omitted, and output-only changes still appear. The array does
not include timestamps, paths, prompts, or per-request measurements. Its
order matches the input file; gaps between observations are unknown.

## What the numbers mean

- Totals come from the last reported cumulative snapshot, not from adding every snapshot.
- The cache percentage uses cached input divided by all input, not input plus output.
- Duplicate counter snapshots are counted as observations but not as changes.
- A jump can cover multiple calls. It does not establish request count, per-request context, or billing cost.
- Decreasing counters cause an error rather than silently mixing sessions or counting a reset twice.
- This starter supports the cumulative `event_msg` / `token_count` shape in [Codex's rollout tests](https://github.com/openai/codex/blob/main/codex-rs/app-server/tests/common/rollout.rs). Only the bundled synthetic data was used for testing; other formats and versions may differ.

## Useful contributions

Try the tool on a compatible version locally and report the version and whether the summary matches its displayed usage. For bugs, include only synthetic counters. Good additions include fixtures for documented format variants, alternative adapters with independently verified schemas, and accessibility improvements to the CLI output.

Released under the [MIT License](LICENSE).
