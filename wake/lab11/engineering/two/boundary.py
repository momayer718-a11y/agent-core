"""Move a single loss of order to the sending side of a four-item handoff."""

from collections import Counter
from itertools import permutations, product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
IDS = ("ash", "birch", "fir", "moss")


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def histories(tag, learned, slot, merged):
    """Only the evaluator sees actual order. Both visible histories use sets."""
    for names in permutations(IDS):
        live = []
        birth_views = []
        hidden_step = slot if tag == "A" else 2 - slot
        for i, item in enumerate(names):
            live.append(item)
            if i != hidden_step:
                birth_views.append(frozenset(live))
        previous = frozenset()
        blocks = []
        for current in birth_views:
            blocks.append(tuple(sorted(current - previous)))
            previous = current
        if learned == ["newest"]:
            blocks.reverse()
        else:
            require(learned == ["oldest"], "unresolved direction")
        require(len(blocks) == 3 and len(blocks[slot]) == 2, "wrong exposure")

        after = []
        for step in (1, 2):
            live.pop(0 if tag == "A" else -1)
            if step == 2 or not merged:
                after.append(tuple(sorted(live)))
        actual = live.pop(0 if tag == "A" else -1)
        yield tuple(blocks), tuple(after), actual


def certain(rows, mapping):
    """Count how often the entire compatible class agrees on the next name."""
    classes = {}
    for visible, received, actual in rows:
        key = (mapping[visible], received)
        existing = classes.setdefault(key, actual)
        if existing != actual:
            classes[key] = None
    return sum(classes[mapping[sender], obs] is not None for sender, obs, _ in rows)


def send(blocks, slot, capacity):
    if slot == 0:
        return int(blocks[-2][0] > blocks[-1][0])
    if slot == 1:
        last = blocks[-1][0]
        if capacity == 2:
            return int(last in IDS[2:])
        return last if last != IDS[-1] else blocks[0][0]
    return None


def receive(survivors, slot, capacity, note):
    if slot == 0:
        return survivors[note]
    if slot == 1:
        if capacity == 2:
            others = [k for k in survivors if int(k in IDS[2:]) != note]
            return others[0] if len(others) == 1 else None
        last = note if note in survivors else IDS[-1]
        first, = (k for k in survivors if k != last)
        return first
    return None


def construction(rows, slot, capacity):
    choices = set()
    scores = [0, 0, 0]
    for visible, received, actual in rows:
        note = send(visible, slot, capacity)
        choices.add(note)
        guess = receive(received[-1], slot, capacity, note)
        scores[2 if guess is None else int(guess != actual)] += 1
    require(len(choices) <= capacity, "over budget")
    return dict(symbols=len(choices), scores=scores)


def conflict_masks(slot, merged):
    """Independent derivation directly on service ranks, without a queue.

    Knowing the identities outside the merged birth pair is equivalent to
    knowing all visible birth blocks. Any rival reversing the tail and
    retaining the observed departures must have a different message.
    """
    outside = {pair: 1 << index for index, pair in enumerate(permutations(range(4), 2))}

    def label(order):
        return outside[order[:slot] + order[slot + 2:]]

    for a, b, c, d in permutations(range(4)):
        rival = label((a, b, d, c))
        if merged:
            rival |= label((b, a, d, c))
        yield label((a, b, c, d)), rival


def cross_check(slot, merged):
    gates = list(conflict_masks(slot, merged))
    hist = Counter()
    for bits in range(1 << 12):
        forced = sum((bits & others == 0) if bits & own else (bits & others == others)
                     for own, others in gates)
        hist[forced] += 1
    return hist, sum(own & rivals == 0 for own, rivals in gates)


def measure(tag, learned, slot, merged, reference):
    rows = list(histories(tag, learned, slot, merged))
    symbols = sorted(set(r[0] for r in rows))
    require(len(rows) == 24 and len(symbols) == 12, "input domain")
    hist = Counter(certain(rows, dict(zip(symbols, word, strict=True)))
                   for word in product((0, 1), repeat=len(symbols)))
    plain = certain(rows, dict.fromkeys(symbols))
    complete = certain(rows, {v: v for v in symbols})
    require(sum(hist.values()) == 4096 and (hist, complete) == reference, "rival counts")
    require(plain == 0, "a lone bag revealed an order")
    return dict(training=tag, position=slot + 1, batched_departures=merged,
                opportunities=len(rows), no_message=plain, entire_view=complete,
                binary_histogram={str(k): v for k, v in hist.items()},
                best=max(hist), optimal_count=hist[max(hist)],
                binary=construction(rows, slot, 2), ternary=construction(rows, slot, 3))


def run():
    learned = json.loads((HERE / "rules.json").read_text(encoding="utf-8"))["training"]
    result = []
    for slot, merged in product(range(3), (False, True)):
        reference = cross_check(slot, merged)
        for tag in ("A", "B"):
            result.append(measure(tag, learned[tag]["frozen"], slot, merged, reference))
    return result


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
