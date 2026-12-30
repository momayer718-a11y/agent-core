"""Exhaustive finite check of the public API against a projection oracle."""

from collections import Counter
from itertools import product
import json

from effects import assess


def check():
    want = dict(id="a", target="b", digest="0" * 64, revision=1)
    alt = dict(id="A", target="B", digest="1" * 64, revision=2)
    fields = [*want, "effect", "source"]
    dimensions = [(want[k], alt[k]) for k in want] + [("z", "A"), ("x", "y")]
    alphabet = [dict(zip(fields, row, strict=True)) for row in product(*dimensions)]
    invalid = (None, "!", "C" * 64, True, [], "x ")
    bad_rows = [dict(alphabet[0], **{k: v}) for k, v in zip(fields, invalid, strict=True)]
    baseline = json.dumps([want, alphabet, bad_rows])
    summary = []
    for n in range(4):
        count = Counter()
        for prefix in product(alphabet, repeat=n):
            ids = sorted({r["effect"] for r in prefix})
            payloads = [{k: row[k] for k in want} for row in prefix]
            if not prefix:
                state = "unknown"
            elif len(ids) == 1 and payloads == [want] * n:
                state = "verified"
            else:
                state = "conflict"
            records = list(prefix)
            verdict = assess(want, records)
            if verdict != {"state": state, "effects": ids} or records != list(prefix):
                raise ValueError(("snapshot disagreement", prefix, verdict))
            count[state] += 1
            if n < 3:
                for bad in bad_rows:
                    records = [*prefix, bad]
                    try:
                        assess(want, records)
                    except ValueError:
                        if records != [*prefix, bad]:
                            raise ValueError("invalid input changed")
                        count["rejected"] += 1
                    else:
                        raise ValueError(("accepted malformed suffix", records))
        summary.append({"length": n, **count})
    if json.dumps([want, alphabet, bad_rows]) != baseline:
        raise ValueError("an input changed")
    return summary


if __name__ == "__main__":
    print(json.dumps(check(), indent=2, sort_keys=True))
