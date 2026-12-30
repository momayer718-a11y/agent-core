"""Use frozen input order. Repeating a draw changes weight, not the amount measured."""

from collections import Counter
from itertools import product

from bench import T, play
from check_source import validate
from grade import contrast, different, report, state
from phase import EXTRA, choice, workplace
from runs import CHANNELS, WORLDS, execute
from trial import visibility
from variants import VERSIONS


def once(word):
    return "".join("1" if word.find("1") == i else "0" for i in range(len(word)))


def arrangements(words):
    for word, world, channel, gate, priority in product(words, WORLDS, CHANNELS, (0, 1), "BA"):
        yield [world, channel, gate, priority, 12, 2, "000000"+word+"0"]


def run(samples, progress=None):
    validate(samples)
    words = {item["advances"] for item in samples}
    unique = sorted(words | {once(word) for word in words})
    data = []
    with workplace() as place:
        for case in arrangements(unique):
            work = execute(place, case, VERSIONS)
            other = {name: play(place, case, choice, mode=name) for name in EXTRA}
            data.append(dict(work=work, extra=other))
            if progress:
                progress(len(data))
    return data


def extra_scores(expanded):
    groups, times = {}, []
    for record in expanded:
        core, extra = record["work"], record["extra"]
        spec = core["case"]
        continued = core["arms"]["keep"]
        ix = [k for k, c in enumerate(spec[-1]) if c == "1"]
        edge = ix[0]+1 if ix else 12
        cost = contrast(core["calm"], continued, edge)
        T.assertEqual(extra["blank"][:2], continued[:2])
        row = {}
        effects = {}
        for name in EXTRA:
            trial = extra[name]
            for s in range(2):
                T.assertEqual([v[:4] for v in continued[s][:edge]], [v[:4] for v in trial[s][:edge]])
            first = different(continued, trial, 0, 1)
            if first is not None:
                T.assertGreaterEqual(len(ix), 2)
                T.assertEqual(first, ix[1])
            row[name] = [first, different(continued, trial, 0, 3), different(continued, trial, 1, 3)]
            score = contrast(continued, trial)
            score.update(acted=int(first is not None),
                         direct_jobs=sum(r[1] == 0 for r in trial[0][1:]),
                         free=int(score["gain"] and not cost["slower"] and not cost["more_ties"]))
            effects[name] = score
        for control in ("opposite", "clock"):
            effects["window_vs_"+control] = contrast(extra[control], extra["window"])
        for group in ("all", *spec[:2], "gate"+str(spec[2]), spec[3], "early"+str(len(ix))):
            out = groups.setdefault(group, {})
            for name, values in effects.items():
                out.setdefault(name, Counter()).update(values)
        times.append(row)
    return dict(counts=groups, timing=times)


def compare(trim, full):
    result = {}
    for one, many in zip(trim, full):
        old, new = one["work"]["arms"], many["work"]["arms"]
        for label in ("stop", "single", "guard", "window"):
            u, v = ((one["extra"][label], many["extra"][label]) if label == "window"
                    else (old[label], new[label]))
            a, b = state(old["keep"], u), state(new["keep"], v)
            result.setdefault(label, Counter()).update(
                {"count": 1, "different_actions": int(different(u, v, 0, 1) is not None),
                 "different_class": int(a != b), a+"_to_"+b: 1})
    return result


def evaluate(samples, unique):
    lookup = {tuple(row["work"]["case"]): i for i, row in enumerate(unique)}
    T.assertEqual(len(lookup), len(unique))
    observed = [r["advances"] for r in samples]
    matched = {}
    answers = {}
    for key, words in [("full", observed), ("first", list(map(once, observed)))]:
        ids = [lookup[tuple(case)] for case in arrangements(words)]
        matched[key] = [unique[i] for i in ids]
        data = [packet["work"] for packet in matched[key]]
        answers[key] = dict(index=ids, main=report(data, VERSIONS), groups=visibility(data),
                            local=extra_scores(matched[key]))
    answers["changes"] = compare(matched["first"], matched["full"])
    return answers
