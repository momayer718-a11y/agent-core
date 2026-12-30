"""Version 1 and segmented version 2 manifests and the untrusted JSON boundary."""

import hashlib
import json
import re
import unicodedata
from graphlib import CycleError, TopologicalSorter

DATABASE = "corework.sqlite"
RECEIPTS = "receipts"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identifier(value):
    require(
        isinstance(value, str) and re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value),
        "expected an ASCII identifier of up to 64 characters",
    )
    return value


def digest(value):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value), "invalid digest")
    return value


def positive(n):
    require(type(n) is int and n > 0, "expected a positive integer")
    return n


def fields(obj, *names):
    require(
        type(obj) is dict and obj.keys() == set(names), f"expected exactly {', '.join(names)}"
    )


def line(text):
    require(
        isinstance(text, str)
        and text.strip()
        and len(text) <= 256
        and not any(
            unicodedata.category(c).startswith("C") or c in "\u2028\u2029" for c in text
        ),
        "expected a nonblank, single line of display text (up to 256 characters)",
    )
    return text


def _unique(pairs):
    obj = {}
    for name, value in pairs:
        require(name not in obj, "duplicate JSON field")
        obj[name] = value
    return obj


def _bad_number(_):
    raise ValueError("unsupported JSON number")


def parse(raw):
    """Reject ambiguous objects, non-integral numbers and invalid unicode."""
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    try:
        obj = json.loads(
            raw, object_pairs_hook=_unique, parse_constant=_bad_number, parse_float=_bad_number
        )
        canonical(obj)
        return obj
    except RecursionError as e:
        raise ValueError("JSON too deeply nested") from e


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def fingerprint(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def path_key(path):
    """Reject ambiguous aliases even on case-insensitive local volumes."""
    line(path)
    parts = path.split("/")
    require(
        all(
            p not in ("", ".", "..")
            and p == p.strip()
            and not p.endswith(".")
            and ":" not in p
            and "\\" not in p
            for p in parts
        ),
        "unsafe file name",
    )
    key = unicodedata.normalize("NFC", path).casefold()
    root = key.split("/")[0]
    require(
        root != RECEIPTS and not root.startswith((DATABASE, "agent-core.sqlite")),
        "file belongs to a reserved workspace namespace",
    )
    return key


def validate_plan(plan):
    """Freeze the expected inventory. Artifacts cannot be implicit inputs."""
    fields(plan, "version", "id", "owner", "worker", "receiver", "items")
    require(positive(plan["version"]) in (1, 2), "unsupported plan version")
    identifier(plan["id"])
    roles = {identifier(plan[k]).casefold() for k in ("owner", "worker", "receiver")}
    require(len(roles) == 3, "owner, worker and receiver must be distinct")
    require(type(plan["items"]) is list and plan["items"], "work inventory must be nonempty")
    graph, names, outputs, sources = {}, set(), set(), set()
    for item in plan["items"]:
        extra = ("watch",) if isinstance(item, dict) and "watch" in item else ()
        segmented = ("sources",) if plan["version"] == 2 else ()
        fields(
            item, "id", "title", "depends", "inputs", "artifact", "target", *extra, *segmented
        )
        if segmented:
            channels = item["sources"]
            require(type(channels) is list and channels, "missing receiver sources")
            keys = {identifier(s).casefold() for s in channels}
            require(
                len(keys) == len(channels) and plan["worker"].casefold() not in keys,
                "ambiguous or writer-owned source",
            )
        name = identifier(item["id"])
        if segmented:
            require(not name.endswith("."), "ambiguous evidence directory")
        require(name.casefold() not in names, "duplicate or ambiguous item identifier")
        names.add(name.casefold())
        line(item["title"])
        identifier(item["target"])
        for k in ("depends", "inputs", *extra):
            require(type(item[k]) is list, f"expected a list of {k}")
        deps = [identifier(k) for k in item["depends"]]
        require(len(deps) == len(set(deps)), "duplicate dependency")
        graph[name] = deps
        labels = [path_key(f) for f in item["inputs"] + item.get("watch", [])]
        require(len(labels) == len(set(labels)), "duplicate input")
        sources.update(labels)
        out = path_key(item["artifact"])
        require(out not in outputs, "shared artifact path")
        outputs.add(out)
    require(not sources & outputs, "use depends to bind another item's artifact")
    all_files = sources | outputs
    for file in all_files:
        parts = file.split("/")
        require(
            not any("/".join(parts[:i]) in all_files for i in range(1, len(parts))),
            "one file is also used as a parent directory",
        )
    require(all(dep in graph for deps in graph.values() for dep in deps), "unknown dependency")
    try:
        return list(TopologicalSorter(graph).static_order())
    except CycleError as e:
        raise ValueError("cyclic work inventory") from e
