"""Run a pre-request check ahead of the real, unchanged offline compare command."""

import json
import subprocess
import sys
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from corework.learner import fit
from corework.watchbook import inspect_book, open_book, record

HERE = Path(__file__).resolve().parent
SOURCES = {"red": "d2", "blue": "d4", "green": "d1", "grey": "d3"}
CASES = ("cycle3", "cycle4", "cycle5", "normal", "brief", "duplicate", "spacing")
ORDERS = (301, 302)


def order(seed):
    rng = Random(seed)
    for _ in range(6):
        keys = list(SOURCES)
        rng.shuffle(keys)
        yield from keys


class Desk:
    def __init__(self, folder):
        self.files = {q: folder / k for q, k in SOURCES.items()}
        self.uses = dict.fromkeys(SOURCES, 0)
        for p in self.files.values():
            p.write_bytes(b"[]")

    def panel(self):
        return {f.name: f.stat().st_size for f in self.files.values()}

    def job(self, q, mode):
        f = self.files[q]
        rows = json.loads(f.read_bytes())
        self.uses[q] += 1
        n = self.uses[q]
        period = int(mode[-1]) if mode.startswith("cycle") else 4
        size = {"brief": 4}.get(mode, 3)
        if not mode.startswith("cycle") and len(rows) >= size:
            rows = []
        slot = (n - 1) % period
        if mode == "duplicate" and n == 2:
            slot = 0
        rows.append(
            {"run": f"job{slot}", "inputs": {"item": f"i{n}"}, "output": "ready"}
        )
        style = {"indent": 2} if mode == "spacing" else {"separators": (",", ":")}
        f.write_bytes(json.dumps(rows, **style).encode())
        response = subprocess.run(
            [sys.executable, "-B", "-m", "corework", "compare", str(f)],
            text=True,
            capture_output=True,
            check=False,
            timeout=30,
        )
        if response.returncode == 0:
            reply = json.loads(response.stdout)
            assert reply["advisory"] is True
            parsed = reply["observed"]
            assert (
                not response.stderr
                and parsed["runs"] == len(rows)
                and not parsed["contradictions"]
            )
            return "accepted"
        assert response.returncode == 2 and not response.stdout
        assert "duplicate run" in response.stderr
        return "rejected"


def train(folder):
    desk = Desk(folder)
    frames = [{"tick": 0, "query": None, "values": desk.panel()}]
    old = []
    for i, q in enumerate(order(300), 1):
        status = desk.job(q, "normal")
        assert status == "accepted"
        old.append([q, status])
        frames.append({"tick": i, "query": q, "values": desk.panel()})
    return fit(
        [{"run": "first", "steps": old[:12]}, {"run": "second", "steps": old[12:]}],
        depth=0,
    ), {"samples": frames}


def trial(folder, reference, table, mode, target, seed):
    desk = Desk(folder)
    book = folder / "book"
    opened = open_book(book, table, reference)
    checkpoint = opened["checkpoint"]
    workload = order(seed)
    actual = []
    predicted = []
    for t in range(1, 25):
        panel = [
            {"tick": t - 1, "seen": t - 1, "source": k, "value": v}
            for k, v in desk.panel().items()
        ]
        prep = record(book, checkpoint, {"op": "prepare", "tick": t, "records": panel})
        # No application request has been obtained for this tick yet.
        q = next(workload)
        pick = {r["query"]: r["state"] for r in prep["frame"]["rows"]}
        name = f"t{t}"
        issue = record(
            book, prep["checkpoint"], {"op": "advise", "id": name, "query": q}
        )
        assert (
            issue["event"]["proposal"] == "accepted"
            and issue["status"]["state"] == pick[q]
        )
        assert (
            issue["prepared_at"] == prep["checkpoint"]
            and not issue["execution_authorized"]
        )
        assert "unknown" not in pick.values()
        checkpoint = issue["checkpoint"]
        predicted.append((name, q, pick[q] == "hold"))
        actual.append(desk.job(q, mode if q == target else "normal"))
    prior = inspect_book(book, check=opened["checkpoint"])
    assert (
        prior["score"]["pending"] == 24
        and prior["first_error"]["verdict"] == "unresolved"
    )
    for j, result in enumerate(actual, 1):
        answer = record(
            book,
            checkpoint,
            {"op": "feedback", "tick": 25, "id": f"t{j}", "outcome": result},
        )
        checkpoint = answer["checkpoint"]
    done = inspect_book(book, check=checkpoint)
    assert prior["receipts"] == done["receipts"][:49] and done["seq"] == 73
    rows = done["decisions"]
    assert [(row["id"], row["query"], row["hold"]) for row in rows] == predicted
    assert [r["outcome"] for r in rows] == actual
    score = done["score"]
    assert score["unanswered"] == score["pending"] == 0
    return {
        "sessions": 1,
        "calls": len(actual),
        "first": int(bool(score["first"])),
        "flagged": int(done["first_error"]["verdict"] == "flagged"),
        "rejected": score["wrong"],
        "remaining": score["wrong"] - score["saved"],
        "false_holds": score["cost"],
        "other_holds": sum(h and k != target for _, k, h in predicted),
    }


def run():
    with TemporaryDirectory() as tmp:
        table, normal = train(Path(tmp))
    data = {}
    for case in CASES:
        sums = {}
        for q in SOURCES:
            for seed in ORDERS:
                with TemporaryDirectory() as tmp:
                    counts = trial(Path(tmp), normal, table, case, q, seed)
                for k, v in counts.items():
                    sums[k] = sums.get(k, 0) + v
        print(case, sums, file=sys.stderr, flush=True)
        data[case] = sums
    actual = {
        "all_rows": sum(v["calls"] for v in data.values()) == 1344,
        "prior_alert": data["cycle4"]["flagged"] == data["cycle5"]["flagged"] == 8,
        "no_lead": data["cycle3"]["flagged"] == data["duplicate"]["flagged"] == 0,
        "unchanged": data["normal"]["false_holds"] == 0,
        "harmless_delay": data["brief"]["false_holds"] > 0,
        "other_sites": sum(v["other_holds"] for v in data.values()) == 0,
    }
    return {"training_calls": 24, "data": data, "predictions": actual}


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("Use pilot.py or pilot.py --check")
    summary = run()
    if sys.argv[1:]:
        assert summary == json.loads((HERE / "matrix.json").read_bytes())
        print(
            "All 1,368 command outcomes and prior decisions match the published counts"
        )
    else:
        print(json.dumps(summary, sort_keys=True, indent=2))
