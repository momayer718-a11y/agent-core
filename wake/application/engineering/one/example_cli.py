"""Standalone example: python -B example_cli.py append demo.sqlite 0 work.1 '{"n":1}'."""

import argparse
import json
import sqlite3
import sys

import journal


def _unique(pairs: list[tuple[str, object]]) -> dict:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def main(argv: list[str] | None = None) -> int:
    """Print one JSON value, or a short diagnostic and a nonzero exit code."""
    parser = argparse.ArgumentParser(description="Read or append a local journal")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("read").add_argument("path")
    add = commands.add_parser("append")
    add.add_argument("path")
    add.add_argument("expected", type=int)
    add.add_argument("key")
    add.add_argument("event", help="nonempty JSON object")
    args = parser.parse_args(argv)
    try:
        if args.action == "read":
            result = journal.read(args.path)
        else:
            event = json.loads(args.event, object_pairs_hook=_unique)
            result = journal.append(args.path, args.expected, args.key, event)
        print(json.dumps(result, sort_keys=True, allow_nan=False))
        return 0
    except journal.Conflict:
        code, error = 3, "journal conflict"
    except journal.CorruptJournal:
        code, error = 4, "incompatible or damaged journal"
    except (ValueError, RecursionError, OverflowError):
        code, error = 2, "invalid request"
    except (OSError, sqlite3.Error):
        code, error = 5, "storage or I/O error"
    print(error, file=sys.stderr)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
