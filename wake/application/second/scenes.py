"""Generate synthetic worlds without consulting the grader's classification."""
import json
import os
import random
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import mkdtemp
from e1_lab import REQUEST, Store, begin, child, expire, hit, raw, require, settle

SEEDS = {"dev": (11, 47), "hold": (83, 131), "edge": (83, 131)}
NAMES = {
    "dev": ("normal invented absent wrong pending drift version single alternate both "
            "other denied during after permission damaged").split(),
    "hold": ("swap back new partial cross value opaque blind late missing content corrupt").split(),
    "edge": ["stale", "copy"],
}
NO_SINK = {"invented", "absent", "pending", "copy"}
DUAL = {"alternate", "both", "swap", "back", "partial"}


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def produce(orders):
    # A separate local counter. It receives neither reported outputs nor scores.
    for path, attempt, request, delta in orders:
        n = len(request["text"].split())
        with path.open("x", encoding="utf-8") as out:
            json.dump(raw(attempt, request, n + delta), out)
            out.flush()
            os.fsync(out.fileno())


def warm(orders):
    for scene, request in orders:
        write(scene / "cache.json", hit(scene / "P", request))


def create(base, group):
    orders, scenes, hits = [], [], []
    for seed in SEEDS[group]:
        rng = random.Random(seed)
        cases = rng.sample(NAMES[group], len(NAMES[group]))
        for case in cases:
            scene = Path(mkdtemp(dir=base))
            start = scene / "P"
            start.mkdir(parents=True)
            n = rng.randrange(2, 13)
            tokens = [f"词{rng.randrange(10000)}" for _ in range(n)]
            request = dict(REQUEST, text=rng.choice([" ", "  ", "\t", "\n"]).join(tokens))
            sources = {k: dict(version=rng.randint(1, 999), active=True,
                               text=request["text"]) for k in "ABC"}
            if case not in DUAL:
                del sources["B"]
            pins = {k: v["version"] for k, v in sources.items() if k != "C"}
            _, attempt = begin(start, request)
            write(start / "ticket.json", dict(request=request, attempt=attempt, pins=pins))
            write(start / "permit.json", dict(reader="auditor", scope="b/doc-1/count/1/0",
                                              read=True, effect_read=True))
            write(start / "view.json", dict(request=request, sources=sources))
            if case not in NO_SINK:
                target = attempt if case != "cross" else ("f" if attempt[0] != "f" else "0") + attempt[1:]
                orders.append((scene / "sink.json", target, request, int(case == "value")))
            scenes.append((seed, case, scene, n))
    # Only the experimenter keeps this index, outside the input snapshots.
    write(base / "index.json", {scene.name: [seed, case] for seed, case, scene, _ in scenes})
    child(produce, orders)
    for seed, case, scene, n in scenes:
        start = scene / "P"
        ticket = read(start / "ticket.json")
        attempt, request = ticket["attempt"], ticket["request"]
        store = Store(start)
        sink = scene / "sink.json"
        require(sink.exists() == (case not in NO_SINK), "sink count")
        if sink.exists():
            observed = read(sink)
            require((observed["attempt"] == attempt) == (case != "cross"), "sink binding")
            require(observed == raw(observed["attempt"], request, n + int(case == "value")),
                    "independent token count")
            shutil.copyfile(sink, start / "effect.json")
        if case in NO_SINK:
            require(expire(store) == attempt, "timeout binding")
        if case == "pending":
            require(store.get("b")["held"] == 4, "held reservation")
            continue
        receipt = raw(attempt, request, 99 if case in {"invented", "wrong"} else n)
        if case == "copy":
            write(start / "effect.json", receipt)
        settle(store, receipt, reconcile=case in NO_SINK)
        hits.append((scene, request))
    child(warm, hits)
    for seed, case, scene, n in scenes:
        if case != "pending":
            cached = read(scene / "cache.json")
            require(cached == (99 if case in {"invented", "wrong"} else n), "warm cache")
        inject(scene, case, "P")
    return scenes


def inject(scene, case, phase):
    dest = scene / phase
    if phase != "P":
        shutil.copytree(scene / ("P" if phase == "A" else "A"), dest)
    current = read(dest / "view.json")
    policy = read(dest / "permit.json")
    sources = current["sources"]
    a = sources["A"]
    if phase == "P":
        if case == "drift":
            current["request"]["text"] = "X" + current["request"]["text"]
        if case in {"version", "partial"}:
            a["version"] += 1
        if case in {"single", "alternate", "both"}:
            a["active"] = False
        if case == "both":
            sources["B"]["active"] = False
        if case == "other":
            sources["C"]["active"] = False
        if case in {"denied", "blind"}:
            policy["read"] = False
        if case == "opaque":
            policy["effect_read"] = False
        if case == "damaged":
            with closing(sqlite3.connect(dest / "agent-core.sqlite")) as db, db:
                require(db.execute("UPDATE calls SET receipt='{'").rowcount == 1, "damage")
        if case == "blind":
            (dest / "agent-core.sqlite").write_bytes(b"not sqlite")
    if phase == "A":
        if case in {"during", "swap", "back", "new"}:
            a["active"] = False
        if case == "back":
            sources["B"]["active"] = False
        if case == "new":
            sources["B"] = dict(a, active=True)
        if case == "late":
            policy["read"] = False
    if phase == "F":
        if case in {"after", "stale"}:
            a["active"] = False
        if case == "permission":
            policy["read"] = False
        if case == "swap":
            sources["B"]["version"] += 1
        if case == "back":
            sources["B"]["active"] = True
        if case == "late":
            policy["read"] = True
        if case == "missing":
            del sources["A"]
        if case == "content":
            a["text"] = "X" + a["text"]
        if case == "corrupt":
            (dest / "effect.json").write_text("{", encoding="utf-8")
    write(scene / f"authority-{phase}.json", current)
    if not (phase == "F" and case == "stale"):
        write(dest / "view.json", current)
    write(dest / "permit.json", policy)
