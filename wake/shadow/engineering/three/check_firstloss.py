"""Small-alphabet independent completion oracle for the public scorer."""

from itertools import product
import json

from firstloss import score


def oracle(rows):
    issued = {i: r for i, r in enumerate(rows, 1) if r["proposal"] is not None}
    holds = {i for i in issued if issued[i]["hold"]}
    missing = {i for i in issued if issued[i]["outcome"] is None}
    correct = {i for i in issued if issued[i]["proposal"] == issued[i]["outcome"]}
    wrong = issued.keys() - missing - correct
    choices = [((r["outcome"],) if r["outcome"] is not None else ("A", "B"))
               for r in issued.values()]
    first = set()
    for outcomes in product(*choices):
        mismatches = [i for i, value in zip(issued, outcomes, strict=True)
                      if value != issued[i]["proposal"]]
        first.add(min(mismatches, default=0))
    return {"first": sorted(first - {0}), "may_be_clean": 0 in first, "correct": len(correct),
            "wrong": len(wrong), "pending": len(missing), "withheld": len(holds),
            "saved": len(wrong & holds), "cost": len(correct & holds),
            "unanswered": len(rows) - len(issued)}


def check():
    ids = (None, "A", "B")
    alphabet = [dict(proposal=p, outcome=o, hold=h) for p, o, h in product(ids, ids, (False, True))]
    row = alphabet[0]
    malformed = (None, dict(row, proposal=""), dict(row, outcome="B\n"), dict(row, hold=1),
                 dict(row, extra=None), {"proposal": None, "outcome": None},
                 dict(row, proposal=True), dict(row, outcome=[]))
    initial = json.dumps([alphabet, malformed])
    totals = []
    for n in range(5):
        valid = rejected = possible_clean = no_error_known_or_possible = 0
        for prefix in product(alphabet, repeat=n):
            rows = list(prefix)
            expected = oracle(rows)
            actual = score(rows)
            if actual != expected or any(type(actual[k]) is not type(v) for k, v in expected.items()):
                raise ValueError((rows, expected, actual))
            if rows != list(prefix):
                raise ValueError("input changed")
            valid += 1
            possible_clean += expected["may_be_clean"]
            no_error_known_or_possible += not expected["first"]
            if n <= 2:
                for bad in malformed:
                    bad_input = [*prefix, bad]
                    try:
                        score(bad_input)
                    except ValueError:
                        if bad_input != [*prefix, bad]:
                            raise ValueError("malformed input changed")
                        rejected += 1
                    else:
                        raise ValueError(("accepted malformed suffix", bad_input))
        totals.append(dict(length=n, valid=valid, rejected_suffixes=rejected,
                           may_be_clean=possible_clean, certainly_clean=no_error_known_or_possible))
    if initial != json.dumps([alphabet, malformed]):
        raise ValueError("input fields changed")
    return totals


if __name__ == "__main__":
    print(json.dumps(check(), indent=2, sort_keys=True))
