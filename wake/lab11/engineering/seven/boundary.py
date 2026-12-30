"""Missing or mistaken adjacency. Compare four interpretations without changing any job."""

from collections import Counter, defaultdict
from itertools import combinations, permutations
import sys

from conveyor import (CLOCKS, PORTS, WORDS, check, closing, dial, elapsed, habit, packet, permute,
                      rings, window)
from study import accumulate, bits, encode, flatten, measure, money
from transfer import observed, receive_all

RULES = ("strict", "forward", "both", "cycle")
FULL = (1 << 13)-1
DISPLAY = (2, 0, 1)
WEIGHT = len(PORTS)*len(CLOCKS)


def arc_order(row):
    return tuple(zip(row, row[1:]+row[:1]))


def all_tours():
    # Structural hypotheses only. No tasks, timings, labels or results.
    possible = Counter()
    for i, order in enumerate(permutations(range(1, 6))):
        for edge in arc_order((0,)+order):
            possible[edge] |= 1 << i
    return possible, (1 << 120)-1


TOURS, UNIVERSE = all_tours()


def menu(code):
    full = arc_order(code)
    for n in range(64):
        yield "keep"+str(n.bit_count()), n, frozenset(e for j, e in enumerate(full) if n >> j & 1)
    for n, (i, j) in enumerate(combinations(range(6), 2)):
        edges = list(full)
        a, b = edges[i], edges[j]
        edges[i], edges[j] = (a[0], b[1]), (b[0], a[1])
        yield "split", n, frozenset(edges)
    altered = list(code)
    altered[1], altered[2] = altered[2], altered[1]
    yield "reordered", 0, frozenset(arc_order(altered))


def cards(memory):
    examples = {}
    for t, prepared, span in memory:
        word = WORDS.index(observed(t, prepared))
        check(examples.setdefault(word, span) == span, "incompatible duplicate")
    return tuple(examples[i] for i in range(6))


def sequences(frames):
    # Only distinct preparations; order of the three ports may be anything.
    ranks = [observed(t, p) for t, p in frames]
    return tuple(sorted(tuple(WORDS.index(permute(word, order)) for word in ranks)
                        for order in PORTS))


def compile_maps(candidates, delays):
    fast = min(delays)
    check(fast != max(delays), "no difference")
    return [(p, bits(delays[word] == fast for word in p)) for p in candidates]


def constraints(links):
    cycles = UNIVERSE
    for edge in links:
        cycles &= TOURS[edge]
    return links, dict(links), {j: i for i, j in links}, cycles


def predict(compiled, known, detail=False):
    # An edge ending at index i can exclude a correspondence from index i on.
    # Check every actual transition, without assuming the work will repeat.
    width = len(compiled[0][0])
    links, outgoing, incoming, tours = known
    any_live, against = [0]*4, [0]*4
    by_method = [[[] for _ in range(width)] for _ in RULES] if detail else None
    for row, fast in compiled:
        possible = tours
        lengths = [width, width, width, width if tours else 0]
        for i in range(1, width):
            a, b = row[i-1], row[i]
            if (a, b) not in links:
                lengths[0] = min(lengths[0], i)
            if outgoing.get(a, b) != b:
                lengths[1] = min(lengths[1], i)
                lengths[2] = min(lengths[2], i)
            if incoming.get(b, a) != a:
                lengths[2] = min(lengths[2], i)
            possible &= TOURS[a, b]
            if not possible:
                lengths[3] = min(lengths[3], i)
        for k, size in enumerate(lengths):
            mask = (1 << size)-1
            any_live[k] |= mask
            against[k] |= mask & ~fast
            if detail:
                for pos in range(size):
                    by_method[k][pos].append(row[pos])
    decisions = tuple(a & ~b for a, b in zip(any_live, against))
    return decisions, any_live, by_method


def actual(orders, apply):
    return tuple(window(13+i, word, 0 if apply >> i & 1 else 1) for i, word in enumerate(orders))


def first(mask):
    for i in range(13):
        if mask >> i & 1:
            return str(i+1)
    return "-"


