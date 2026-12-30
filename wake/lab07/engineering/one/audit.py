"""Independent finite oracle, deliberately unsafe control, and stress probes.

Run with python3 -B audit.py to print the full synthetic evidence to stdout.
Only the public handoff function is imported from the implementation.
"""

from itertools import product
import json
from math import comb

from continuity import handoff

LABELS = ("z", "A", "m", "1")
STATES = ("verified", "submitted", "todo", "stale", "unknown", "blocked", "conflict")


def require(condition, problem):
    if not condition:
        raise AssertionError(problem)


def item(key, state, *parents):
    return dict(id=key, title="Test", state=state, depends=list(parents), reason="")


def queues(complete=False):
    return dict(complete=complete, next=[], hold=[], review=[], reusable=[])


def compare(rows, expected):
    actual = handoff(rows)
    if actual != expected or actual["complete"] is not expected["complete"]:
        raise AssertionError(("handoff mismatch", len(rows), rows[:4], expected, actual))


def reject(rows):
    try:
        handoff(rows)
    except ValueError:
        return
    raise AssertionError(("accepted invalid plan", len(rows), rows[:4]))


def closure(direct):
    # Bit i of reach[j] means that i is a strict ancestor of j in a DAG.
    reach = list(direct)
    for k in range(len(reach)):
        for j in range(len(reach)):
            if reach[j] & (1 << k):
                reach[j] |= reach[k]
    return reach


def assignments(n):
    for states in product(STATES, repeat=n):
        bad = sum(1 << i for i, state in enumerate(states) if state != "verified")
        groups = tuple("reusable" if s == "verified" else "review" if s == "submitted"
                       else "next" if s in ("stale", "todo") else "hold" for s in states)
        yield states, bad, groups


def enumerate_size(n, expected_dags):
    vertices = range(n)
    edges = [(i, j) for i in vertices for j in vertices if i != j]
    cases = list(assignments(n))
    dags = cycles = tested = unsafe = formula = 0
    leaks = dict(next=0, review=0, reusable=0)
    for mask in range(1 << len(edges)):
        direct = [0] * n
        for bit, (i, j) in enumerate(edges):
            if mask & (1 << bit):
                direct[i] |= 1 << j
        reach = closure(direct)
        rows = [item(LABELS[i], "unknown", *(LABELS[j] for j in vertices if direct[i] & (1 << j)))
                for i in vertices]
        if any(reach[i] & (1 << i) for i in vertices):
            reject(rows)
            cycles += 1
            continue

        dags += 1
        # For one fixed eligible state at i, subtract the assignments with
        # every ancestor verified from those with only direct parents fixed.
        formula += sum(7 ** (n - 1 - direct[i].bit_count()) - 7 ** (n - 1 - reach[i].bit_count())
                       for i in vertices)
        for states, bad, groups in cases:
            expected = queues(bad == 0)
            affected = False
            for i, own in enumerate(groups):
                rows[i]["state"] = states[i]
                group = "hold" if reach[i] & bad else own
                expected[group].append(LABELS[i])
                # Negative control ignores ancestors beyond the first edge.
                shallow = "hold" if direct[i] & bad else own
                if shallow != group:
                    require(group == "hold", "control missed a usable item")
                    leaks[shallow] += 1
                    affected = True
            compare(rows, expected)
            tested += 1
            unsafe += affected

    require(dags == expected_dags and cycles + dags == 2 ** (n * (n - 1)), "graph census")
    require(tested == dags * 7 ** n, "assignment census")
    require(leaks == dict(next=2 * formula, review=formula, reusable=formula), "leak census")
    return dict(nodes=n, dags=dags, cyclic_graphs_rejected=cycles, checked=tested,
                shallow_unsafe_snapshots=unsafe, shallow_false_releases=leaks)


def paired_plans():
    # Same IDs, states, order and degrees. Only the two edges are swapped.
    records = []
    for first, second in (("L", "R"), ("R", "L")):
        rows = [item("x", "todo", first), item("y", "todo", second),
                item("L", "unknown"), item("R", "blocked")]
        before = handoff(rows)
        require(before == dict(queues(), hold=["x", "y", "L", "R"]), "initial pair")
        rows[2]["state"] = "verified"
        after = handoff(rows)
        released, held = ("x", "y") if first == "L" else ("y", "x")
        require(after == dict(queues(), next=[released], hold=[held, "R"], reusable=["L"]), "later pair")
        records.append(dict(x_depends=first, y_depends=second, before=before, after=after))
    return records


def chain(n):
    ids = [str(i) for i in range(n)]
    rows = [item(key, "verified", dep) for key, dep in zip(ids, ids[1:])]
    rows.append(item(ids[-1], "unknown"))
    compare(rows, dict(queues(), hold=ids))
    rows[-1]["state"] = "verified"
    compare(rows, dict(queues(True), reusable=ids))
    rows[-1]["depends"].append(ids[0])
    reject(rows)
    return dict(length=n, initially_held=n, then_reusable=n, cycle_rejected=True)


def wide(n):
    ids = [str(i) for i in range(n)]
    rows = [item("sink", "submitted", *ids)]
    rows.extend(item(key, "verified", "source") for key in ids)
    rows.append(item("source", "verified"))
    rows[n]["state"] = "stale"
    compare(rows, dict(queues(), next=ids[-1:], hold=["sink"], reusable=ids[:-1] + ["source"]))
    rows[n]["state"] = "verified"
    compare(rows, dict(queues(), review=["sink"], reusable=ids + ["source"]))
    return dict(width=n, sink_with_one_stale="hold", sink_with_all_verified="review")


def measure():
    # Inclusion-exclusion over nonempty subsets of sources counts labeled DAGs.
    counts = [1]
    census = []
    for n in range(1, 5):
        counts.append(sum((-1) ** (k + 1) * comb(n, k) * 2 ** (k * (n - k)) * counts[n - k]
                          for k in range(1, n + 1)))
        census.append(enumerate_size(n, counts[n]))
    smallest = min((r["nodes"] for r in census if r["shallow_unsafe_snapshots"]), default=None)
    witness = [item("root", "unknown"), item("mid", "verified", "root"), item("leaf", "todo", "mid")]
    compare(witness, dict(queues(), hold=["root", "mid", "leaf"]))
    return dict(census=census, smallest_shallow_failure=smallest, paired=paired_plans(),
                chain=chain(100_000), wide=wide(20_000))


def evidence():
    return json.dumps(measure(), sort_keys=True, indent=2) + "\n"


if __name__ == "__main__":
    print(evidence(), end="")
