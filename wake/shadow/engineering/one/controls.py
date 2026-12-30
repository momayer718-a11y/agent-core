"""Finite synthetic receiver projections. No production reads, writes or retries."""

from collections import Counter
from itertools import product
import json

from reconcile import reconcile


MODES = ("live", "late", "missing", "prefix", "echo", "alias")
STATES = ("unknown", "verified", "conflict")
ROUNDS = ("early", "review")
POLICIES = ("omit_target", "any_match", "strict", "both_pages", "attested")
CODES = "MTDR"


def expectation() -> dict:
    return {"id": "unit", "target": "inbox", "digest": "a" * 64, "revision": 2}


def project(page: str, mode: str, origin: str, phase: str) -> tuple[list[dict], bool, bool]:
    """Return rows, nominal page presence and an external scope guarantee."""
    if mode == "missing" or (mode == "late" and phase == "early"):
        return [], False, False
    if mode == "prefix":
        page = page[:1]
    if mode == "echo":
        page += page
    rows = []
    for code in page:
        event = dict(expectation(), origin=origin)
        if code == "T":
            event["target"] = "other"
        elif code == "D":
            event["digest"] = "b" * 64
        elif code == "R":
            event["revision"] = 1
        if mode == "alias":
            event["target"] = "inbox"
        rows.append(event)
    return rows, True, mode in ("live", "late")


def snapshot(east: str, west: str, modes: tuple[str, str], phase: str) -> dict:
    a, a_present, a_ok = project(east, modes[0], "east", phase)
    b, b_present, b_ok = project(west, modes[1], "west", phase)
    rows = a + b
    # Neither the physical pages nor either flag enters reconciliation.
    status = reconcile([expectation()], rows)["unit"]
    return {
        "rows": rows,
        "present": [a_present, b_present],
        "attested": [a_ok, b_ok],
        "status": status,
    }


def truth(east: str, west: str) -> str:
    events = east + west
    if not events:
        return "unknown"
    return "verified" if events == "M" else "conflict"


def policies(view: dict, earlier: dict | None) -> dict[str, bool]:
    wanted = expectation()
    rows = view["rows"]
    exact = view["status"] == "verified"
    decisions = {
        "omit_target": len(rows) == 1 and all(
            rows[0][k] == wanted[k] for k in ("id", "digest", "revision")
        ),
        "any_match": any(all(row[k] == v for k, v in wanted.items()) for row in rows),
        "strict": exact,
        "both_pages": exact and all(view["present"]),
        "attested": exact and all(view["attested"]),
    }
    if earlier is not None:
        decisions["stable_pages"] = (
            decisions["both_pages"] and all(earlier["present"])
            and earlier["status"] == "verified" and earlier["rows"] == rows
        )
    return decisions


def cases() -> dict:
    # M matches. T, D and R change destination, digest and revision respectively.
    # Each pair has the same projected rows at least at the first read.
    pairs = {
        "late_first": [("", "", "live", "late"), ("", "M", "live", "late")],
        "late_duplicate": [("M", "", "live", "late"), ("M", "M", "live", "late")],
        "missing_page": [("M", "", "live", "missing"), ("M", "T", "live", "missing")],
        "hidden_duplicate": [("M", "", "prefix", "live"), ("MM", "", "prefix", "live")],
        "echo_or_twice": [("M", "", "echo", "live"), ("MM", "", "live", "live")],
        "wrong_projection": [("M", "", "live", "live"), ("T", "", "alias", "live")],
    }
    result = {}
    for label, pair in pairs.items():
        histories = []
        for east, west, a, b in pair:
            histories.append({
                "actual": [east, west],
                "modes": [a, b],
                "truth": truth(east, west),
                "early": snapshot(east, west, (a, b), "early"),
                "review": snapshot(east, west, (a, b), "review"),
            })
        result[label] = histories
    return {"expected": [expectation()], "pairs": result}


def experiment() -> dict[str, str]:
    """Return all four evidence files as text, leaving the directory untouched."""
    pages = ["".join(p) for length in range(3) for p in product(CODES, repeat=length)]
    matrix, decisions, changes = Counter(), Counter(), Counter()
    groups = list(product(MODES, repeat=2))
    total = ("all", "all")
    for modes in groups:
        for east, west in product(pages, repeat=2):
            actual = truth(east, west)
            first = None
            for phase in ROUNDS:
                view = snapshot(east, west, modes, phase)
                verdicts = policies(view, first)
                for group in (modes, total):
                    matrix[group, phase, actual, view["status"]] += 1
                    for policy, passed in verdicts.items():
                        decisions[group, phase, policy, actual == "verified", passed] += 1
                    if first is not None:
                        changes[group, actual, first["status"], view["status"]] += 1
                first = view

    counts = ["east,west,phase,policy,positive,negative,true_pass,false_stop,false_pass,true_hold"]
    grid = ["east,west,phase,truth,unknown,verified,conflict"]
    transitions = ["east,west,truth,early,review,count"]
    for group in groups + [total]:
        for phase in ROUNDS:
            for actual in STATES:
                values = [matrix[group, phase, actual, status] for status in STATES]
                grid.append(",".join((*group, phase, actual, *map(str, values))))
            names = POLICIES if phase == "early" else POLICIES + ("stable_pages",)
            for policy in names:
                tp, fn, fp, tn = [
                    decisions[group, phase, policy, good, passed]
                    for good in (True, False) for passed in (True, False)
                ]
                values = (tp + fn, fp + tn, tp, fn, fp, tn)
                counts.append(",".join((*group, phase, policy, *map(str, values))))
        for tags in product(STATES, repeat=3):
            transitions.append(",".join((*group, *tags, str(changes[(group, *tags)]))))
    return {
        "comparison.csv": "\n".join(counts) + "\n",
        "matrix.csv": "\n".join(grid) + "\n",
        "transitions.csv": "\n".join(transitions) + "\n",
        "witnesses.json": json.dumps(cases(), ensure_ascii=True, indent=2) + "\n",
    }


if __name__ == "__main__":
    print(experiment()["comparison.csv"], end="")