def receive(ring, offset, ports, clock):
    orders = closing(ring, offset)
    frames = tuple(dial(13+i, word, ports, clock) for i, word in enumerate(orders))
    _, pause = habit(clock)
    memory = packet(ring)
    steps = receive_all(memory, pause, "rank", frames)
    applied = bits(s.hold == 0 for s in steps)
    run = actual(orders, applied)
    # Raw, local timestamps and the real A outcomes, including all three
    # preparation readings. The machine never gives B and C to the recipient.
    origin, unit = clock
    archive = tuple(tuple(origin+t*unit for t in (a.arrival, a.ready, a.send, a.start, a.done))
                    for a, _, _ in run)
    visible = bits(elapsed(a[0]) < elapsed(b[0]) for a, b in zip(actual(orders, FULL), actual(orders, 0)))
    return frames, archive, applied, visible


def ceilings(ring, samples, record):
    full_views = defaultdict(list)
    prefixes = [defaultdict(list) for _ in range(13)]
    sources = {}
    saved = {}
    for offset in range(6):
        for ports in PORTS:
            for clock in CLOCKS:
                frames, archive, applied, gains = receive(ring, offset, ports, clock)
                # Changing ports permutes the same six hypotheses, changing the
                # clock leaves them alone. Check all real inputs before pooling.
                old = (sequences(frames), applied, gains)
                check(sources.setdefault(offset, old) == old, "invalid pooling")
                for j in range(13):
                    prefixes[j][frames[:j+1]].append((archive[:j], applied >> j & 1, gains >> j & 1))
                full_views[frames].append((archive, offset, ports, applied, gains))
                if ports == DISPLAY and clock == CLOCKS[1]:
                    saved[offset] = frames
    for i, groups in enumerate(prefixes):
        bucket = record["prefix"][i]
        for group in groups.values():
            check(len({x[0] for x in group}) == 1, "different earlier A histories")
            fires = sum(x[1] for x in group)
            gains = sum(x[2] for x in group)
            cap = len(group) if gains == len(group) else 0
            bucket.update(dict(groups=1, sites=len(group), disputed=int(0 < gains < len(group)),
                               gain=gains, upper=cap, actions=fires, denied=gains-cap))
    for group in full_views.values():
        check(len({x[0] for x in group}) == 1, "different complete A histories")
        common = FULL
        for row in group:
            common &= row[-1]
        record["full"].update(dict(groups=1, sites=len(group), disputed=int(len({r[-1] for r in group}) > 1),
                                    gain=sum(r[-1].bit_count() for r in group),
                                    upper=common.bit_count()*len(group),
                                    denied=sum((r[-1] & ~common).bit_count() for r in group)))
    for offset, frames in saved.items():
        group = full_views[frames]
        left = next(x for x in group if x[1:3] == (offset, DISPLAY))
        for row in group:
            if row[-1] == left[-1]:
                continue
            if row[2] == DISPLAY:
                record["identical_display"] += 1
            if "twin_a" not in samples:
                samples["twin_a"] = (ring, offset, DISPLAY, "keep6", 63, "strict")
                samples["twin_b"] = (ring, row[1], row[2], "keep6", 63, "strict")
    return sources


def account_layer():
    return dict(tally=Counter(), first=Counter(), budget=Counter())


def collect(book, action, live, full, gain, price):
    diff = action ^ full
    hurt = action & ~gain
    book["first"][first(diff)] += WEIGHT
    details = dict(cases=1, decisions=13, changed=int(diff != 0), changed_jobs=diff.bit_count(),
                   extra=(action & ~full).bit_count(), lost=(full & ~action).bit_count(),
                   good=(action & gain).bit_count(), harmful=hurt.bit_count(), missed=(gain & ~action).bit_count(),
                   hurt_sites=int(hurt != 0), silent=int(not action), empty=13-live.bit_count(),
                   empty_end=int(live != FULL))
    for k, v in details.items():
        book["tally"][k] += v*WEIGHT
    book["budget"][price] += WEIGHT


def finalize(book):
    result = money()
    for value, weight in book.pop("budget").items():
        accumulate(result, value, weight)
    book["cost"] = result


