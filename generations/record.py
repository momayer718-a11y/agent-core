"""Capture observable scheduling and artifact identities. No agent conversations."""

import json
from pathlib import Path

from agent_core import sha

from . import city, study

DATA = Path(__file__).parent / "records"


def capture(root, sealed, *, coverage=False):
    record = json.loads((sealed / "evidence.json").read_text(encoding="utf8"))
    issue = record["issue"]
    files = record.pop("files")
    if files != study.inventory(sealed / "files"):
        raise ValueError("snapshot changed")
    confirmed = study.inspect(root, issue)
    if confirmed != record:
        raise ValueError("activity changed after handoff")
    times = []
    with city.db(root) as c:
        actual = c.execute(
            "SELECT command,response FROM actions WHERE issue=? ORDER BY seq", (issue,)
        ).fetchall()
        i = 0
        for action, text in actual:
            reply = json.loads(text)
            if reply == {"error": "closed"}:
                continue
            if sha(reply) != record["actions"][i][3]:
                raise ValueError("observation mismatch")
            if action == "state":
                times.append([i, reply["printed"]])
            elif action == "archive" and any(r["revision"] == issue for r in reply):
                times.append([i, [record["actions"][i][2]]])
            i += 1
    record["files"] = files
    record["deliver_by"] = times
    record["coverage"] = coverage
    return record


def save(name, data):
    """An explicit capture step, never executed during offline replay."""
    import re

    if not re.fullmatch(r"[a-z]+[0-9]+", name):
        raise ValueError("invalid recording name")
    DATA.mkdir(exist_ok=True)
    groups = []
    for k, v in sorted(data.items()):
        if k == "actions":
            value = (
                "[\n"
                + ",\n".join(
                    "    " + json.dumps(row, ensure_ascii=False, sort_keys=True)
                    for row in v
                )
                + "\n  ]"
            )
        elif k == "files" and v:
            rows = [
                json.dumps(key, ensure_ascii=False)
                + ": "
                + json.dumps(info, sort_keys=True, ensure_ascii=False)
                for key, info in sorted(v.items())
            ]
            value = "{\n    " + ",\n    ".join(rows) + "\n  }"
        else:
            value = json.dumps(v, sort_keys=True, ensure_ascii=False)
        groups.append("  " + json.dumps(k) + ": " + value)
    with (DATA / (name + ".json")).open("x", encoding="utf8") as f:
        f.write("{\n" + ",\n".join(groups) + "\n}\n")


def load(name):
    return json.loads((DATA / (name + ".json")).read_text(encoding="utf8"))
