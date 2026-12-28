"""Read two immutable JSON projections. Only stdout carries the advice."""
import hashlib
import json
import sys
from pathlib import Path


def digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def inspect_call(folder, now, barrier=False):
    def read():
        return tuple(json.loads((folder / name).read_bytes()) for name in ("call.json", "view.json"))

    try:
        call, view = read()
        if barrier:
            print("read", flush=True)
            if sys.stdin.readline().strip() != "continue":
                return "unknown:interrupted"
        if digest(read()) != digest((call, view)):
            return "unknown:changed"
        rec = call["receipt"]
        b = rec["body"]
        if not (call["state"] == "done" and rec["digest"] == digest(b)
                and digest(call["request"]) == call["digest"] == b["input"]
                and call["attempt"] == b["attempt"] and call["model"] == b["model"]
                and b["output"] is not None):
            return "unknown:binding"
        if view["allowed"] is not True:
            return "unknown:permission"
        if view["source"] != "service":
            return "unknown:origin"
        if view["complete"] is not True:
            return "unknown:coverage"
        if type(view["generation"]) is not int or type(view["at"]) is not int or not 0 <= now-view["at"] <= 5:
            return "unknown:clock"
        rows = view["effects"]
        if not isinstance(rows, list):
            return "unknown:format"
        if len(rows) != 1:
            return "stop:multiple" if rows else "stop:absent"
        if rows[0]["revoked"] is not False:
            return "stop:revoked"
        for key in ("attempt", "provider_id", "input", "model", "output"):
            if digest(rows[0][key]) != digest(b[key]):
                return "stop:" + key
        return "use"
    except (OSError, ValueError, KeyError, TypeError):
        return "unknown:read"


if __name__ == "__main__":
    print(inspect_call(Path(sys.argv[1]), int(sys.argv[2]), "--barrier" in sys.argv))