def trace(tag, fixture):
    ring, offset, ports, layer, number, method = fixture
    clock = CLOCKS[1]
    code = tuple(map(WORDS.index, ring))
    edges = next(e for label, n, e in menu(code) if (label, n) == (layer, number))
    times, archive, full, gain = receive(ring, offset, ports, clock)
    delays = cards(packet(ring))
    compiled = compile_maps(sequences(times), delays)
    decisions, live, details = predict(compiled, constraints(edges), True)
    order = closing(ring, offset)
    j = RULES.index(method)
    return dict(tag=tag, cycle=flatten(code), offset=offset, ports=flatten(ports), layer=layer, number=number,
                method=method, frames=times, a_history=archive, links=sorted(edges), receipts=delays,
                whole=full, benefit=gain, actions=dict(zip(RULES, decisions)),
                candidates=[sorted(x) for x in details[j]], chosen=actual(order, decisions[j]),
                held=actual(order, 0), warm=habit(clock)[0],
                donor=[window(q, w, 0) for q, w in enumerate(ring+ring[:1])])


def run(split):
    catalog = rings(split)
    layers = {k: {m: account_layer() for m in RULES}
              for k in [*("keep"+str(i) for i in range(7)), "split", "reordered"]}
    cap = dict(prefix=[Counter() for _ in range(13)], full=Counter(), identical_display=0)
    certificates = {k: dict(minimum=Counter(), all_starts=Counter()) for k in RULES}
    samples = {}
    for ring in catalog:
        code = tuple(map(WORDS.index, ring))
        source = cards(packet(ring))
        views = ceilings(ring, samples, cap)
        variants = [(label, n, constraints(edges)) for label, n, edges in menu(code)]
        matches = {m: [True]*64 for m in RULES}
        for offset in range(6):
            sequences_here, complete, favorable = views[offset]
            compiled = compile_maps(sequences_here, source)
            work = closing(ring, offset)
            held = actual(work, 0)
            prices = {}
            full_jobs = tuple(bool(complete & (1 << i)) for i in range(13))
            check(any(x == favorable for _, x in compiled), "missing true result")
            if complete:
                live = receive_all(packet(ring), 5, "rank",
                                   tuple(dial(13+i, w, DISPLAY, CLOCKS[1]) for i, w in enumerate(work)))
                if len(live[-1].live) > 1:
                    samples.setdefault("unresolved", (ring, offset, DISPLAY, "keep6", 63, "strict"))
            isolated = {i for i in range(1, 12)
                        if full_jobs[i] and not full_jobs[i-1] and not full_jobs[i+1]}
            if any(i+6 in isolated for i in isolated):
                samples.setdefault("again", (ring, offset, DISPLAY, "keep6", 63, "strict"))
            for label, n, known in variants:
                actions, remaining, _ = predict(compiled, known)
                if label.startswith("keep"):
                    right = tuple(WORDS.index(w) for w in work)
                    # Retain the actual correspondence, including cases in which
                    # an alternative happens to give the same action.
                    _, alive, _ = predict([(right, favorable)], known)
                    check(alive[1:] == [FULL]*3, "eliminated true correspondence")
                for j, method in enumerate(RULES):
                    applied = actions[j]
                    if applied not in prices:
                        prices[applied] = measure(held, actual(work, applied))
                    collect(layers[label][method], applied, remaining[j], complete, favorable, prices[applied])
                    if label.startswith("keep"):
                        matches[method][n] &= applied == complete
                    if method == "strict" and applied & ~favorable:
                        name = "missing" if label.startswith("keep") else label
                        samples.setdefault(name, (ring, offset, DISPLAY, label, n, method))
        for m, same in matches.items():
            accepted = [i.bit_count() for i, flag in enumerate(same) if flag]
            certificates[m]["minimum"][str(min(accepted)) if accepted else "-"] += 1
            certificates[m]["all_starts"].update(str(v) for v in accepted)
    for layer in layers.values():
        for entry in layer.values():
            finalize(entry)
    return dict(sites=len(catalog)*72, layers=layers, ceiling=cap, certificates=certificates), [
        trace(k, samples[k]) for k in sorted(samples)]


if __name__ == "__main__":
    group = sys.argv[1]
    result, kept = run(group)
    if group == "dev":
        sys.stdout.write(encode(dict(data=result, traces=kept)))
    else:
        sys.stdout.write(encode(result))
        for row in kept:
            sys.stderr.write(encode(row))
