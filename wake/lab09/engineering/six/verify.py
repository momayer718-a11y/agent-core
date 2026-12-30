"""Read-only offline reconstruction of this entire synthetic stage."""

import ast
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
import unittest
from xml.etree import ElementTree

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError("keep assertions enabled for the audit")

MANIFEST = "SHA256SUMS.txt"


def inventory():
    manifest = Path(MANIFEST)
    if not manifest.is_file() or manifest.is_symlink():
        raise ValueError("missing inventory")
    items = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ")
        if (name in items or name == MANIFEST or not re.fullmatch(r"[a-zA-Z0-9_-]+\.[a-z0-9]+", name)
                or not re.fullmatch("[0-9a-f]{64}", digest)):
            raise ValueError("invalid inventory")
        f = Path(name)
        if f.is_symlink() or not f.is_file() or sha256(f.read_bytes()).hexdigest() != digest:
            raise ValueError("missing or changed: "+name)
        items[name] = digest
    actual = {p.name for p in Path(".").iterdir() if p.is_file() and not p.name.startswith(".")}
    if set(items) | {MANIFEST} != actual or len(items) != 91:
        raise ValueError("unexpected files")
    return items


def metadata():
    n = 0
    for path in Path(".").glob("*.md"):
        for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            assert link == Path(link).name and Path(link).is_file(), (path, link)
            n += 1
    for path in Path(".").glob("*.py"):
        ast.parse(path.read_text(encoding="utf-8"), feature_version=(3, 11))
    for path in Path(".").glob("*.svg"):
        root = ElementTree.parse(path).getroot()
        assert root.tag.endswith("}svg")
        for node in root.iter():
            assert node.tag.split("}")[-1] in ("svg", "g", "desc", "title", "text", "line", "rect")
            assert not any(k.endswith("href") or k.startswith("on") for k in node.attrib)
    return n


def rows(name):
    with Path(name+".csv").open(encoding="ascii", newline="") as f:
        return list(csv.DictReader(f))


def table(name, fields):
    data = rows(name)
    result = {tuple(r[f] for f in fields.split()): r for r in data}
    assert len(result) == len(data)
    return result


def check(row, names, values):
    got = tuple(int(row[f]) for f in names.split())
    assert got == values, (names, got, values)


def engineering():
    import test_splitlog

    suite = unittest.defaultTestLoader.loadTestsFromModule(test_splitlog)
    verdict = unittest.TestResult()
    suite.run(verdict)
    if not verdict.wasSuccessful() or verdict.skipped or verdict.testsRun != 15:
        raise RuntimeError((verdict.errors, verdict.failures, verdict.skipped))
    data = json.loads(Path("receipts.json").read_bytes())
    check(data["counts"], "inputs valid order duplicate inclusive by_value wait_as_time "
          "by_job global_key prefix",
          (262564, 114164, 129600, 18800, 42600, 27188, 30352, 62400, 17520, 106540))
    full = rows("projection")
    assert len(full) == 16
    for field, value in data["counts"].items():
        assert sum(int(row[field]) for row in full) == value
    records = data["reopens"]["reads"]
    assert len(records) == 14
    assert records[4]["view"] == records[7]["view"] == {"actions": [0, 1], "returned": None}
    assert records[8]["view"] == {"actions": [0, 1], "returned": [True, False]}
    print("Engineering: 15 tests, 262564 combinations, 14 independent process reads", flush=True)


def settlement(mapping):
    for r in mapping.values():
        net = int(r["net"])
        after = int(r["totalW"])+int(r["totalP"])
        assert after == sum(int(r[f]) for f in ("wait", "queue", "service"))
        assert net == int(r["baseW"])+int(r["baseP"])-after
        assert net == int(r["saved"])-int(r["lost"])


def primary(stage):
    dev = stage == "dev"
    base = table(stage+"_scores", "wire scope method against")
    settlement(base)
    pairs = table(stage+"_exposure", "method group")
    groups = table(stage+"_keys", "group")
    n = 200 if dev else 2312
    for wire in ("shared", "split"):
        check(base[wire, "warm", "keep", "direct"], "runs both cleanBoth net", (n, n, n, n*12))
    for rule, good, amount, errors, cost, before, induced in (
        ("one", 180, 1060, 86, 504, 126, 54), ("two", 160, 480, 22, 96, 152, 22)
    ) if dev else (
        ("one", 2244, 40460, 546, 2816, 1980, 264), ("two", 2244, 20400, 86, 392, 2158, 86)
    ):
        for scope in ("all", "body"):
            check(base["split", scope, rule, "keep"], "runs betterW_sameP slower net both",
                  (n, good, 0, amount, 0))
            check(base["shared", scope, rule, "keep"], "runs harmed saved net", (n, errors, 0, -cost))
        check(pairs[rule, "all"], "before_stop active_only stopped_shared", (before, induced, errors))
    check(groups["all",], "moments split_keys certain_split_keys unsafe_at_same_history min_wrong",
          (3200, 57, 0, 1600, 712) if dev else (106352, 477, 0, 53176, 16688))
    check(base["shared", "body", "keep", "plain"], "harmed net",
          (154, -1680) if dev else (2158, -27600))
    check(pairs["two", "nonmultiple"], "runs stopped_shared", (88, 0) if dev else (1488, 0))
    print(stage, "paired schedules checked:", n, "per wiring", flush=True)


