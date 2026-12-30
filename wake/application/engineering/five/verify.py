"""Read-only offline checks. Measured races are inputs, never silently sampled again."""

import argparse
import hashlib
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import check_hidden
import check_new
import claims
import hidden
import check_race
import grading
import reference as ref
import test_unfinished

ROOT = Path(__file__).resolve().parent
TEST = unittest.TestCase()
COMPACT = {"DEV", "HOLD", "FIELD"}
FIXED = {
    "ALIGN.json": "a9c24d19c24857ba4d2b53b1a44a44afbfeff7872c070402fb3d679aa62da1a6",
    "DEV.json": "94db457630eb10e2a2d6522a412f6bc42e584639383d40e6d3940f51a3cdcefe",
    "DEV_STATS.json": "324f44ac74e6bd2e81be54081e7fa4a980c771f146b93aea35d94ab62ecf78e3",
    "FIELD.json": "60b92845dbbb05197ceac7af92cf8316cfac7a79607529bd2a98df102f911af0",
    "FIELD_STATS.json": "447cc36d26654356123cb22758e2c13649b6873658f7bd766db1791b6d131094",
    "FORK.json": "e00d578d09ea5a87c750b5b3f7a61900eab67539dc2fedc1f866bfff4e368ce9",
    "GROUPS.json": "9431c6e58ac860520d9cd38e721537b87d50044b424ad3aa9ebeffe24251d068",
    "HIDDEN.json": "60af73ed2491bb2a0208c80e92b2eea297ebb664756efb4877c62d2483e2a7ca",
    "HISTORY.json": "d0a170d0d1080308e97f17b1404c9dc8baabc2dec0f92db6f05e5d5a90381f7b",
    "HOLD.json": "2205c3caff5a1a089fce6aa3f49438f129a6fa0db8ee74ad76d5cd02948c3fcf",
    "HOLD_STATS.json": "9abae2407090eaecfe74c19650d3aebc4f0e7ecf3ff7251c88d5f58ffc20bfa9",
    "RACES.json": "17783c5d3a88cc3c0703f0ee36ec3910b9557c6146756604c05882418e8efeb1",
    "STEPS.json": "a0565a7e6f111e8060497b4190816525b48ac7b032d0f578e1bce63daf85920f",
    "check_hidden.py": "7225251c231531f2892d8638a1fa68860f1f59eb48801283a4a366e562fb8c78",
    "check_new.py": "ca711bd766b7aaa5872d0f25327fca5cf395526b0675cda33be4ed96b3eaa11d",
    "check_race.py": "a3001d622a7d9b82aa3addd12b4bfe3937442ee56381a3aa065d2d164ade4a48",
    "claims.py": "7038789db16d4362a8325d1f5ed8bb20e0ede27c61bf066f3d00dbe52f5bd4b3",
    "grading.py": "d555ce5f50e0bac491c755fb2df7842d52daf31f6185abb2101cb5df24981927",
    "hidden.py": "a84cd9ac7021a4bedff71550ab6d091e9ea3c0a73a64b0bdc4f14afc888c241e",
    "localrule.py": "eaf7ab0ce79e82b079715b8d9ad36985f7c4d1c75b1dee4a61074a1cfa3e52d6",
    "machine.py": "fc73736e2082a95e2c47d0a9b422617f6872b608160967ab49554148eb9d840b",
    "ordered.py": "2d44f03ececf6fb5214f318b9d9965f7b5f31eafaeefd4d15991c13bc6e5caa8",
    "racing.py": "e5e8eb1917f47317d57e7db06421e53d2fc75e1be3a396bf93805113662883bb",
    "reference.py": "86098c9a8a502470fd4a29041e4371909e4aa520abfc98322bb2b4221404a903",
    "runs.py": "c5840914416cff966226b0f0a66c0415b7b5d65841b49b4227c731f4ea92b50f",
    "test_unfinished.py": "a2d1c5c8704951c1cf4b27e852a4854af03f3bde6b628f9e451d1756b3fc1436",
    "transfer.py": "ecea2641af6270cff03bc86097770d37a6793a0532036b43f320bb96f26b4b3d",
    "unfinished.py": "cfe4bc08f32e80c270d7fcdfeb68951773957eb9a092fbf43fcfaed649cd99c4",
    "variants.py": "972aa703bfc148495fc57ad78bd12517e61810ee561cafb7fe108003f3ff9816"
}


def check(name, value):
    opts = {"separators": (",", ":")} if name in COMPACT else {"indent": 2}
    raw = (json.dumps(value, sort_keys=True, **opts) + "\n").encode()
    if raw != (ROOT / (name + ".json")).read_bytes():
        raise ValueError("mismatch in " + name)


def read(name):
    data = json.loads((ROOT / (name + ".json")).read_bytes())
    check(name, data)
    return data


