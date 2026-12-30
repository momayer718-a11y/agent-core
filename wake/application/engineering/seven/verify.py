"""Check the frozen study offline. Optional real work keeps the observed FIFO order fixed."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import adjacent
import audit
import check_adjacent
import conclusions
import coverage_cases
import direction
import evidence
import field_audit
import hold_audit
import neutral
import reuse
import study
import tally
import test_peermatch

HERE = Path(__file__).resolve().parent
T = unittest.TestCase()
PRETTY = {"FIFO"}
FIXED = {
    "DEV.json": "fc230b415e90e53fab1bbc41fba19d23abe6d4bca02013786b27f2ecec2d7261",
    "DEV_STATS.json": "0698bbce9f3984519d10e65d2191114465974da6c6a46cf42ad8c41a61c2a04d",
    "FIELD_A.json": "e8efdad0c2a142c3607f71c690d2b506b5d5a4d7eb7d1f517deb00850fc98f4f",
    "FIELD_B.json": "d4806016ae042849dd538db98d2de9586c458c0bfbbb341eab941270999069c5",
    "FIELD_PROOF.json": "f4fe46bbaa5ec0546f0825021453ad2c002276baaa24166f6174be1124d76f0d",
    "FIELD_STATS.json": "e17d26d4a9947c5550d12ab4748cc312ee8f8e0a96ff0d7f0db9396a186214ba",
    "FIFO.json": "081ec7e6570baad47bc8bcbf86263c016ad88a4d6c2adfd81e9fdeabb1ddce13",
    "HOLD.json": "6c167fa8ddaedbc381fe9ee3f49d4e7802bb488aab034f013799a6f8f2fa7a5e",
    "HOLD_PROOF.json": "ddb1042b0814df630b9baade59c87151651476e5448b753620ff06f3befff8a2",
    "HOLD_STATS.json": "06b12a70d1a826f29a4aa6c666baa6f4a7ff75775849063018325099a12bfa31",
    "PAIRS.json": "113af16f7a09597d579ec945ec36e38fc922a47ca683d346960a99237cc8c3d1",
    "SCOPE.json": "dee4860ee6ddb39f9a2e3b3844d73e6e93a4066d1c74d80ba7ab7681118f3b60",
    "adjacent.py": "e8b1542f599cc17134f72b6185164a656359cf66525c6bb5e3d97e7ad3ac1631",
    "audit.py": "897e2db50487a8087b9fc1c577573366afd34217cad2a5f1e9bf0ae39ce00c55",
    "check_adjacent.py": "5dc1c1f4f799f1948adb098f2c415fe3392bc4abea2944120aecc341e8fd9d22",
    "check_intake.py": "c57954b8419d40096c4a609d38e58c0c192608d0df4eed0447d5805cb3c0d2e0",
    "conclusions.py": "17abf5b0abd283df5ecca156aef106e5f43b2a6217aacbb40fc934d6df9bd09b",
    "coverage_cases.py": "4c711b66793314e9d0dd6fb0c23d013e1574a6decf9d368ecb639392c42a0ba7",
    "direction.py": "681547495bd9b1c1944447007b65aad60cf0532ab63ee603b4a49ba4e3be6ce9",
    "evidence.py": "87e62e9849b6d8487670c1018f8c02f5a16dba9bc3b7672f0e5123d360a7b04d",
    "field_audit.py": "02ec0753e195d041bace13f74e1ffd5d1f9e1465df8603597811af886d4b6672",
    "hold_audit.py": "57d4996421948286682d5a462f04834f515165aab70848f04b05cc93421d1dc3",
    "intake.py": "1f781001eea5d10ec2e250262279d29b06e5328810e6a6092ddb740be0909a7c",
    "learner.py": "dd1ae16bcd6c0b3624cf0da8fc25dcf7564abafde89635264c83538f88c8f686",
    "mill.py": "e200531db67e1656d0ed6a0646222099360a021eddadcb40498ae917dc4843ac",
    "neutral.py": "ce92b3b8bded0d8ce7df8e7daa4935271c3f1c0f51ee7045f8db88216b95b306",
    "peermatch.py": "34c59c982d480053a2832fd5555fcea9bbbdd3f68eb4ae9e4dd0af5f898e9483",
    "reuse.py": "9c26584330ba9bd4cf7dad46c09933ef2d80ea3c816dc9dc1124cc504ffe3f62",
    "study.py": "2aaae078c2cc1ce4e004d8013a07965e738fcecbb1895c6ec0c310dfda1a00d4",
    "tally.py": "1ac88eb7c1874ee9778f3944fcd188892f098def18a22510cf975e5af0de2d78",
    "test_peermatch.py": "2a52d78d59c962b59b36ad5ba8f6305d6609dbeeb900bb12d2f8e8577b0082f8"
}


def read(stem):
    file = HERE/(stem+".json")
    raw = file.read_bytes()
    value = json.loads(raw)
    style = dict(separators=(",", ":")) if stem not in PRETTY else dict(indent=2)
    if raw != (json.dumps(value, sort_keys=True, **style)+"\n").encode():
        raise ValueError("unexpected encoding in "+stem)
    return value


def check_sources():
    for name, expected in FIXED.items():
        if hashlib.sha256((HERE/name).read_bytes()).hexdigest() != expected:
            raise ValueError("changed file "+name)


def engine():
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_peermatch)
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log).run(suite)
    if result.testsRun != 9 or not result.wasSuccessful() or result.skipped:
        raise ValueError(log.getvalue())
    code = (HERE/"peermatch.py").read_bytes()
    tests = (HERE/"test_peermatch.py").read_bytes()
    target = b"from peermatch import compare"
    T.assertEqual(tests.count(target), 1)
    with TemporaryDirectory() as folder:
        root = Path(folder)
        package = root/"corework"
        package.mkdir()
        (package/"__init__.py").touch()
        (package/"peermatch.py").write_bytes(code)
        (root/"test_peermatch.py").write_bytes(
            tests.replace(target, b"from corework.peermatch import compare"))
        flags = ["-B", "-E", "-S", "-O", "-W", "error", "-m", "unittest", "-q", "test_peermatch"]
        run = subprocess.run([sys.executable, *flags], cwd=root, capture_output=True, timeout=180)
        T.assertEqual(run.returncode, 0, run.stderr)
        T.assertIn(b"Ran 9 tests", run.stderr)
        T.assertEqual((package/"peermatch.py").read_bytes(), code)
    print("PASS module and clean package, 9 tests each, 69905 observation pairs", flush=True)



def verify():
    check_sources()
    engine()
    dev, first = read("DEV"), read("DEV_STATS")
    audit.same(list(study.development()), audit.development())
    audit.verify(audit.development(), dev, first, audit.FIRST)
    audit.same(tally.report(dev, study.FIRST), first)
    conclusions.first(dev, first)
    print("PASS 36 development settings including zero strict reuses", flush=True)

    hold, second, bound = read("HOLD"), read("HOLD_STATS"), read("HOLD_PROOF")
    audit.same(list(direction.grid()), hold_audit.held())
    hold_audit.verify(hold, second, bound)
    audit.same(tally.report(hold, direction.SECOND), second)
    audit.same(evidence.proof(hold), bound)
    conclusions.second(hold, second, bound)
    print("PASS 450 holdouts, 225 paired bindings and 150 downstream triples", flush=True)

    samples = read("FIFO")
    left, right = read("FIELD_A"), read("FIELD_B")
    field = left+right
    T.assertEqual([len(left), len(right)], [288, 288])
    third, proof = read("FIELD_STATS"), read("FIELD_PROOF")
    field_audit.verify_field(samples, field, third, proof)
    plans, indices = reuse.plans(samples)
    audit.same([r["case"] for r in field], plans)
    audit.same(indices, third["index"])
    expanded = [field[i] for i in indices]
    audit.same(tally.report(expanded, neutral.ALL), third["measured"])
    audit.same(evidence.proof(expanded), proof)
    conclusions.third(samples, expanded, third, proof)
    print("PASS 384 four-way FIFO merges, 576 controlled settings and 6912 decisions", flush=True)

    scope = read("SCOPE")
    field_audit.verify_support(scope)
    audit.same(coverage_cases.evaluate(), scope)
    conclusions.scope(scope)
    print("PASS 6144 support cases, 2688 novel inputs and 1179648 relabeled choices", flush=True)
    pairs = read("PAIRS")
    audit.same(adjacent.pair(expanded, third["measured"]), pairs)
    check_adjacent.check(expanded, pairs)
    conclusions.alignment(expanded, pairs)
    print("PASS 354 added decisions, prior evidence and 141 changes of adjacency", flush=True)
    return dev, hold, field


def repeat(mode, dev, hold, field):
    import mill

    count = arms = 0
    blocks = [
        (dev, study.FIRST, [0, 1, 4, 35]),
        (hold, direction.SECOND, [0, 108, 109, 110, 111, 215, 262, 320, 427, 449]),
        (field, neutral.ALL, [0, 3, 6, 18, 30, 39, 40, 41, 60, 61, 62, 108, 114, 354, 575]),
    ]
    with mill.workplace() as place:
        for data, rules, sample in blocks:
            selected = range(len(data)) if mode == "all" else sample
            for i in selected:
                observed = study.execute(place, data[i]["case"], rules)
                audit.same(observed, data[i])
                count += 1
                arms += len(observed["arms"])
                if mode == "all" and (i+1) % 144 == 0:
                    print("PASS controlled settings", count, flush=True)
            print("PASS cumulative settings", count, "runs", arms, flush=True)
    print("PASS readback of", arms*16*4, "writes", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", choices=("sample", "all"),
                        help="repeat controlled work with local POSIX workers and temporary files")
    args = parser.parse_args()
    data = verify()
    if args.jobs is not None:
        repeat(args.jobs, *data)
    print("VERIFIED")


if __name__ == "__main__":
    main()
