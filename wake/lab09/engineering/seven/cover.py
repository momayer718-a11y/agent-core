"""Second study. Equal numbers of deliveries, different interval coverage."""

from collections import Counter
import csv
from io import StringIO
from itertools import product

from bills import Accounts, amounts, codes
from field import json_text
from interleave import (ALL, GAPS, LEARNERS, WIRES, decide, index, join,
                        judge, latch, move_front, start, use)


def cycle(r, variant):
    """Construct the short cyclic input, then substitute actual intervals."""
    blocks = []
    for n in range(1, r+1):
        if r % n:
            continue
        for t in product(range(4), repeat=n):
            if all(t < t[i:] + t[:i] for i in range(1, n)):
                blocks.append(t)
    digits = [d for block in sorted(blocks) for d in block]
    alphabet = {"up": "5678", "down": "8765", "back": "5786"}[variant]
    word = tuple(int(alphabet[d]) for d in digits)
    if variant == "back":
        word = word[::-1]
    doubled = word * 2
    if len(word) != 4**r or len({doubled[i:i+r] for i in range(len(word))}) != len(word):
        raise ValueError("incomplete cycle")
    return (word * 17)[:66]


def scope(arm):
    if arm == "dev":
        return ("up",), (1, 2, 3, 8, 31)
    if arm == "test":
        return ("down", "back"), (5, 13, 34, 89)
    raise ValueError("unregistered schedule")


