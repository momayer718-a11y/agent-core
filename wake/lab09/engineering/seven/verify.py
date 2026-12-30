"""Read-only offline reconstruction of this entire synthetic stage."""

import ast
import gc
import csv
from collections import Counter
from io import StringIO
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
    if set(items) | {MANIFEST} != actual or len(items) != 52:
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


def compare(produced, rebuilt):
    for name, text in produced.items():
        if name in rebuilt or Path(name).read_bytes() != text.encode("utf-8"):
            raise ValueError("reconstruction differs: " + name)
        rebuilt.add(name)


def engineering(rebuilt):
    import check_casepool
    import test_casepool

    suite = unittest.defaultTestLoader.loadTestsFromModule(test_casepool)
    outcome = unittest.TextTestRunner(verbosity=0).run(suite)
    assert outcome.testsRun == 14 and not outcome.skipped and outcome.wasSuccessful()
    data = check_casepool.outputs()
    compare(data, rebuilt)
    r = json.loads(data["casepool.json"])
    assert sum(t["valid"] for t in r["grid"]) == 227776
    assert sum(t["duplicate"] for t in r["grid"]) == 746304
    assert r["large"] == 100000 and len(r["reopens"]["calls"]) == 6
    assert len(r["witnesses"]) == 5
    print("casepool: 14 tests, 974080 grid cases, 100000 rows, 6 reopens", flush=True)


def clear_cache():
    import review
    import interleave
    interleave.judge.cache_clear()
    review.keys.cache_clear()
    review.table.cache_clear()
    gc.collect()


def short(rebuilt):
    import field
    import short_audit
    from replay import replay

    # The common opening is produced only once.
    opening = None
    for length, total, hits, missed, bound, repeat in (
            (6, 24576, 4614, 44922, 19170, 12),
            (8, 393216, 140154, 1041030, 351504, 1734)):
        data = field.outputs(length)
        compare(data, rebuilt)
        if opening is None:
            opening = data["opening.json"]
        else:
            data["opening.json"] = opening
        rec = short_audit.audit(data, length)
        t = json.loads(data[f"scores{length}.json"])
        b = json.loads(data[f"blind{length}.json"])
        assert rec["schedules"] == total and rec["controlled"] == hits
        assert (t["methods"]["consensus"]["miss"], t["methods"]["consensus"]["wrong"]) == (missed, 0)
        assert t["returns"]["back_then_hit"] == repeat and b["minimum_errors"] == bound
        assert t["methods"]["same"]["hit"] == t["methods"]["same"]["wrong"]
        assert t["methods"]["triple"]["wrong"] == {6: 0, 8: 672}[length]
        assert t["grid"]["first_miss"] + t["grid"]["no_need"] == total
        assert sum(t["returns"].values()) == hits
        assert all(sum(c.values()) == length * total for c in t["changes"].values())
        # Check the stated same-history examples against explicit local times.
        for w in b["examples"].values():
            word = w["word"]
            a, c = [replay(w[k], word)["items"] for k in ("need_zero", "need_one")]
            assert [(z["gap"], z["consensus"], z["duration"]) for z in a[:-1]] == [
                (z["gap"], z["consensus"], z["duration"]) for z in c[:-1]]
            assert a[-1]["gap"] == c[-1]["gap"] and a[-1]["b"] != c[-1]["b"]
        print("short", length, rec, flush=True)
        clear_cache()
    demo = replay("5678", "656565", turn=4)["items"][5:]
    assert [t["consensus"] for t in demo[3:]] == [0, 1, 0]
    assert demo[3]["drop"] == 1 and demo[3]["delta"]["C"] == 4
    demo = replay("5678", "88855555", turn=3)["items"][5:]
    assert all(t["delta"][k] == -1 for t in demo[3:] for k in "ABC")


