"""Replay each distinct held local view in a fresh, unlabelled input stream.

The child receives only a fixed rule, current arrival and ordinary prior receipts.
This checks reproducibility in another process, not OS-level confinement.
"""

import json
from pathlib import Path
import subprocess
import sys

from field import Scene, check, decode

CHILD = """
import json
import sys
sys.path.insert(0, ".")
from contrast import contrast
decide = contrast(sys.argv[1] == "g")
for line in sys.stdin.buffer:
    now, past = json.loads(line)
    view = tuple(tuple(r) for r in past)
    sys.stdout.write(str(decide(now, view)))
"""


def isolated():
    results = {}
    for version in ("pool", "gap"):
        for world in ("press", "meter"):
            key = "held_" + version + "_" + world
            observations = {}
            count = 0
            for line in Path(key + ".jsonl").read_text().splitlines():
                case = json.loads(line)
                rows = decode(Scene(*case["scene"]), world, case["actions"])
                for side in rows:
                    prefix = ()
                    for a, t, b, f in side:
                        view = (a, prefix)
                        check(observations.setdefault(view, t-a) == t-a, "contradictory views")
                        count += 1
                        prefix += ((a, t-a, f),)
            check(count == 122880, "all decisions including first")
            keys = sorted(observations, reverse=True)
            payload = "".join(json.dumps(k, separators=(",", ":")) + "\n" for k in keys)
            expected = "".join(str(observations[k]) for k in keys)
            reply = subprocess.run([sys.executable, "-IBS", "-c", CHILD, version[0]],
                                   input=payload.encode(), capture_output=True, check=True)
            check(reply.stdout == expected.encode() and not reply.stderr, "replay mismatch")
            results[key] = dict(observations=count, distinct=len(keys), waits=expected.count("1"))
    return results


if __name__ == "__main__":
    print(json.dumps(isolated(), sort_keys=True, indent=2))
