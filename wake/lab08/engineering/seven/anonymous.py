"""Transport anonymous local observations to a new interpreter."""

from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

from crosscheck import check, decode, save, table


SOURCES = (("first", "pilot"), ("first", "turn"), ("return", "ride"),
           ("return", "cross"), ("adapt", "loop"), ("adapt", "repeat"))


def unfold(data, tag):
    trips, tapes = decode(data, tag)
    maps = {r["id"]: (int(r["plan"]), int(r["first"])) for r in table(data, tag, "cases")}
    per_rule = {}
    for r in table(data, tag, "runs"):
        rule = r["rule"]
        if rule == "oracle":
            continue
        trip, owner = maps[r["id"]]
        per_rule.setdefault(rule, Counter())[trip, int(r["tape"]), owner] += 1
    for rule, counts in per_rule.items():
        tree = []
        for (plan, tape, side), count in counts.items():
            previous = elapsed = -1
            for j, (a, entry) in enumerate(zip(trips[plan], tapes[tape], strict=True)):
                if j == len(tree):
                    tree.append({})
                row = previous, elapsed, *a[4:]
                batch = tree[j]
                node = batch.setdefault(row, [len(batch), entry[0], 0, 0])
                check(node[1] == entry[0], "opposed actions for one observation")
                node[2] += count
                node[3] |= 1 << side
                previous = node[0]
                elapsed = entry[2] + 2
        yield rule, sum(counts.values()), tree


def replay(data):
    out = []
    command = [sys.executable, "-I", "-S", "-B", str(Path(__file__).with_name("receive.py").resolve())]
    with subprocess.Popen(command, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        def send(message):
            child.stdin.write(json.dumps(message, separators=(",", ":")) + "\n")
            child.stdin.flush()

        try:
            for family, tag in SOURCES:
                decisions = 0
                for rule, count, tree in unfold(data, tag):
                    send([family, rule])
                    n = seen = waits = 0
                    for batch in tree:
                        send(list(batch))
                        actual = child.stdout.readline().rstrip("\n")
                        desired = "".join(str(t[1]) for t in batch.values())
                        check(actual == desired, ("anonymous replay", tag, rule))
                        for _, w, qty, flags in batch.values():
                            check(flags == 3, "one-sided sequence")
                            n += qty
                            seen += 1
                            waits += w * qty
                    send([])
                    decisions += n
                    out.append((tag, rule, count, n, seen, waits))
                check(decisions == int(next(table(data, tag, "audit"))["local_actions"]),
                      "missing decisions")
            send([])
            child.stdin.close()
            check(child.stdout.read() == "done\n" and child.wait() == 0, "child exit")
        finally:
            if child.poll() is None:
                child.kill()
    return save("batch rule runs decisions distinct waits", out)
