"""Offline, read-only, single-process reproduction and independent audit."""
import contextlib
import io
import json
from pathlib import Path
import re
import sys

if not __debug__:
    raise RuntimeError("Run with assertions enabled")
sys.dont_write_bytecode = True

import audit
import controls
import figure
import join
import paths
import renewal
import single
import totals
import vents

HERE = Path(__file__).resolve().parent


def regenerate(module, name):
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        module.main()
    raw = output.getvalue().encode("utf-8")
    assert raw == (HERE / name).read_bytes(), name
    print("matched", name, len(raw), "bytes", flush=True)


def check_files():
    for path in HERE.glob("*.md"):
        for target in re.findall(r"\]\(([^()]+)\)", path.read_text()):
            assert Path(target).name == target and (HERE/target).is_file(), target
    start = (HERE/"partial.jsonl").read_bytes()
    assert start == (HERE/"join.jsonl").read_bytes().splitlines(keepends=True)[0]
    stem = ["single","vents","join"]
    results = [json.loads((HERE/(s+".jsonl")).read_text().splitlines()[-1]) for s in stem]
    assert [r["n"]["total"] for r in results] == [294240,1999584,1156416]
    assert [r["n"]["once"] for r in results] == [24872,195144,129412]
    assert [r["n"].get("forever",0) for r in results] == [0,0,1640]
    groups = {d["group"]:d for d in map(json.loads,(HERE/"totals.jsonl").read_text().splitlines())}
    assert groups["all"]["pick"] == [3,2,3,1,1,4]
    assert [groups[k]["n"]["starts"] for k in ("all","permanent","clean","clean_strict")] == [
        6588,1137,37,17]
    assert groups["clean"]["n"]["need_one"] == 37
    cases = [json.loads(s) for s in (HERE/"renewal.jsonl").read_text().splitlines()]
    assert len(cases) == 38 and sum(r["renew"] for r in cases[:-1]) == 5
    assert cases[-1]["all"]["penult_reversal"] == 19


def main():
    check_files()
    for module, filename in [(single,"single.jsonl"), (vents,"vents.jsonl"),
                             (join,"join.jsonl"), (controls,"controls.tsv"),
                             (totals,"totals.jsonl"), (renewal,"renewal.jsonl"),
                             (paths,"paths.txt"), (figure,"readout.svg")]:
        regenerate(module,filename)
    print("checking inverse segments and all counterfactuals",flush=True)
    regenerate(audit,"audit.txt")
    print("OK")


if __name__ == "__main__":
    main()
