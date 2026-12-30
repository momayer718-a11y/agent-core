"""Independent calculation by sets and counts of request positions.

No simulation, policy or scoring module is imported. The two physical laws
are used only by this retrospective audit, never as predictor inputs.
"""

from collections import Counter
from itertools import combinations, permutations, product
import json
from math import factorial
from pathlib import Path

HOME = Path(__file__).resolve().parent
KEYS = ("elm", "fir", "oak", "yew")
ALL = frozenset(range(4))
EDGES = tuple(frozenset(p) for p in combinations(range(4), 2))
SITES = ("seats", "stock")
METRICS = "shifts requests unanswered correct wrong held saved cost retained remaining clean clean_cost"
FIELDS = (METRICS + " early at_request after lead1 lead2 lead3 lead4 lead5").split()
ORDER = ["actual", "four_rotations_total"]


def read(file):
    return json.loads((HOME / file).read_bytes())


def check(value, label):
    if not value:
        raise AssertionError(label)


def labels(mask):
    return [key for i, key in enumerate(KEYS) if i in mask]


def law(site, earlier, later):
    return (earlier & later) if site == "seats" else (later - earlier)


def alphabet(k):
    return {"".join(x) for x in product("012"[:k], repeat=6)}


def subsets(domain):
    """Partition by choosing the entire class containing the smallest element."""
    if not domain:
        yield []
        return
    root = min(domain)
    others = domain - {root}
    for n in range(len(domain)):
        for group in combinations(sorted(others), n):
            block = {root, *group}
            for tail in subsets(domain - block):
                yield [block, *tail]


def partitions():
    names = set()
    for grouping in subsets(set(range(6))):
        labels_by_index = {index: str(i) for i, group in enumerate(grouping) for index in group}
        names.add("".join(labels_by_index[i] for i in range(6)))
    check(len(names) == 203, "partitions")
    return names


def check_history(site, data):
    mark = "place-" if site == "seats" else "unit-"
    signs = ["00", "01", "10"] if site == "seats" else ["00", "10", "11"]
    expected = dict(history=6*4*2, table={q: mark+q for q in KEYS},
                    early=[labels(x) for x in EDGES], seen={q: signs for q in KEYS},
                    carry={q: [i for i, edge in enumerate(EDGES) if j in edge]
                           for j, q in enumerate(KEYS)})
    check(expected == data, (site, "old history"))


def candidates(word, message, cue):
    return [edge for edge, color in zip(EDGES, word, strict=True)
            if color == message and (cue is None or cue in edge)]


def estimate(site, edges, recent):
    return frozenset().union(*(law(site, e, recent) for e in edges))


def check_book(site, data, words, cues):
    check(set(data) == words, "word domain")
    total = 0
    for word, observed in data.items():
        wanted = []
        for message in sorted(set(word)):
            for recent in EDGES:
                for cue in cues:
                    neighbors = candidates(word, message, cue)
                    targets = estimate(site, neighbors, recent)
                    wanted.append(sum(2**i for i in targets) if neighbors else -1)
        check(wanted == observed, (site, "frozen scope", word))
        total += len(observed)
    return total


def mass(k, h, saved, repetitions):
    """Combine all 120 orders without generating any. k is the number wrong.

    For a given erroneous identity to be first at t, place the other
    erroneous identities strictly later. At most one other can exist.
    All non-errors, including the unanswered query, can be permuted freely.
    """
    positions = [saved * factorial(5-k) * (5-t if k == 2 else 1) for t in range(1, 6)]
    n = repetitions * 120
    good = (4-k)*n
    wrong = k*n
    cost = (h-saved)*120
    early = sum(positions)
    return [n, 5*n, n, good, wrong, h*120, saved*120, cost, good-cost, wrong-saved*120,
            n if not k else 0, cost if not k else 0, early, 0, n-early if k else 0, *positions]


