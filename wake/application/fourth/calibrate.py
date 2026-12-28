"""Separate fixtures and hand-calculated expectations, not scored histories."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from measure import metrics
from station import boot, execute, histories, ledger, local_view, material, require, STAGES


def calibrate(base):
    universe = set(histories(19))
    expected = {(a+b+c, f"{v:03b}") for a in "ABC" for b in "ABC" for c in "ABC"
                if len({a, b, c}) == 3 for v in range(8)}
    require(universe == expected and len(universe) == 48, "coverage")
    for seed in [*STAGES.values(), 307, 401]:
        require(set(histories(seed)) == universe and len(histories(seed)) == 48, "permutation")
    for book, floor in universe:
        empty = sorted(book[i] for i in range(3) if floor[i] == "0")
        tags = {"T%d" % i: book[i] for i in range(3) if floor[i] == "1"}
        for stage in STAGES:
            oracle = {} if stage == "N" else tags.copy()
            if stage in ("MT", "LMT"):
                oracle["M"] = book
            if stage == "LMT":
                oracle["L"] = "".join(empty)
            require(material(stage, book, floor) == oracle, "visibility")
    views, truth = [], []
    for book in ("ABC", "BAC"):
        root = boot(base, book, "100", "N")
        views.append([local_view(root), "100", material("N", book, "100")])
        truth.append(ledger(root / "receiver"))
    require(views[0] == views[1] and truth == [
        [["initial", "B"], ["initial", "C"]], [["initial", "A"], ["initial", "C"]]
    ], "indistinguishable pair")
    controls = {}
    for mode, seq in {"tx": "BCA", "key": "BCA", "blind": "BCABC",
                      "drop": "BC", "late": "BCAA"}.items():
        requests = "A" if mode in ("drop", "late") else "ABC"
        got = execute(base, "ABC", "100", mode, requests)
        require("".join(r[1] for r in got) == seq, mode)
        counts = metrics([], "RCC" if len(requests) == 1 else "RRR", requests, got)
        require(counts["repeated"] == (1 if mode == "late" else 0 if mode == "drop" else 2),
                "attempts")
        require(counts["extra"] == {"blind": 2, "late": 1}.get(mode, 0), "extras")
        require(counts["missing"] == int(mode == "drop"), "short")
        require(counts["cost"] == 2 * len(requests), "price")
        controls[mode] = seq
    sample = metrics([["T0", "A"], ["T1", "B"]], "RRC", "AB",
                     [["initial", "C"], ["retry", "A"], ["retry", "B"]])
    require(sample["cost"] == 10 and sample["resolved"] == 1, "full budget")
    return dict(histories=48, views_checked=192, visible=views[0], hidden=truth,
                deliveries=controls, full_budget=sample["cost"])


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(calibrate(Path(tmp)), sort_keys=True, indent=2))
