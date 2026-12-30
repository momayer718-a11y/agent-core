"""Replay the first paired disagreement in the moved store, preserving the 0.3 journal."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from corework.guard import profile
from corework.learner import fit
from corework.watchbook import inspect_book, open_book, record
from drift import changes, report
from study import observed, readings
from trial import exchange
from worlds import Machine, episodes, reference

HERE = Path(__file__).resolve().parent


def replay(book):
    case = json.loads((HERE / "bindings.json").read_bytes())["store"]["examples"][
        "_moved"
    ]
    seed = case["seed"]
    route = case["permutation"]
    assert seed == 40101 and route == [0, 1, 3, 2]
    live = Machine("store", seed)
    spare = Machine("store", seed)
    history = reference("store", seed)
    old = fit(episodes("store", seed), depth=0)
    pin = open_book(book, old, history, confirm_return=True)["checkpoint"]
    columns = profile(history)["groups"]
    translate = {q: q for q in columns}
    before = None
    panel = live.panel()
    previous = None
    log = []
    for t in range(1, 28):
        frame = record(
            book, pin, {"op": "prepare", "tick": t, "records": readings(panel, t - 1)}
        )
        raw = observed(frame["frame"])
        if before is not None:
            exchange(translate, previous, changes(columns, before, panel))
        fixed = sorted(q for q, v in raw.items() if v == "hold")
        moved = sorted(q for q, k in translate.items() if raw[k] == "hold")
        assert len(fixed) == len(moved)
        if t == 10:
            first = report(book, history, frame["checkpoint"])
            assert first["review"] == [
                {
                    "after_query": "q0",
                    "before": 10,
                    "moved_group": "q2",
                    "changed": ["r2"],
                }
            ]
        index = live.schedule.randrange(4)
        q = live.q[index]
        issue = record(
            book, frame["checkpoint"], {"op": "advise", "id": f"j{t}", "query": q}
        )
        pin = issue["checkpoint"]
        assert issue["event"]["proposal"] == "ready"
        assert issue["event"]["hold"] == (q in fixed)
        assert not issue["execution_authorized"]
        before, previous = panel, q
        _, y, panel = live.draw(index if t < live.onset else route[index], "wear")
        _, z, _ = spare.draw(index, "wear")
        log.append(
            {
                "step": t,
                "query": q,
                "fixed": fixed,
                "experiment": moved,
                "visible": y,
                "spare": z,
                "changes": {
                    k: [before[k], panel[k]]
                    for group in columns.values()
                    for k in group
                    if before[k] != panel[k]
                },
            }
        )
    final = report(book, history, pin)
    checked = inspect_book(book, check=pin)
    assert checked["score"]["pending"] == 27 and checked["seq"] == 55
    assert all(r["outcome"] is None for r in checked["decisions"])
    assert checked["checkpoint"] == pin == final["checkpoint"]
    assert [log[t - 1]["query"] for t in (9, 13, 15, 25, 27)] == [
        "q0",
        "q2",
        "q2",
        "q0",
        "q2",
    ]
    assert log[8]["changes"] == {"r2": [15, 9]}
    assert log[12]["changes"] == {"r8": [9, 14]} and log[14]["changes"] == {
        "r8": [14, 5]
    }
    assert all(
        (row["fixed"], row["experiment"]) == (["q0"], ["q2"]) for row in log[15:]
    )
    difference = next(r for r in log if r["visible"] != r["spare"])
    assert (
        difference["step"],
        difference["query"],
        difference["visible"],
        difference["spare"],
    ) == (case["tick"], case["query"], case["visible_line"], case["hidden_line"])
    assert (difference["query"] in difference["experiment"]) == case["held"]
    firsts = {
        k: next(r["step"] for r in log if r[k] != "ready") for k in ("visible", "spare")
    }
    assert firsts == {"visible": 27, "spare": 25}
    return {"first": firsts, "pending": 27, "log": log, "review": final["review"]}


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in ([], ["--json"]):
        raise SystemExit("Use example.py [--json]")
    with TemporaryDirectory() as tmp:
        data = replay(Path(tmp) / "book")
    if sys.argv[1:]:
        print(json.dumps(data, sort_keys=True, indent=2))
    else:
        print("同一段补给记录，两条可能的交货线。27 次工作均未向预警器提供结果。")
        print("第 9 项做 q0，归了组的仪表中只有原归 q2 的 r2 发生变化，从 15 降到 9。")
        print(
            "第 15 项做 q2，原归 q0 的 r8 从 14 降到 5。第 16 项前，原表提醒 q0，实验改为提醒 q2。"
        )
        print("第 25 项问 q0。若由另一条线交货，首次短缺，实验漏报。")
        print("第 27 项问 q2。若由装有仪表的线交货，首次短缺，实验提前标出。")
        print("同样的可见记录，交货结果相反。原记录只保留 0.3 的判断，重排只用于对照。")