def totals(site, word, mode, variant="same"):
    # Count identical triples of numbers. Complete advice is determined by
    # the union of physically at-risk items over the compatible contexts.
    shapes = Counter()
    fallback = 0
    source = SITES[1-SITES.index(site)] if variant == "cross" else site
    for i, earlier in enumerate(EDGES):
        cues = [None] if mode == "plain" else earlier if mode == "fresh" else ALL-earlier
        for clue in cues:
            possible = candidates(word, word[i], clue) if word not in ("all", "keep") else []
            if not possible and word not in ("all", "keep"):
                fallback += 6*120
                possible = candidates(word, word[i], None)
            for later in EDGES:
                harm = set() if variant == "spare" else law(site, earlier, later)
                held = ALL if word == "all" else estimate(source, possible, later)
                shapes[len(harm), len(held), len(held & harm)] += 1
    actual, control = [0]*20, [0]*20
    for (k, h, s), count in shapes.items():
        # In four rotations a fixed position is covered h times.
        for row, contribution in ((actual, mass(k, h, s, 1)),
                                  (control, mass(k, 4*h, k*h, 4))):
            for j, x in enumerate(contribution):
                row[j] += count*x
    return [actual, control, fallback]


def standard(site, measured, joint):
    words = alphabet(3 if joint else 2) | {"012345", "all", "keep"}
    check(set(measured["scores"]) == words, "strategy coverage")
    mode = "fresh" if joint else "plain"
    costs = {}
    for word, saved in measured["scores"].items():
        rows = totals(site, word, mode)
        check(rows[:2] == saved and rows[2] == 0, (site, mode, word))
        if not rows[0][9]:
            costs[word] = rows[0][7]
    winners = {}
    for size in range(2, 4 if joint else 3):
        scores = {x: costs[x] for x in alphabet(size) if x in costs}
        least = min(scores.values())
        winners[str(size)] = dict(exact=len(scores), best=sorted(x for x in scores if scores[x] == least),
                                  costs=dict(Counter(str(v) for v in scores.values())))
    check(winners == measured["optimum"], "optimal groups")
    return len(words)


def confirm_optima(plain, joint):
    stars = {word for word in alphabet(2)
             if any(all((word[i] == x) == (v in e) for i, e in enumerate(EDGES))
                    for x in "01" for v in ALL)}
    mixed = {word for word in alphabet(2)
             if all(len({word[i] for i, e in enumerate(EDGES) if v in e}) == 2 for v in ALL)}
    triples = {word for word in alphabet(3)
               if all(len({word[i] for i, e in enumerate(EDGES) if v in e}) == 3 for v in ALL)}
    check(plain["2"]["best"] == sorted(stars), "plain membership")
    check(joint["2"]["best"] == sorted(mixed), "joint mixed colors")
    check(joint["3"]["best"] == sorted(triples), "three colors")
    return dict(single=len(stars), joint=len(mixed), overlap=len(stars & mixed), ternary=len(triples))


