"""One batch per call. Public rows contain no paths, identifiers or timestamps."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory, mkdtemp

from e1_lab import ROOT, child, require
from review import audit, review
from scenes import SEEDS, create, inject, read, write

# CPython observations on trusted code. Not a sandbox.
TRACE = None
KEY = {"permit.json": "p", "ticket.json": "t", "view.json": "v", "effect.json": "e"}


def observe(event, args):
    if TRACE is None:
        return
    if event == "open":
        name, _, flags = args
        if flags & (os.O_CREAT | os.O_TRUNC | os.O_WRONLY | os.O_RDWR):
            TRACE.append("!")
        TRACE.append(KEY.get(os.path.basename(str(name)), "?"))
    if event == "sqlite3.connect":
        TRACE.append("l" if str(args[0]).endswith("?mode=ro&immutable=1") else "!")


def prepare_observer():
    # Path.as_uri() can lazily import standard-library modules on first use.
    Path("agent-core.sqlite").absolute().as_uri()


sys.addaudithook(observe)


def image(scene):
    return {p.relative_to(scene): p.read_bytes() if p.is_file() else None
            for p in scene.rglob("*")}


@contextmanager
def guarded(snapshot, probes):
    global TRACE
    before = image(snapshot.parent)
    files = []
    TRACE = files
    try:
        yield snapshot
    finally:
        TRACE = None
    policy = read(snapshot / "permit.json")
    trace = "".join(files)
    probes.append(dict(trace=trace, changed=before != image(snapshot.parent),
                       forbidden=(not policy["read"] and trace != "p")
                       or (not policy["effect_read"] and "e" in trace)))


def record(decision, probes):
    return dict(state=decision.state, reason=decision.reason, value=decision.reference,
                execute=decision.execute, probes=probes)


def early(scene, case):
    probes = []
    with guarded(scene / "P", probes) as snapshot:
        first = review(snapshot)
    write(scene / "pre.json", record(first, probes))
    passes = []

    @contextmanager
    def current():
        if passes:
            inject(scene, case, "A")
        with guarded(scene / ("A" if passes else "P"), passes) as snapshot:
            yield snapshot

    opinion = audit(current)
    require(len(passes) == 2, "audit phases")
    write(scene / "audit.json", record(opinion, passes))
    inject(scene, case, "F")


def terminal(paths, label):
    prepare_observer()
    for scene in paths:
        probes = []
        with guarded(scene / "F", probes) as snapshot:
            decision = review(snapshot)
        write(scene / label, record(decision, probes))


def collect(seed, case, scene, n):
    obs = [read(scene / name) for name in ("pre.json", "audit.json", "end.json", "repeat.json")]
    probes = [p for o in obs for p in o["probes"]]
    cache = scene / "cache.json"
    sink = scene / "sink.json"
    same_view = [read(scene / f"authority-{phase}.json") == read(scene / phase / "view.json")
                 for phase in "PAF"]
    return dict(seed=seed, case=case, count=n, cache=read(cache) if cache.exists() else None,
                artifacts=int(sink.exists()), current=all(same_view),
                states="".join(o["state"] for o in obs[:3]),
                reasons=[o["reason"] for o in obs[:3]], repeat=obs[2] == obs[3],
                values=[o["value"] for o in obs[:3]], execute=sum(o["execute"] for o in obs),
                traces=[p["trace"] for p in probes], changes=sum(p["changed"] for p in probes),
                forbidden=sum(p["forbidden"] for p in probes))


def measure(base, group):
    prepare_observer()
    require(not base.resolve().is_relative_to(ROOT), "use a private temporary directory")
    scenes = create(base, group)
    for _, case, scene, _ in scenes:
        early(scene, case)
    paths = [item[2] for item in scenes]
    for label in ("end.json", "repeat.json"):
        child(terminal, paths, label)
    return [collect(*item) for item in scenes]


def encode(rows):
    return "".join(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n" for row in rows)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("group", choices=SEEDS)
    parser.add_argument("--keep", action="store_true", help="retain private synthetic scenes")
    options = parser.parse_args()
    if options.keep:
        folder = Path(mkdtemp(prefix="e1-"))
        print(folder, file=sys.stderr)
        rows = measure(folder, options.group)
    else:
        with TemporaryDirectory() as tmp:
            rows = measure(Path(tmp), options.group)
    sys.stdout.write(encode(rows))
