"""Material traces of reuse. An invocation does not prove a successful computation."""

import hashlib
import json
from pathlib import Path
from random import Random

from agent_core import sha

from . import orders
from .record import DATA, load
from .replay import document

ART = Path(__file__).parent / "artifacts"
NOTES = ART / "notes.json"
SOURCES = {
    "m4_schedule.py": "stage1",
    "p8_schedule.py": "stage3",
    "issue6_merge.py": "stage4",
    "l6_merge.py": "stage5",
    "s1_check.py": "stage7",
    "j2_check.py": "stage8",
    "j2_schedule.py": "stage8",
    "t4_robust.py": "missing11",
    "t4_union.py": "missing11",
    "t4_oracle.py": "missing11",
    "c8_schedule.py": "stage12",
    "c8_check.py": "stage12",
    "n3_16_union.py": "register14",
    "l4_17_merge.py": "memory15",
    "n3_16_contingency.py": "register14",
    "b8_check.py": "stage13",
    "x6_check.py": "stage10",
    "best_after_post.py": "changed6",
    "two_seat_compare.py": "changed6",
}


def identity(data):
    return {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}


def source(name):
    """Explicit allowlist for the optional, separate program experiment."""
    owner = SOURCES[name]
    data = (ART / (name + ".txt")).read_bytes()
    if identity(data) != load(owner)["files"][name]:
        raise ValueError("artifact differs from recorded identity")
    return data


def serialized(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True) + "\n").encode("utf8")


def note_map():
    notes = json.loads(NOTES.read_text(encoding="utf8"))
    for n, group in notes.items():
        record = load(n)
        for f, text in group.items():
            if identity(text.encode("utf8")) != record["files"][f]:
                raise ValueError("changed workshop text")
    return notes


def inherited(name):
    if name.startswith("blank") or name == "stage1":
        return {}
    if name.startswith("stage"):
        prev = "stage" + str(int(name[5:]) - 1)
    else:
        prev = {
            "changed5": "stage4",
            "stale5": "stage5",
            "renamed5": "stage4",
            "changed6": "changed5",
            "repeat6": "changed5",
            "missing11": "stage10",
            "short14": "stage13",
            "register14": "stage13",
            "short15": "stage14",
            "memory15": "register14",
            "stale6": "stale5",
            "kept10": "stage9",
        }[name]
    files = load(prev)["files"]
    if name == "renamed5":
        marker = "".join(Random(7892).choices("abcdefghijklmnopqrstuvwxyz", k=5))

        def rename(text):
            return text.replace("issue6_", marker + "6_").replace(
                "ISSUE6_", marker.upper() + "6_"
            )

        for filename, text in note_map()["stage4"].items():
            files[filename] = identity(rename(text).encode("utf8"))
        files = {rename(f): entry for f, entry in files.items()}
    return files


def trace(name):
    record = load(name)
    previous = inherited(name)
    files = record["files"]
    by_hash = {v["sha256"] for v in previous.values()}
    calls = []
    views = set()
    seen_at_first = None
    for actor, verb, payload, digest in record["actions"]:
        if verb == "post" and seen_at_first is None:
            positive = {
                "accepted": True,
                "issue": record["issue"],
                "submitted": payload,
            }
            if sha(positive) == digest:
                seen_at_first = sorted(views)
        if verb == "view":
            views.add(actor)
        if verb == "run":
            for path, entry in payload.items():
                h = entry["sha256"]
                calls.append(
                    {
                        "seat": actor,
                        "path": path,
                        "previous_bytes": h in by_hash,
                        "survived": files.get(path, {}).get("sha256") == h,
                    }
                )
    matching = {}
    doc = document(record)
    for actor, sites in record["seats"].items():
        expected = identity(serialized(orders.seat(doc, sites)))
        matching[actor] = [k for k, v in files.items() if v == expected]
    return {
        "invocations": calls,
        "view_files": matching,
        "viewed_before_first_accept": seen_at_first,
        "added": sorted(set(files) - set(previous)),
        "changed_or_missing": sorted(
            f for f, v in previous.items() if files.get(f) != v
        ),
    }


def report():
    notes = note_map()
    tools = {name: source(name).splitlines() for name in SOURCES}
    a = tools["s1_check.py"]
    b = tools["j2_check.py"]
    if a != b[:20] + b[21:] or source("x6_check.py") != source("s1_check.py"):
        raise AssertionError("verifier edit does not reverse")
    if tools["j2_schedule.py"][:40] != tools["p8_schedule.py"][:40]:
        raise AssertionError("solver prefixes differ")
    runs = {p.stem: trace(p.stem) for p in sorted(DATA.glob("*.json"))}
    return {"note_digest": sha(notes), "runs": runs}


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))
