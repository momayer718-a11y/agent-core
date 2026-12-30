"""Independent offline checks of packet reuse, local timing and selection effects."""

import hashlib
import json
from collections import Counter

import check_hold
from check_source import validate
import rebuild as ref

EXTRA = ("window", "blank", "opposite", "clock")


def design(word):
    return [[w, transport, gate, who, 12, 2, "000000"+word+"0"]
            for w in ("stay", "move", "buffer") for transport in ("shared", "separate", "batch")
            for gate in range(2) for who in ("B", "A")]


def replay_extra(case, tag, kept):
    calendar = case[-1]
    start = calendar.find("1")
    enabled = start != -1 and case[2] == 0 and (case[1] == "separate" or
              (case[1] == "shared" and case[0] != "stay"))
    if tag == "opposite":
        enabled = not enabled
    if tag == "clock":
        enabled = True
    if tag == "blank":
        enabled = None

    def action(past, pos):
        k = len(past)
        return int(not (start >= 0 and start < k and enabled and calendar[k] == "1"))

    trace = ref.model(case, "forced", {"forced": action})
    history = []
    for k, current in enumerate(trace[0]):
        gaps = [case[4]+int(calendar[i])-int(calendar[i+1]) for i in range(k)]
        flag = enabled if start != -1 and k > start else None
        history.append([[1+case[5] if k > 0 else None, gaps, flag], current[1]])
        if start == -1 or k <= start:
            ref.same(current, kept[0][k])
    trace[-1] = hashlib.sha256(json.dumps(history, separators=(",", ":")).encode()).hexdigest()
    return trace


def first_index(before, after, actor, col):
    for n in range(12):
        if before[actor][n][col] != after[actor][n][col]:
            return n
    return None


def verify_extra(rows, expected):
    tallies, timeline = {}, []
    for rec in rows:
        base, variants = rec["work"], rec["extra"]
        keep = base["arms"]["keep"]
        spec = base["case"]
        first = spec[-1].find("1")
        cost = ref.count_values(base["calm"], keep, 12 if first < 0 else first+1)
        groups = [spec[0], spec[1], spec[3], "all", "gate%d" % spec[2], "early%d" % spec[-1].count("1")]
        moments, details = {}, {}
        for name, trail in variants.items():
            score = ref.count_values(keep, trail)
            acts = sum(v[1] for v in trail[0])
            score["acted"] = int(acts < 11)
            score["direct_jobs"] = 11-acts
            score["free"] = int(score["gain"] and not cost["slower"] and not cost["more_ties"])
            details[name] = score
            moments[name] = [first_index(keep, trail, s, j) for s, j in [(0, 1), (0, 3), (1, 3)]]
        timeline.append(moments)
        for arm in ["opposite", "clock"]:
            details["window_vs_"+arm] = ref.count_values(variants[arm], variants["window"])
        for key in groups:
            table = tallies.setdefault(key, {})
            for tag, values in details.items():
                table.setdefault(tag, Counter()).update(values)
    ref.same(expected["counts"], tallies)
    ref.same(expected["timing"], timeline)
    ref.same(sorted(expected), ["counts", "timing"])


def decision(case, tag):
    arms = case["work"]["arms"]
    trial = case["extra"]["window"] if tag == "window" else arms[tag]
    values = ref.count_values(arms["keep"], trial)
    label = ("helps" if values["gain"] else "harms" if values["harm"] else
             "identical" if trial[:2] == arms["keep"][:2] else "other")
    return [v[1] for v in trial[0]], label


def verify(samples, data, summary):
    source = validate(samples)
    original = ["".join(str(int(pair[0][1] == 0)) for pair in s["frames"]) for s in samples]
    trimmed = [s if "1" not in s else
               s[:s.index("1")+1].ljust(5, "0") for s in original]
    forms = sorted(set(original+trimmed))
    ref.T.assertEqual(len(data), len(forms)*36)
    for n, word in enumerate(forms):
        for i, case in enumerate(design(word)):
            record = data[n*36+i]
            ref.same(sorted(record), ["extra", "work"])
            ref.same(record["work"]["case"], case)
            other = {tag: replay_extra(case, tag, record["work"]["arms"]["keep"]) for tag in EXTRA}
            ref.same(other, record["extra"])

    reconstructed = {}
    for batch, words in (("first", trimmed), ("full", original)):
        indices = [36*forms.index(w)+j for w in words for j in range(36)]
        table = summary[batch]
        ref.same(sorted(table), ["groups", "index", "local", "main"])
        ref.same(indices, table["index"])
        expanded = [data[x] for x in indices]
        reconstructed[batch] = expanded
        work = [r["work"] for r in expanded]
        grid = [v for w in words for v in design(w)]
        ref.verify(grid, work, table["main"], check_hold.VERSIONS)
        ref.same(check_hold.visibility(work), table["groups"])
        verify_extra(expanded, table["local"])

    delta = {}
    for label in ("window", "guard", "single", "stop"):
        values = Counter()
        for x, y in zip(reconstructed["first"], reconstructed["full"]):
            u, a = decision(x, label)
            v, b = decision(y, label)
            values["count"] += 1
            values["different_actions"] += int(u != v)
            values["different_class"] += int(a != b)
            values[a+"_to_"+b] += 1
        delta[label] = values
    ref.same(sorted(summary), ["changes", "first", "full"])
    ref.same(delta, summary["changes"])
    return source