def module_tests():
    log = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_unfinished)
    result = unittest.TextTestRunner(stream=log).run(suite)
    if result.testsRun != 12 or not result.wasSuccessful() or result.skipped:
        raise RuntimeError(log.getvalue())
    TEST.assertEqual(test_unfinished.small_grid(), (635, 44725))
    with TemporaryDirectory() as stage:
        folder = Path(stage)
        package = folder / "corework"
        package.mkdir()
        (package / "__init__.py").touch()
        (package / "unfinished.py").write_bytes((ROOT / "unfinished.py").read_bytes())
        tests = (ROOT / "test_unfinished.py").read_bytes()
        source = b"from unfinished import bounds"
        TEST.assertEqual(tests.count(source), 1)
        (folder / "test_unfinished.py").write_bytes(
            tests.replace(source, b"from corework.unfinished import bounds"))
        cmd = [sys.executable, "-B", "-O", "-S", "-E", "-W", "error",
               "-m", "unittest", "-q", "test_unfinished"]
        proc = subprocess.run(cmd, cwd=folder, capture_output=True, timeout=120)
        TEST.assertEqual(proc.returncode, 0, proc.stderr)
        TEST.assertIn(b"Ran 12 tests", proc.stderr)
        TEST.assertEqual((ROOT / "unfinished.py").read_bytes(), (package / "unfinished.py").read_bytes())
    print("PASS module and package, 12 tests each, 45360 cases (635 accepted)", flush=True)


def count_items(records):
    return sum(2*len(r["case"][1])*len(r["arms"]) for r in records)


def offline():
    for filename, expected in FIXED.items():
        actual = hashlib.sha256((ROOT / filename).read_bytes()).hexdigest()
        if expected != actual:
            raise ValueError("frozen content changed in " + filename)
    module_tests()
    dev, first = read("DEV"), read("DEV_STATS")
    ref.development(dev, first)
    check("DEV_STATS", grading.summarize(dev, ["recent"]))
    TEST.assertEqual(count_items(dev), 64512)
    print("PASS development, 384 cases and 64512 paired jobs", flush=True)
    hold, second = read("HOLD"), read("HOLD_STATS")
    forks = read("FORK")
    check_new.check(hold, second, read("GROUPS"), forks)
    check("HOLD_STATS", grading.summarize(hold, list(check_new.ALL)))
    TEST.assertEqual(count_items(hold), 608256)
    print("PASS held-out, 864 cases and 608256 paired jobs, plus 12 two-way forks", flush=True)
    races, field = read("RACES"), read("FIELD")
    third, alignment = read("FIELD_STATS"), read("ALIGN")
    steps, history = read("STEPS"), read("HISTORY")
    counts = check_race.third(races, field, third, alignment, steps, history)
    TEST.assertEqual((counts["first_0"], counts["first_1"], counts["unique"]), (133, 123, 10))
    TEST.assertEqual((counts["busy_5"], counts["busy_517"]), (187, 69))
    check("FIELD_STATS", grading.summarize(field, list(check_new.MAIN)))
    TEST.assertEqual(count_items(field), 221184)
    print("PASS 256 measured races, 576 reuse cases and 221184 paired jobs", flush=True)
    for name in check_new.MAIN:
        TEST.assertEqual(alignment[name]["grid"]["count"], 9216)
        for timeline, audit in zip(steps[name]["segments"], history[name]["segments"]):
            TEST.assertEqual(timeline["jobs"], 4608)
            TEST.assertEqual(timeline["jobs"], audit["jobs"])
            TEST.assertEqual(timeline["regret"], audit["excess"])
            TEST.assertEqual(timeline["costly_wait"]+timeline["missed_wait"], audit["errors"])
    print("PASS all 18432 comparisons, fixed-history bounds, lag and interventions", flush=True)
    conclusions = read("HIDDEN")
    check_hidden.verify(field, conclusions)
    check("HIDDEN", hidden.inspect(field))
    claims.development(dev, first)
    claims.holdout(hold, second, forks)
    claims.fieldwork(races, field, third, alignment, steps, history, conclusions)
    for group, count in [(dev, 336), (hold, 1920), (field, 900)]:
        TEST.assertEqual(sum(v is not None for e in group for v in e["edits"].values()), count)
    print("PASS recorded results, witnesses and compatible counterfactual bounds", flush=True)
    return dev, hold, field, forks


def exercise(mode, dev, hold, field, forks):
    """Optional new controlled database work, always using the frozen inputs."""
    import machine
    import runs
    import transfer
    import variants

    def execute(blocks, policies, indices):
        chosen = range(len(blocks)) if mode == "all" else sorted(set(indices))
        for i in chosen:
            again = runs.run_block(db, workers, blocks[i]["case"], policies)
            ref.same(again, blocks[i])
        return len(chosen)

    with machine.workplace() as (db, workers):
        done = execute(dev, runs.ORIGINAL, [18, 22, 146, 274])
        done += execute(hold, variants.ALL, [4, 10, 30, 154, 298, 586])
        done += execute(field, variants.MAIN, [36*i for i in range(16)])
    ref.same(transfer.fork(), forks)
    print("PASS process replay of", done, "full case blocks and all forks", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", choices=("sample", "all"), help="also redo controlled transactions")
    options = parser.parse_args()
    archive = offline()
    if options.jobs:
        exercise(options.jobs, *archive)
    print("VERIFIED")


if __name__ == "__main__":
    main()
