"""Learn observed combinations. Compile decisions without a plant or a future order."""

from itertools import combinations, product
import json
import sys


def learn(history):
    starts = sorted({tuple(row["early"]) for row in history})
    live = {}
    answers, sightings = {}, {}
    for row in history:
        p = starts.index(tuple(row["early"]))
        live.setdefault(row["visible"], set()).add(p)
        for q, answer in row["returns"]:
            answers.setdefault(q, set()).add(answer)
            flag = str(int(q in row["early"])) + str(int(q in row["late"]))
            sightings.setdefault(q, set()).add(flag)
    table = {q: next(iter(v)) if len(v) == 1 else None for q, v in answers.items()}
    return dict(history=len(history), table=table, early=[list(s) for s in starts],
                carry={k: sorted(v) for k, v in live.items()},
                seen={q: sorted(v) for q, v in sightings.items()})


def codes(width):
    return ("".join(w) for w in product("012"[:width], repeat=6))


def receive(profile, code, message, later, receipt):
    """The one actual earlier pair is never supplied to the receiver."""
    possible = [s for i, s in enumerate(profile["early"])
                if code[i] == message and (receipt is None or i in profile["carry"][receipt])]
    if not possible:
        return -1
    result = 0
    for j, query in enumerate(sorted(profile["table"])):
        observed = profile["seen"][query]
        suffix = str(int(query in later))
        if any(str(int(query in s)) + suffix not in observed for s in possible):
            result |= 1 << j
    return result


def compile_book(profile, mode):
    keys = sorted(profile["table"])
    if mode == "plain":
        words = list(codes(2))
        receipts = [None]
    elif mode == "joint":
        words = list(codes(3))
        receipts = keys
    else:
        raise ValueError("Unknown context")
    book = {}
    for code in words + ["012345"]:
        # Index by the message, current late pair, then carried name.
        book[code] = [
            receive(profile, code, msg, late, receipt)
            for msg in sorted(set(code))
            for late in combinations(keys, 2)
            for receipt in receipts
        ]
    return book


def lookup(book, word, early, late, clue=None):
    # Only this sender uses the early pair index. Index into the frozen
    # receiver output by its delivered symbol and currently visible inputs.
    sent = word[early]
    position = sorted(set(word)).index(sent) * 6 + late
    if clue is not None:
        position = position * 4 + clue
    return book[word][position]


if __name__ == "__main__":
    profiles = json.load(sys.stdin)
    entries = {key: compile_book(p, sys.argv[1]) for key, p in profiles.items()}
    print(json.dumps(entries, separators=(",", ":"), sort_keys=True))