def recovery(stage):
    dev = stage == "dev"
    scores = table("rejoin_"+stage+"_scores", "band scope method against")
    events = table("rejoin_"+stage+"_events", "band method")
    settlement(scores)
    check(events["rejoined", "lock"], "runs never pre at post first_jam second protected "
          "extra_between clean_protected",
          (3168, 1670, 888, 264, 346, 1338, 904, 904, 160, 744) if dev else
          (23750, 11912, 9150, 1200, 1488, 11446, 9818, 9818, 1320, 8498))
    check(events["rejoined", "type"], "protected extra_between", (748, 0) if dev else (9402, 0))
    check(events["ready", "lock"], "runs hint visible",
          (888, 738, 526) if dev else (9150, 8758, 7558))
    check(events["rejoined", "mask_type"], "lost_second", (748,) if dev else (9402,))
    check(scores["rejoined", "all", "type", "lock"], "both cleanBoth harmed net",
          (390, 382, 278, 2020) if dev else (5408, 5216, 1506, 38832))
    check(scores["rejoined", "all", "type", "keep"], "both harmed net_hurt",
          (224, 872, 66) if dev else (1552, 5372, 1940))
    check(scores["sync", "all", "type", "lock"], "harmed", (44,) if dev else (238,))
    check(scores["peer_normal", "all", "type", "lock"], "cleanBoth harmed", (38, 0) if dev else (212, 0))
    print(stage, "reconnection cuts and secondary collisions checked", flush=True)


def transfer_totals(stage):
    dev = stage == "dev"
    prefix = "transfer_"+stage+"_"
    data = table(prefix+"scores", "wire group scope method")
    events = table(prefix+"events", "wire group method")
    rules = table(prefix+"law", "method group")
    settlement(data)
    fwd = data["rejoin", "all", "all", "forward"]
    check(fwd, "runs both cleanBoth harmed net net_hurt",
          (512, 108, 88, 66, 330, 0) if dev else (8192, 2496, 1824, 976, 8106, 28))
    check(data["rejoin", "spaced", "all", "forward"], "runs cleanBoth harmed slower",
          (128, 18, 0, 0) if dev else (882, 128, 0, 0))
    check(data["rejoin", "spaced", "all", "reverse"], "both harmed",
          (26, 46) if dev else (212, 436))
    for rule, ratio in (("forward", 3), ("reverse", -2)):
        detail = events["rejoin", "all", rule]
        check(detail, "none early ordinary terminal changed",
              (32, 240, 240, 32, 176) if dev else (128, 4032, 4032, 128, 3648))
        assert int(detail["moves"])*ratio == 2*int(rules[rule, "all"]["net"])
        assert int(events["stay", "all", rule]["changed"]) == 0
        assert int(events["rejoin", "all", "mask_"+rule]["changed"]) == 0
    for r in rules.values():
        check(r, "wrong_list wrong_sum", (0, 0))
    print(stage, "direction and cost of every transfer checked", flush=True)


def main():
    os.chdir(Path(__file__).resolve().parent)
    files = inventory()
    print("Inventory:", len(files), "digests and", metadata(), "links", flush=True)
    rebuilt = set()

    def compare(payload):
        for name, value in payload.items():
            if name in rebuilt or name not in files or value.encode("utf-8") != Path(name).read_bytes():
                raise ValueError("replay mismatch: "+name)
            rebuilt.add(name)

    import check_splitlog
    compare(check_splitlog.outputs())
    engineering()
    import study
    import audit
    import shadow
    import check_signals
    import ledger
    import rejoin
    import check_rejoin
    import opportunities
    import transfer
    import check_transfer
    import costs
    import figures

    def clear():
        for cached in (ledger.score, ledger.bill, audit.price, audit.decode):
            cached.cache_clear()

    for stage in ("dev", "test"):
        compare(study.outputs(stage))
        compare(audit.run(stage))
        compare(shadow.outputs(stage))
        check_signals.run(stage)
        primary(stage)
        clear()
    for stage in ("dev", "test"):
        compare(rejoin.outputs(stage))
        print(stage, "reconnection data rebuilt, checking independent calendar", flush=True)
        clear()
        compare(check_rejoin.run(stage))
        recovery(stage)
        clear()
    compare(opportunities.outputs())
    for stage in ("dev", "test"):
        compare(transfer.outputs(stage))
        clear()
        compare(check_transfer.run(stage))
        compare(costs.outputs(stage))
        transfer_totals(stage)
        clear()
    compare(figures.outputs())
    assert len(rebuilt) == 58
    assert rebuilt == {name for name in files if Path(name).suffix in (".csv", ".json", ".svg")}
    assert inventory() == files
    print("PASS", len(rebuilt), "files rebuilt in memory. Inputs unchanged.")


if __name__ == "__main__":
    main()
