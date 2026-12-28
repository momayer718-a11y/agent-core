"""Post-plan control: does a deadline alone stop other pages?"""
import json
from tempfile import TemporaryDirectory
from unittest.mock import patch
from demo import REQUEST
from .ledger import start, claim, outcome


def measure():
    result = {}
    for scan in (False, True):
        with TemporaryDirectory() as root:
            s = start(root)
            claim(s)
            with patch("agent_core.time.time", return_value=s.pending("b")[0]["deadline"]):
                if scan:
                    s.sweep("b")
                admitted = outcome(lambda: bool(claim(s, dict(REQUEST, page=1))[0]))
                result["scan" if scan else "delay"] = [
                    admitted, s.get("b")["held"], [x["state"] for x in s.pending("b")]]
    return result


if __name__ == "__main__":
    observed = measure()
    print(json.dumps(observed))
    if observed != {"scan": ["paused", 4, ["unknown"]], "delay": [True, 8, ["running", "running"]]}:
        raise SystemExit("deadline behavior changed")
