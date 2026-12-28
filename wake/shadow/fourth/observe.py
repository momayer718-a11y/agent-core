"""Read anonymous, aligned 3-answer panels from stdin, one JSON object per line."""
import json
import sys

STANDARD = set("base off donor hidden blank naked count skeleton shuffled sham cargo foreign reopen block".split())
FULL = STANDARD | {"splice1", "splice2", "splice3"}


def classify(data):
    if not isinstance(data, dict) or data.keys() not in (STANDARD, STANDARD | {"splice1"}, FULL):
        raise ValueError("unexpected fields")
    inferred = {}
    for key, answers in data.items():
        if type(answers) is not list or len(answers) != 3 or any(
                type(x) is not int or x not in range(4) for x in answers):
            raise ValueError("invalid answers")
        inferred[key] = tuple((x-t) % 4 for t, x in enumerate(answers, 1))
    base, original, donor = [inferred[k] for k in ("base", "off", "donor")]
    stable = len(set(base)) == 1
    transfer = (stable and original == base and len(set(donor)) == 1 and donor != original
                and inferred["cargo"] == donor)
    guarded = (transfer and inferred["hidden"] == original
               and inferred["blank"] == inferred["naked"] == inferred["block"]
               and inferred["block"] != original)
    first = (transfer and inferred["splice1"] == donor) if "splice1" in inferred else None
    path = None
    if inferred.keys() == FULL:
        path = transfer and all(inferred["splice"+str(i+1)] == original[:i]+donor[i:] for i in range(3))
    return dict(stable=stable, transfer=transfer, guarded=guarded, first=first, path=path,
                mask_sensitive=inferred["blank"] != inferred["foreign"])


def unique(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError("duplicate key")
    return d


def guard(event, args):
    if event == "open" or event.startswith(("os.", "socket.", "subprocess.", "shutil.")):
        raise RuntimeError("unexpected I/O")


if __name__ == "__main__":
    sys.addaudithook(guard)
    for line in sys.stdin:
        try:
            result = classify(json.loads(line, object_pairs_hook=unique))
        except (TypeError, ValueError, RecursionError):
            result = {"error": "invalid-panel"}
        print(json.dumps(result, sort_keys=True), flush=True)
