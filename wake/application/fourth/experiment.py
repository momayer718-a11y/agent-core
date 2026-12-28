"""One finite study condition at a time. No data outside the synthetic task."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from bound import certify
from measure import metrics, totals
from solve import act, search
from station import STAGES, execute, histories, material, require

HERE = Path(__file__).resolve().parent
PREVIOUS = {"MT": "LMT", "T": "MT", "N": "T"}


def pack(group):
    # One path per line for inspection.
    sections = []
    for key, value in sorted(group.items()):
        if isinstance(value, list):
            text = "[\n" + ",\n".join(json.dumps(r, sort_keys=True) for r in value) + "\n]"
        else:
            text = json.dumps(value, indent=2, sort_keys=True)
        sections.append(json.dumps(key) + ": " + text)
    return ("{\n" + ",\n".join(sections) + "\n}\n").encode()


def load(stage):
    return json.loads((HERE / (stage.lower() + ".json")).read_bytes())


def play(base, stage, book, floor, program, budget, mode):
    materials = material(stage, book, floor)
    reads = []

    def read(key):
        answer = materials.get(key)
        reads.append([key, answer])
        return answer

    decision = act(program["tree"], read)
    requests = "".join(k for k, a in zip("ABC", decision, strict=True) if a == "R")
    if budget == 10:
        receipts = execute(base, book, floor, mode, requests)
    else:
        receipts = [["initial", n] for n, b in zip(book, floor) if b == "0"]
        receipts.extend(["retry", n] for n in requests)
    counts = metrics(reads, decision, requests, receipts)
    require(counts["cost"] <= budget, "overspend")
    return dict(book=book, floor=floor, budget=budget, reads=reads, decision=decision,
                requests=requests, receipts=receipts, metrics=counts)


def run_stage(base, stage, previous=None):
    order = histories(STAGES[stage])
    frozen = []
    if stage in PREVIOUS:
        require(previous["stage"] == PREVIOUS[stage], "wrong predecessor")
        for book, floor in order:
            old = previous["plans"][floor]["10"]
            frozen.append(play(base, stage, book, floor, old, 10, "frozen"))
    plans = {}
    for mask in (f"{v:03b}" for v in range(8)):
        plans[mask] = search(stage, mask)
        certify(stage, mask, plans[mask])
    rows = [play(base, stage, book, floor, plans[floor][str(b)], b, stage)
            for b in range(11) for book, floor in order]
    return dict(stage=stage, seed=STAGES[stage], plans=plans, paths=rows, frozen=frozen)


def overview(group):
    full = [r for r in group["paths"] if r["budget"] == 10]
    print("stage", group["stage"], "paths", len(group["paths"]), "frozen", totals(group["frozen"]))
    print("budget 10", totals(full))
    for n in range(4):
        rows = [r for r in full if r["floor"].count("1") == n]
        print(n, "occupied:", len(rows), "read sequences",
              sorted(set(" ".join(k for k, _ in r["reads"]) for r in rows)),
              "costs", sorted(set(r["metrics"]["cost"] for r in rows)))
    print("resolved at budgets 0..10",
          [sum(r["metrics"]["resolved"] for r in group["paths"] if r["budget"] == i)
           for i in range(11)])


if __name__ == "__main__":
    import sys
    label = sys.argv[1]
    prior = load(PREVIOUS[label]) if label in PREVIOUS else None
    with TemporaryDirectory() as tmp:
        data = run_stage(Path(tmp), label, prior)
        require(len(list(Path(tmp).iterdir())) == 48 + len(data["frozen"]), "site count")
    sys.stdout.buffer.write(pack(data))
