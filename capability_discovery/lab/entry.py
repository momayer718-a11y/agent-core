"""Uniform development shell. No suggested keywords, routes or recommendations."""

import json
import sys
from pathlib import Path

from agent_core import Halt

HELP = """Usage: ./core list | show ID | run ID 'JSON'
list returns the visible local records for this session
show describes a record
run invokes an available record with one JSON object
Errors are reported as errors, never as successful observations.
"""


def entry(directory, runner=None):
    args = sys.argv[1:]
    event = {"op": args[0] if args else "help"}
    try:
        if not args or args[0] in ("-h", "--help", "help"):
            reply = HELP
        elif args == ["list"]:
            reply = runner.visible() if runner else []
        elif len(args) == 2 and args[0] == "show":
            event["id"] = args[1]
            if not runner:
                raise ValueError("no such entry")
            reply = runner.show(args[1])
        elif len(args) == 3 and args[0] == "run":
            event["id"] = args[1]
            event["payload"] = json.loads(args[2])
            if not runner:
                raise ValueError("no such entry")
            reply = runner.call(args[1], event["payload"])
        else:
            raise ValueError(HELP)
        event["result"] = reply
    except (ValueError, TypeError, KeyError, Halt) as exc:
        event["error"] = str(exc)
    with (Path(directory) / "events.jsonl").open("a", encoding="utf-8") as f:
        print(json.dumps(event, sort_keys=True, ensure_ascii=False), file=f)
    if "error" in event:
        raise SystemExit(event["error"])
    print(
        reply
        if isinstance(reply, str)
        else json.dumps(reply, sort_keys=True, ensure_ascii=False)
    )