def clock_counts():
    """Enumerate sets of wrong positions and the one unanswered position."""
    phases = {"handoff": (0, 1), "absent": (6, 6)}
    for t in range(1, 6):
        phases["ask"+str(t)] = (t, t)
        phases["done"+str(t)] = (t, t+1)
    totals_by_time = {p: [[0]*20, [0]*20] for p in phases}
    # For each early pair there are 1, 4, 1 late pairs causing 0, 1, 2 errors.
    for k, choices in enumerate((1, 4, 1)):
        multiplicity = 12 * choices * factorial(k) * factorial(4-k)
        for wrong in combinations(range(1, 6), k):
            for unanswerable in set(range(1, 6)) - set(wrong):
                for phase, (stamp, start) in phases.items():
                    slots = 6-start-int(unanswerable >= start)
                    h = sum(i >= start for i in wrong)
                    for j, repeat in enumerate((1, 12)):
                        # All h targets are erroneous. A given unprocessed
                        # slot appears in 12*h/slots of the equal-size shifts.
                        chance = 1 if j == 0 else (12*h//slots if slots else 0)
                        saved = h * chance
                        hit = chance if wrong and wrong[0] >= start else 0
                        early = hit if wrong and wrong[0] > stamp else 0
                        leads = [early if wrong and wrong[0] == stamp+t else 0 for t in range(1, 6)]
                        cost = h*repeat - saved
                        row = [repeat, 5*repeat, repeat, (4-k)*repeat, k*repeat, h*repeat,
                               saved, cost, (4-k)*repeat-cost, k*repeat-saved,
                               0 if k else repeat, cost if not k else 0, early, hit-early,
                               repeat-hit if k else 0, *leads]
                        bucket = totals_by_time[phase][j]
                        for i, value in enumerate(row):
                            bucket[i] += value * multiplicity
    return totals_by_time


def journal(site):
    tape = []
    def event(t, name, **items):
        tape.append(dict(tick=t, site=site, event=name, **items))
    live = set(range(4))
    danger = {0} if site == "seats" else {2}
    def record(tick, arm):
        event(tick, "record", arm=arm, visible="elm", live=labels(live), held=labels(live & danger))
    event(0, "open", symbol="0", later=["elm", "oak"])
    record(0, "handoff")
    for t, k in enumerate((4, 3, 2, 0, 1), 1):
        q = "new" if k == 4 else KEYS[k]
        old = None if k == 4 else ("place-" if site == "seats" else "unit-") + q
        event(t, "request", query=q, proposal=old)
        record(t, "ask"+str(t))
        response = "wait-"+q if k in danger else old or "visitor"
        event(t, "reveal", query=q, outcome=response)
        live.discard(k)
        record(t, "done"+str(t))
    return tape


def uncertain(site, stale):
    """Enumerate two complete histories per visible prefix, ignoring hidden truth."""
    count = Counter()
    for early in EDGES:
        for late in EDGES:
            bad = law(site, early, late) - {0}
            alarm = law(site, (ALL-early) if stale else early, late)
            for order in permutations(range(5)):
                count["shifts"] += 2
                count["unanswered"] += 2
                count["pending"] += 2
                count["pending_held"] += 2*int(0 in alarm)
                count["held"] += 2*len(alarm)
                count["correct_seen"] += 2*(3-len(bad))
                count["wrong_seen"] += 2*len(bad)
                count["saved_seen"] += 2*len(bad & alarm)
                count["cost_seen"] += 2*len(alarm-bad-{0})
                options = {next((i+1 for i, q in enumerate(order) if q in failures), None)
                           for failures in (bad, bad | {0})}
                count["first_ambiguous"] += 2*int(len(options) > 1)
                count["may_be_clean"] += 2*int(None in options)
                for position in options - {None}:
                    count["possible_first_" + str(position)] += 2
                protected = {i+1 for i, q in enumerate(order) if q in alarm}
                count["early_min"] += 2*int(options <= protected)
                count["early_max"] += 2*int(bool(options & protected))
    return dict(count)


def challenge(site, data, groups):
    check(set(data["groups"]) == groups, "partition counts")
    good = Counter()
    for word, saved in data["groups"].items():
        # A pair shares a symbol with at most its complementary pair.
        unique = all(i == j or i+j == 5 or word[i] != word[j] for i in range(6) for j in range(6))
        expected = dict(unique=unique, fresh=totals(site, word, "fresh"),
                        stale=totals(site, word, "stale"))
        check(expected == saved, ("partition", site, word))
        if unique:
            m = len(set(word))
            good[str(m)] += 1
            detected = 2880*(m-3)
            check(saved["stale"][2] == detected == saved["stale"][0][6], "recognition")
            check(saved["fresh"][0][7:10] == [0, 25920, 0], "fresh trust")
    for mode in ("cross", "spare"):
        check(data[mode] == totals(site, "012210", "fresh", mode), (site, mode))
    check(data["gaps_fresh"] == uncertain(site, False), "fresh bounds")
    check(data["gaps_stale"] == uncertain(site, True), "stale bounds")
    response = "place-elm" if site == "seats" else "unit-elm"
    clue = ["oak", "yew"] if site == "seats" else ["elm", "fir"]
    example = dict(carried="elm", changed="wait-elm", normal=response, proposal=response,
                   query="elm", held=0, prefix=[["new", None, "visitor"]], symbol="0", late=clue)
    hidden = dict(pairs=12*120, first_at_1=12*4*24, first_at_2=12*24,
                  changed_early=0, normal_cost=0)
    check(data["hidden"] == dict(counts=hidden, witness=example), "twins")
    return dict(good)


def balances(row):
    d = dict(zip(FIELDS, row, strict=True))
    check(all(type(n) is int and n >= 0 for n in row), "nonnegative counts")
    check(d["requests"] == d["unanswered"] + d["correct"] + d["wrong"], "opportunities")
    check(d["held"] == d["cost"] + d["saved"], "holds")
    check(d["correct"] == d["cost"] + d["retained"], "original correct")
    check(d["wrong"] == d["saved"] + d["remaining"], "original wrong")
    check(d["shifts"] == d["clean"] + d["early"] + d["at_request"] + d["after"], "firsts")
    check(d["early"] == sum(row[-5:]) and d["clean_cost"] <= d["cost"], "lead and cost")
    check(d["early"] + d["at_request"] <= d["saved"], "first wrong must be saved")


def all_balances(plain, joint, timings, failures):
    checks = list(plain["scores"].values()) + list(joint["scores"].values())
    checks += list(timings.values()) + [failures["spare"], failures["cross"]]
    for entry in failures["groups"].values():
        checks += [entry["fresh"], entry["stale"]]
    for actual, rotations, *_ in checks:
        balances(actual)
        balances(rotations)
        check(actual[5]*rotations[0] == rotations[5]*actual[0], "equal budget")
    return 2*len(checks)


def run():
    history = read("tables.json")
    plain = read("first.json")
    joint = read("side.json")
    stress = read("stress.json")
    timing = read("timing.json")
    for doc in (plain, joint, timing, stress):
        check(doc["columns"] == FIELDS and set(doc["sites"]) == set(SITES), "output shape")
    check(plain["pair_order"] == joint["pair_order"] == ORDER, "control keys")
    check(timing["pair_order"] == ["actual", "twelve_rotations_total"], "clock keys")
    check(stress["order"] == ORDER + ["incompatible"], "cohort keys")
    groups = partitions()
    books = [read(name) for name in ("early.json", "joint.json", "scopes.json")]
    observed = [json.loads(line) for line in (HOME / "journal.jsonl").read_bytes().splitlines()]
    check(observed == journal("seats") + journal("stock"), "chronology")
    clocks = clock_counts()
    checked = {}
    for site in SITES:
        check_history(site, history[site])
        plain_n = check_book(site, books[0][site], alphabet(2) | {"012345"}, [None])
        joint_n = check_book(site, books[1][site], alphabet(3) | {"012345"}, list(range(4)))
        stress_n = check_book(site, books[2][site], groups, [0, 1, 2, 3, None])
        a, b = plain["sites"][site], joint["sites"][site]
        original = standard(site, a, False)
        new = standard(site, b, True)
        shapes = confirm_optima(a["optimum"], b["optimum"])
        check(clocks == timing["sites"][site], ("timings", site))
        precise = challenge(site, stress["sites"][site], groups)
        checked_rows = all_balances(a, b, timing["sites"][site], stress["sites"][site])
        checked[site] = dict(scope_cells=[plain_n, joint_n, stress_n], arms=[original, new],
                             winners=shapes, partitions=len(groups), timings=len(clocks),
                             exact_by_capacity=precise, balanced_rows=checked_rows)
    return dict(checked=checked, log_rows=len(observed))


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))
