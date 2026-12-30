"""Old behavior and visibility. Reusable without access to future decisions."""

from collections import Counter, defaultdict
import json
from pathlib import Path

from score import count, difference, safe, stats
from world import check, development, encoded, expand, force_stop, formation_check, kept, view_at


def line(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n"


def pretty(obj):
    return json.dumps(obj, sort_keys=True, indent=2) + "\n"


def record_once(files):
    check(not any(Path(f).exists() for f in files), "would overwrite published evidence")
    for name, text in files.items():
        with Path(name).open("xb") as out:
            out.write(text.encode())


def first_view(a, b, s):
    for i in range(len(a[s])):
        x, y = view_at(a, s, i), view_at(b, s, i)
        if x != y:
            for k, (u, v) in enumerate(zip(x, y, strict=True)):
                for j, (p, q) in enumerate(zip(u, v, strict=True)):
                    if p != q:
                        return [i, k, j, p, q]
    return None


def primary(scene):
    check(scene.shift == 0, "primary side")
    twin = scene._replace(shift=1)
    a, b = kept(scene), kept(twin)
    s = scene.side
    found = first_view(a, b, s)
    event = scene.event
    if found:
        check(found[0] > event and found[1:3] == [event, 3], "nonlocal trace")
    equal = a[s] == b[s]
    if not scene.early:
        reason = "no_early"
    elif event + 1 == scene.n:
        reason = "no_next"
    elif equal:
        reason = "same_history"
    elif found is None:
        reason = "late"
    else:
        reason = "distinct"
    check((reason == "distinct") == bool(found), "first exposure")
    losses = []
    for setting, rows in ((scene, a), (twin, b)):
        zero = kept(setting._replace(early=0))
        delta = difference(setting, zero, rows)
        losses.append([v[7] for v in delta])
    return dict(key=scene, first=found, peer_first=first_view(a, b, 1-s), cause=reason,
                physical_equal=equal, losses=losses, free=not any(map(sum, losses)))


def classify(pair):
    c = Counter(pairs=1)
    c[pair["cause"]] += 1
    c["physically_distinct"] += not pair["physical_equal"]
    c["seen"] += pair["first"] is not None
    c["one_receipt_pending"] += bool(pair["first"] and None in pair["first"][3:])
    c["seen_no_loss"] += bool(pair["first"] and pair["free"])
    c["seen_with_loss"] += bool(pair["first"] and not pair["free"])
    c["any_natural_loss"] += not pair["free"]
    return c


def natural(scene):
    rows = kept(scene)
    formation = formation_check(scene, rows)
    check(rows == expand(scene, encoded(rows)), "decoding")
    original = kept(scene._replace(early=0))
    stop = force_stop(scene)
    return dict(scene=scene, rows=rows, formation=formation,
                stats=[stats(scene, rows[k]) for k in (scene.side, 1-scene.side)],
                natural=difference(scene, original, rows),
                stop=encoded(stop), release=difference(scene, rows, stop))


def groups(scene):
    return ["all", scene.plant, "shift_" + str(scene.shift), "advance_" + str(scene.early),
            "event_" + str(scene.event), "lag_" + str(scene.lag), "wait_" + str(scene.wait)]


def observe(label, population, expected):
    outputs = defaultdict(list)
    cases = defaultdict(lambda: defaultdict(Counter))
    pairs = defaultdict(Counter)
    for scene in population:
        row = natural(scene)
        outputs[label + "_" + scene.plant + ".jsonl"].append(line(row))
        for key in groups(scene):
            for arm in ("natural", "release"):
                cases[key][arm].update(count(row[arm]))
        if scene.shift == 0:
            pair = primary(scene)
            outputs[label + "_pairs.jsonl"].append(line(pair))
            for key in groups(scene):
                pairs[key].update(classify(pair))
            pairs[scene.plant + "_x" + str(scene.early)].update(classify(pair))
    check(cases["all"]["natural"]["cases"] == expected, "missing cases")
    check(pairs["all"]["pairs"] * 4 == expected, "missing pairs")
    files = {name: "".join(records) for name, records in outputs.items()}
    files[label + ".json"] = pretty(dict(cases=cases, pairs=pairs))
    return files


def first():
    return observe("dev", development(), 80)


if __name__ == "__main__":
    record_once(first())