def coverage(rebuilt, arm):
    import cover
    import cover_audit
    data = cover.outputs(arm)
    compare(data, rebuilt)
    rec = cover_audit.audit(data, arm)
    result = json.loads(data[f"coverage_{arm}.json"])
    good = result["3"]
    count = 480 if arm == "dev" else 768
    assert good["challenge"]["consensus"]["perfect"] == count
    assert good["probes"]["consensus"]["hit_101"] == count // 2
    assert good["seen"]["equal_suffix"] == count // 2
    assert all(good["edits"][k+"_worse"] == count//2 for k in ("book", "swap", "drop"))
    assert all(t["at_end"] for t in good["learned"])
    seq = ("1", "2", "3")
    assert [result[q]["challenge"]["consensus"]["perfect"] for q in seq] == (
        [13, 252, 480] if arm == "dev" else [6, 292, 768])
    assert [result[q]["entire"]["consensus"]["miss"] for q in seq] == (
        [2430, 4119, 5040] if arm == "dev" else [4440, 6832, 9152])
    if arm == "test":
        assert good["seen"]["unseen_mark_through_x"] == 768
        assert good["probes"]["triple"]["first_wrong"] == good["probes"]["triple"]["first_miss"] == 192
        assert good["challenge_fees"]["consensus"]["C"]["slower"] == 15712
    print("coverage", rec, flush=True)
    cover_audit.decide_before.cache_clear()
    clear_cache()


def expiry(rebuilt, arm):
    import expiry
    import expiry_audit
    data = expiry.outputs(arm)
    compare(data, rebuilt)
    rec = expiry_audit.audit(data, arm)
    result = json.loads(data[f"expiry_{arm}.json"])
    assert all(len(set(g.values())) == 1 for g in result["paired"].values())
    n = 96 if arm == "dev" else 192
    for mode, recs in result["physical"].items():
        assert recs["training_diff"] == 0 and recs["trials"] == n
        if mode != "stay":
            assert recs["first_long_wrong"] == recs["first_short_wrong"] == n
            assert recs["empty_all_later_x"] == recs["drop_rescue"] == n
        if mode.startswith("ttl"):
            assert recs["conflicting_trials"] == 0
            for k in ("point", "inner", "outer"):
                q = result["full"][mode]["actions"][k]
                assert q["short_miss"] == q["repeat"] == q["last_error"] == 0
        if mode == "once":
            assert recs["conflicting_trials"] == n
    first = [sum(v[p]["sweep"] for k, v in result["order"].items()
                 if k.startswith("ttl") and k.endswith(side))
             for side in ("asc", "desc") for p in ("inner", "outer")]
    assert first == ([366, 144, 140, 288] if arm == "dev" else [1312, 288, 384, 576])
    if arm == "test":
        limits = Counter((r["world"], r["g"], r["h"]) for r in
                         csv.DictReader(StringIO(data["bounds_test.csv"])) if r["episode"] == "15")
        assert all(limits["ttl"+str(k), str(k-1), str(k+5)] == n for k in (13, 19, 25, 31))
        assert limits["once", "36", "36"] == n
        finite = [v for k, v in result["full"].items() if k.startswith("ttl")]
        for name, errors, a, c in (("base", 16832, -392784, 399408),
                                    ("inner", 11616, -408504, 414984),
                                    ("outer", 10784, -411076, 417404)):
            assert sum(t["actions"][name][field] for t in finite for field in ("wrong", "miss")) == errors
            assert [sum(t["fees"][name][key]["delta"] for t in finite) for key in "ABC"] == [a, a, c]
    print("expiry", arm, rec, flush=True)
    expiry_audit.train.cache_clear()
    clear_cache()


def main():
    os.chdir(Path(__file__).resolve().parent)
    entries = inventory()
    print("inventory", len(entries)+1, "files, links", metadata(), flush=True)
    rebuilt = set()
    engineering(rebuilt)
    short(rebuilt)
    for arm in ("dev", "test"):
        coverage(rebuilt, arm)
    for arm in ("dev", "test"):
        expiry(rebuilt, arm)
    import figures
    compare(figures.outputs(), rebuilt)
    expected = {p for p in entries if p.endswith((".csv", ".json", ".svg"))}
    assert expected == rebuilt and len(rebuilt) == 25
    if inventory() != entries:
        raise ValueError("inventory changed during replay")
    print(f"PASS: rebuilt and compared {len(rebuilt)} data files and figure in total")


if __name__ == "__main__":
    main()
