"""Direct subtraction oracle and independent re-reading of JSON inputs."""

from collections import Counter
import csv
from io import StringIO
from itertools import combinations_with_replacement, product
import json
from pathlib import Path
import subprocess
import sys

from travel import links


def direct(takes, releases, windows):
    options = {}
    for key, tick in sorted(takes.items()):
        choices = []
        for name, (source, release) in releases.items():
            lower, upper = windows[source]
            if lower <= release - tick <= upper:
                choices.append(name)
        options[key] = sorted(choices)
    return options


def census():
    spans = list(combinations_with_replacement(range(3), 2))
    moments = [None, 0, 1, 2]
    states = [None] + [list(p) for p in product("Zs", range(5))]
    inputs = [{key: v for key, v in zip(("y", "T"), pair) if v is not None}
              for pair in product(moments, repeat=2)]
    receipts = [{key: v for key, v in zip(("r", "0"), pair) if v is not None}
                for pair in product(states, repeat=2)]
    rows = [["z_low", "z_high", "s_low", "s_high", "cases", "edges", "empty_lists",
             "one_choice", "two_choices", "shared_cases"]]
    for first, second in product(spans, repeat=2):
        counts = Counter()
        windows = {"s": list(second), "Z": list(first)}
        for taken, released in product(inputs, receipts):
            wanted = direct(taken, released, windows)
            got = links(taken, released, windows)
            if list(got.items()) != list(wanted.items()):
                raise ArithmeticError("closed interval disagreement")
            choices = [v for lst in wanted.values() for v in lst]
            counts["cases"] += 1
            counts["edges"] += len(choices)
            counts["shared"] += len(choices) != len(set(choices))
            counts.update(len(lst) for lst in wanted.values())
        if counts["cases"] != 1936:
            raise ArithmeticError("missing cases")
        rows.append([*first, *second, counts["cases"], counts["edges"],
                     counts[0], counts[1], counts[2], counts["shared"]])
    return render(rows)


def render(rows):
    output = StringIO()
    csv.writer(output, lineterminator="\n").writerows(rows)
    return output.getvalue()


READER = """
import json, sys
sys.path.insert(0, sys.argv[1])
from travel import links
response = []
for args in json.load(sys.stdin):
    try:
        response.append(list(links(*args).items()))
    except ValueError:
        response.append("invalid")
print(json.dumps(response))
"""


def reread():
    top = 2**63 - 1
    cases = {
        "endpoints": [{"b": 5, "a": 4}, {"R": ["X", 6], "1": ["Y", 4]},
                      {"Y": [0, 0], "X": [1, 2]}],
        "none": [{"a": 9}, {}, {"X": [1, 3]}],
        "unrelated": [{}, {"x": ["X", 2]}, {"X": [0, 5]}],
        "top": [{"U": 0}, {"R": ["V", top]}, {"V": [top, top]}],
        "overlap": [{"q": 0}, {"q": ["X", 0]}, {"X": [0, 0]}],
        "overflow": [{"q": 1}, {}, {"X": [0, top]}],
        "bool": [{}, {"q": ["X", False]}, {"X": [0, 0]}],
        "extra": [{}, {"q": ["X", 0, 0]}, {"X": [0, 0]}],
        "absent": [{}, {"q": ["Z", 0]}, {"X": [0, 0]}],
    }
    valid = {"endpoints", "none", "unrelated", "top"}
    expected = [list(direct(*args).items()) if name in valid else "invalid"
                for name, args in cases.items()]
    for reverse in (False, True):
        batch = [[dict(reversed(tuple(d.items()))) if reverse else d for d in args]
                 for args in cases.values()]
        child = subprocess.run(
            [sys.executable, "-I", "-B", "-S", "-c", READER, str(Path(__file__).resolve().parent)],
            text=True, input=json.dumps(batch), capture_output=True, check=True
        )
        if json.loads(child.stdout) != json.loads(json.dumps(expected)) or child.stderr:
            raise ArithmeticError("independent JSON result differs")
    rows = [["case", "state", "readers"]]
    rows.extend([key, "valid" if key in valid else "invalid", 2] for key in cases)
    return render(rows)


if __name__ == "__main__":
    print(census(), end="")
    print(reread(), end="")
