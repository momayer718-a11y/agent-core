"""Offline verification, optionally repeating controlled work with the stored FIFO order."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import check_hold
import check_limits
import check_reuse
import conclusions
import grade
import limits
import rebuild
import test_prefixcert

HERE = Path(__file__).resolve().parent
T = unittest.TestCase()
COMPACT = {"DEV", "HOLD", "SCRIPTS", "FIELD_A", "FIELD_B", "FIELD_C", "FIELD_STATS"}
FIXED = {
    "DEV.json": "e182abb4659b58ab44121f865d18ebb6b6882ffe5c5b6e222d7693a19bdd751c",
    "DEV_STATS.json": "c251446e731211115bd6c8adc4f4c3f57e4eb3cd3093194c1a60ab035b09ec0c",
    "FIELD_A.json": "8af7b9024089902183a198254104baae47731a6b16c6a9aea1421734c14eb661",
    "FIELD_B.json": "2b40787462f697c2449276e93f3a6259a06a2ac0d68d86bf2cd199481004a9a9",
    "FIELD_C.json": "86e3c36b7c0e0334427752ac3201a71bbe1045ea12b629630f37af9502d9210d",
    "FIELD_STATS.json": "36ab69eebe334d40f2f398fad0257f9831b143abac4d3c05648e8017756e7594",
    "HOLD.json": "170b64a388df34cac2bc9fdbd93ee21746db29cf54f52df1d32b4834d4b505dd",
    "HOLD_STATS.json": "427e8da503c09a98ea1f26b1f4d15231249ed73cc67a069d51d04e84e4e6a0d6",
    "LIMIT.json": "db0a3f09ce4501d2503e19496da76aa5257a8ef16f00b6c9d316820751e081b5",
    "MERGED.json": "249eef1ad92d927d9ef202a57e8e7573b9f4de0bd67183b95b4040900c89375a",
    "SCRIPTS.json": "98a375d348efc340cbe50877d3f7fe3505f9e0a556b539bf4b41f60ae155c230",
    "VIEWS.json": "548ee7ccb03fdfa0284864b6deacc926150f36d10cb43ab5510640e5739678d4",
    "bench.py": "650c52203934e376a9deed7dcc901825d7fabd582699b664ea54040560c4f5e9",
    "check_hold.py": "8ba79008ce48361829deea8894d3ef09c8e547f363fde472c3ebef9e198503a9",
    "check_limits.py": "fa4f5f668d85f7270c5014befd73efa17cc7b0e20eaeb9ca0deaddbdce52b07a",
    "check_reuse.py": "50e2c068f44d0172f0213f3be85536e3c92ae8f91626dc8c908ee1a4dacb7daf",
    "check_source.py": "a0283e9d31a4fcfeb1325e3460a90fc83fdf400dfecf98b0f00296e828f446c1",
    "conclusions.py": "2bebc860e4aab16656b9a9e4fa320ee75d28918efaaf053a124e1f949bf3fc74",
    "grade.py": "e2a1d85a56d5ae7633625e022a068963b818df5fb41e7bf5897e487606fdd71d",
    "limits.py": "ccc200d3d8ce1bc81cfb9638a9e1c1542b8d09531501b9446ed98760e8d07f2a",
    "merge.py": "b8fd4233fb1c257f7d7b750e34319adc9ba32a5c0b219115c42af3a64c938b32",
    "phase.py": "f7e84aceb508999b6cd833561f9c26f4b9bf92ca55e74fbe76f639d410bccdbd",
    "prefixcert.py": "11082eee7c38f7d631f9c71173f9227ed9c3c33f06a08149ba5a074d612bea32",
    "rebuild.py": "952b135ebae2b9decd817b5f824cb8ffbeb42df4e98e7ec0ee80418814d03ae4",
    "reuse.py": "9438ca14980db5b294b195c7f64ce71e007f4b55f438a89f2199792185f6a64c",
    "rules.py": "82712be5a5fcc388cfb2dc6735c44379a36a4d432e40cf54cddc9a1c9b8111fe",
    "runs.py": "b5737df4ba5c6d3d41eeb1aa13634cabd46b8a6b3dab8ecd43b90a2de19454a2",
    "test_prefixcert.py": "46d87968fcc2ff6a5bf87f7d2d909e5b9de26c2a35d1bda79cf058e4c9881ad2",
    "trial.py": "56c7abaf1d08b483b990d5ca999b4603d5a7dd8ebe47f12dde392a1f4bfe9517",
    "variants.py": "f16ee546564da0030c427214ca1fb728ed884a0d1c7e54766b20216589b2d923"
}


def read(stem):
    file = HERE/(stem+".json")
    raw = file.read_bytes()
    value = json.loads(raw)
    style = dict(separators=(",", ":")) if stem in COMPACT else dict(indent=2)
    if raw != (json.dumps(value, sort_keys=True, **style)+"\n").encode():
        raise ValueError("unexpected encoding in "+stem)
    return value


def check_sources():
    for name, expected in FIXED.items():
        if hashlib.sha256((HERE/name).read_bytes()).hexdigest() != expected:
            raise ValueError("changed file "+name)


def engine():
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_prefixcert)
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log).run(suite)
    if result.testsRun != 10 or not result.wasSuccessful() or result.skipped:
        raise ValueError(log.getvalue())
    code = (HERE/"prefixcert.py").read_bytes()
    tests = (HERE/"test_prefixcert.py").read_bytes()
    target = b"from prefixcert import certify"
    T.assertEqual(tests.count(target), 1)
    with TemporaryDirectory() as folder:
        root = Path(folder)
        package = root/"corework"
        package.mkdir()
        (package/"__init__.py").touch()
        (package/"prefixcert.py").write_bytes(code)
        (root/"test_prefixcert.py").write_bytes(
            tests.replace(target, b"from corework.prefixcert import certify"))
        flags = ["-B", "-E", "-S", "-O", "-W", "error", "-m", "unittest", "-q", "test_prefixcert"]
        run = subprocess.run([sys.executable, *flags], cwd=root, capture_output=True, timeout=180)
        T.assertEqual(run.returncode, 0, run.stderr)
        T.assertIn(b"Ran 10 tests", run.stderr)
        T.assertEqual((package/"prefixcert.py").read_bytes(), code)
    print("PASS module and clean package, 10 tests each, 59049 receipt grids", flush=True)


def verify():
    check_sources()
    engine()
    dev, stats = read("DEV"), read("DEV_STATS")
    rebuild.verify(rebuild.development(), dev, stats)
    rebuild.same(grade.report(dev, rebuild.FIRST), stats)
    conclusions.first(dev, stats)
    print("PASS 72 development settings and first changes", flush=True)

    hold, measures, views = read("HOLD"), read("HOLD_STATS"), read("VIEWS")
    check_hold.verify(hold, measures, views)
    rebuild.same(grade.report(hold, check_hold.VERSIONS), measures)
    scripts = read("SCRIPTS")
    check_hold.confirm_scripts(hold, scripts)
    conclusions.second(hold, measures, views, scripts)
    print("PASS 288 holdouts and 96 paired environments times 64 scripts", flush=True)

    samples = read("MERGED")
    field = []
    for suffix in "ABC":
        part = read("FIELD_"+suffix)
        T.assertEqual(len(part), 180)
        field.extend(part)
    final = read("FIELD_STATS")
    source = check_reuse.verify(samples, field, final)
    conclusions.third(samples, source, field, final)
    print("PASS 160 FIFO pairs, 540 unique replays, 1152 settings with matched controls", flush=True)
    print("PASS receipt timing, input equivalence, observed costs and counterexamples", flush=True)
    bound = read("LIMIT")
    rebuild.same(limits.compute(field, final["full"]["index"]), bound)
    check_limits.verify(samples, field, bound)
    conclusions.boundary(bound, field, final["full"])
    print("PASS 5184 decisions, 490 guaranteed for both histories, 96 cost reversals", flush=True)
    return dev, hold, scripts, field


def repeat(mode, dev, hold, scripts, field):
    import bench
    import phase
    import runs
    import trial
    import variants
    from functools import partial

    def indices(rows, chosen):
        return range(len(rows)) if mode == "all" else chosen

    normal = schedules = 0
    with bench.workplace() as place:
        for rows, version, subset in [(dev, runs.FIRST, [1, 9, 17, 25, 29, 49, 53]),
                (hold, variants.VERSIONS, [97, 193, 105, 201, 113, 209, 121, 217])]:
            for i in indices(rows, subset):
                rebuild.same(runs.execute(place, rows[i]["case"], version), rows[i])
                normal += 1
            print("PASS repeated controlled blocks", normal, flush=True)
        for idx in indices(scripts, [1, 9, 17, 25]):
            item = scripts[idx]
            for n in indices(item["seals"], [0, 47, 63]):
                script = partial(trial.forced, actions=format(n, "06b"))
                for position, key in zip(item["pair"], item["seals"][n]):
                    actual = bench.play(place, hold[position]["case"], script)
                    T.assertEqual(bench.seal(actual), key)
                    schedules += 1
            if mode == "all" and (idx+1)%24 == 0:
                print("PASS repeated scripts", schedules, flush=True)
    with phase.workplace() as place:
        for i in indices(field, [36*k+j for k in range(15) for j in (0, 3, 12, 25, 27)]):
            row = field[i]
            case = row["work"]["case"]
            rebuild.same(runs.execute(place, case, variants.VERSIONS), row["work"])
            for tag in phase.EXTRA:
                rebuild.same(bench.play(place, case, phase.choice, tag), row["extra"][tag])
            normal += 1
            if mode == "all" and (i+1)%180 == 0:
                print("PASS repeated FIFO blocks", i+1, flush=True)
    print("PASS process replay", normal, "controlled settings and", schedules, "script runs", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", choices=("sample", "all"), help="also use real POSIX locks and pipes")
    config = parser.parse_args()
    inputs = verify()
    if config.jobs is not None:
        repeat(config.jobs, *inputs)
    print("VERIFIED")


if __name__ == "__main__":
    main()
