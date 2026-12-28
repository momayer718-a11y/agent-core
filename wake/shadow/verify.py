"""Recreate every scored row and the extra sequence in fresh local storage."""
from replay import base, json, python, run, score, sp, sys, Path, cases

root = Path(sys.argv[1]).resolve()
root.mkdir()
rows = []
for group in "CSHT":
    result = run(group, root / group)
    assert result == json.loads((base / (group + ".json")).read_text())
    rows.extend(result["rows"])
assert len(rows) == len(cases) and set(cases) == set(json.loads((base / "truth.json").read_text()))
for name in ("call.json", "view.json"):
    assert (root / "C/C1" / name).read_bytes() == (root / "H/H4" / name).read_bytes()
seq = json.loads(sp.check_output(python + [base / "timeline.py", root / "series"]))
assert seq == json.loads((base / "sequence.json").read_text())
summary = json.loads((base / "summary.json").read_text())
assert summary["counts"] == score(rows) and summary["n"] == len(rows)
print(len(rows), score(rows), len(seq))