def identify(mem, wire):
    """Private diagnostic, never fed into choices."""
    candidates, exact = [], True
    for x in GAPS:
        masks = [m for m, _ in mem.inspect(x).votes]
        candidates.append(".".join(join(sorted(m)) or "-" for m in masks))
        j = 2*(wire.index(x)//2)
        true = frozenset(wire[j:j+2])
        seen = {index(q, true) for q, _ in mem.past.get(x, ())}
        if masks != [true] or not true <= seen:
            exact = False
    return exact, "/".join(candidates)


def run(wire, training, memory, gaps, *, at=None, other=None):
    """The learner does not see a training boundary or a tagged probe."""
    output = latch(wire, training + gaps)[len(training):]
    steps, states, exact = [], [], []
    row = {"gaps": join(gaps), "needs": join(output)}
    if at is not None:
        row["drop"] = row["swap"] = row["book"] = None
    for i, (g, b) in enumerate(zip(gaps, output)):
        if i == at:
            # Reconstruct lookup ranks from the complete earlier history.
            first = (5,)*5 + training
            k = first + gaps[:i]
            omitted = first + gaps[:1] + gaps[2:i]
            exchanged = first + gaps[1::-1] + gaps[2:i]

            def read(seq, x):
                ranks = ()
                for h in seq:
                    ranks = move_front(ranks, h)
                prior = frozenset(memory.past.get(x, ()))
                if set(ranks) != set(memory.recent):
                    raise ValueError("a training interval disappeared")
                value = judge(ranks, prior).unanimous
                return str(1 - use(value, memory.habit))

            row["drop"] = read(omitted, g)
            row["swap"] = read(exchanged, g)
            row["book"] = read(k, other)
        decision, actions, _ = decide(memory, g, b)
        states.append(decision.state)
        steps.append(actions)
        if at is None:
            complete, survivors = identify(memory, wire)
            exact.append(int(complete))
    row["state"] = "".join(states)
    for name, choices in zip(LEARNERS, zip(*steps)):
        row[name] = join(1 - a for a in choices)
    if at is None:
        row.update(exact=join(exact), survivors=survivors)
    return row


def challenges(wire, lengths):
    for axis, mark, probe, phase, k in product(range(2), range(2), range(2),
                                               range(2), lengths):
        a, b = own = wire[2*axis:2*axis+2]
        other = wire[2-2*axis:4-2*axis]
        m, x = own[mark], own[probe]
        block = tuple(other[(j + phase) % 2] for j in range(k))
        gaps = (a, m) + block + (x, a, x, b, x)
        yield (axis, mark, probe, phase, k), gaps, other[probe]


def as_ints(row):
    need = int(row["needs"], 2)
    return need, (0, *(int(row[k], 2) for k in LEARNERS), need)


def fail_count(s, need, arm, choices):
    count = s.setdefault(arm, Counter())
    count["need"] += need.count("1")
    count["miss"] += sum(w == "1" and a == "0" for w, a in zip(need, choices))
    count["wrong"] += sum(w == "0" and a == "1" for w, a in zip(need, choices))
    count["perfect"] += need == choices
    count["items"] += len(need)
    count["worlds"] += 1
    count["no_need"] += "1" not in need


def csv_text(rows):
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def options(row):
    return {"keep": "0" * len(row["needs"]),
            **{k: row[k] for k in LEARNERS}, "upper": row["needs"]}


def affected(measures, key, x, new, wanted):
    if x == new:
        measures[key + "_same"] += 1
    else:
        measures[key + ("_better" if new == wanted else "_worse")] += 1


def visible(row):
    return tuple((g, a, 1 if a == v else 4) for g, a, v in
                 zip(row["gaps"][2:-5], row["consensus"][2:-5], row["needs"][2:-5]))


def combine(train, test):
    return {s: train[s] + test[s] for s in ("needs", *LEARNERS)}


def evaluate(learning, tests):
    train = Accounts()
    full = Accounts()
    fit, effort, transfer = {}, {}, {}
    probes = {s: Counter() for s in ALL}
    frequency = Counter()
    by_k, interventions = {}, Counter()
    per_arm = {s: Counter() for s in ALL}
    change_cost = {s: Counter() for s in ("drop", "swap", "book")}
    context, pairs = {}, {}
    knowledge = []
    for r in learning:
        word = tuple(map(int, r["gaps"]))
        need, acts = as_ints(r)
        train.add(word, need, acts, key=r["source"])
        ready = r["exact"].find("1")
        knowledge.append(dict(source=r["source"], first=None if ready < 0 else ready+1,
                              at_end=int(r["exact"][-1])))
        for name, v in options(r).items():
            fail_count(fit, r["needs"], name, v)
        tails = [codes(word, need ^ path, train.tail)[-1] // 2 + 6 for path in acts]
        context[r["source"]] = r, tails

    for r in tests:
        uid = r["id"]
        learned, tails = context[r["source"]]
        gaps = tuple(map(int, r["gaps"]))
        full.add(tuple(map(int, learned["gaps"])) + gaps,
                 *as_ints(combine(learned, r)), key=uid)
        need, acts = as_ints(r)
        b = r["needs"]
        obs = r["consensus"]
        k = r["k"]
        cut = by_k.setdefault(str(k), Counter())
        probe = b[-5::2]
        if probe != str(r["mark"]) + "01":
            raise ValueError("mechanical test failed")
        frequency["challenge"] += 1
        frequency["unseen_mark_through_x"] += r["gaps"][1:-4] not in learned["gaps"]
        frequency["new_probe_triple"] += r["gaps"][-7:-4] not in learned["gaps"]
        cut["n"] += 1
        cut["first_wrong"] += obs[-5] != b[-5]
        cut["any_wrong"] += obs != b
        cut["mark_high"] += r["mark"]
        cut["miss_101"] += r["mark"] and obs[-5::2] != "101"
        for name, v in options(r).items():
            fail_count(transfer, b, name, v)
            fail_count(effort, learned["needs"] + b, name, options(learned)[name] + v)
            p = probes[name]
            for label, j in (("first", -5), ("return", -3), ("again", -1)):
                p[label + "_miss"] += b[j] == "1" and v[j] == "0"
                p[label + "_wrong"] += b[j] == "0" and v[j] == "1"
            p["hit_101"] += probe == v[-5::2] == "101"
            p["all_three"] += probe == v[-5::2]
        for j, name in enumerate(ALL):
            bill = codes(gaps, need ^ acts[j], tails[j])
            if name == "keep":
                base = bill
            if name == "consensus":
                chosen = bill
            per_arm[name].update(zip(base, bill))
        for name in change_cost:
            affected(interventions, name, obs[-5], r[name], b[-5])
            alt = acts[-2] ^ ((obs[-5] != r[name]) << 4)
            bill = codes(gaps, need ^ alt, tails[-2])
            change_cost[name].update(zip(chosen, bill))

        key = tuple(r[k] for k in ("source", "axis", "probe", "phase", "k"))
        if r["mark"] == 0:
            pairs[key] = r
        else:
            twin = pairs.pop(key)
            frequency["pairs"] += 1
            cut["pairs"] += 1
            equal = visible(twin) == visible(r) and twin["gaps"][-5] == r["gaps"][-5]
            frequency["equal_suffix"] += equal
            cut["equal_suffix"] += equal
            cut["both_first_correct"] += (twin["consensus"][-5] + obs[-5]) == "01"
            cut["triple_same"] += twin["triple"][-5] == r["triple"][-5]
    if pairs:
        raise ValueError("missing twin")
    return dict(training=fit, challenge=transfer, entire=effort, probes=probes,
                edits=interventions, seen=frequency, lengths=by_k, learned=knowledge,
                training_fees=train.report(), entire_fees=full.report(),
                challenge_fees={k: amounts(v) for k, v in per_arm.items()},
                edited_minus_actual={k: amounts(v) for k, v in change_cost.items()})


def outputs(arm):
    patterns, lengths = scope(arm)
    trains, exams, summary = [], [], {}
    for order in (1, 2, 3):
        study, trials = [], []
        for style, wire in product(patterns, WIRES):
            context = cycle(order, style)
            source = f"{style}-{order}-{join(wire)}"
            memory = start()
            row = run(wire, (), memory, context)
            study.append(dict(source=source, **row))
            for labels, gaps, alt in challenges(wire, lengths):
                axis, mark, probe, phase, k = labels
                measurements = run(wire, context, memory.fork(), gaps, at=2+k, other=alt)
                detail = dict(id=f"{source}-{join(labels[:4])}-{k}", source=source,
                              axis=axis, mark=mark, probe=probe, phase=phase, k=k)
                trials.append({**detail, **measurements})
        summary[str(order)] = evaluate(study, trials)
        trains += study
        exams += trials
    return {f"learn_{arm}.csv": csv_text(trains),
            f"reach_{arm}.csv": csv_text(exams),
            f"coverage_{arm}.json": json_text(summary)}
